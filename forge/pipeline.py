"""clickforge pipeline: blueprint -> validated Harbor task package.

For every candidate task the factory runs a validation gate and keeps the task
only if ALL checks pass. Every decision is written to the evidence log.

  G1 anchors      every edit anchor exists exactly once at the base commit
  G2 novelty      feature identifiers absent from upstream src/ (base AND main)
  G3 leak         instruction.md contains no line of the reference solution
  G4 nop          base repo: all feature tests fail, all regression tests pass  -> reward 0
  G5 oracle       base + solution: every feature + regression test passes     -> reward 1
  G6 flaky        oracle feature tests re-run 3x with identical outcomes
  G7 mutation     each deliberately broken solution is caught by >=1 feature test
"""
from __future__ import annotations

import json
import shutil
import time
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List

from .blueprint import Mutant, TaskSpec
from .harbor_pkg import write_task
from .mutate import auto_mutants
from .repo import (FactoryError, apply_edits, apply_mutant, collect, diff, fresh_checkout,
                   nodeid_to_key, pytest_junit, sh)


def reward(outcomes: Dict[str, str], f2p: List[str], p2p: List[str]) -> float:
    if any(outcomes.get(nodeid_to_key(t)) != "passed" for t in p2p):
        return 0.0
    return sum(outcomes.get(nodeid_to_key(t)) == "passed" for t in f2p) / len(f2p)


class Factory:
    def __init__(self, source: Path, commit: str, tag: str, python: str, out: Path,
                 upstream_ref: str = "origin/HEAD", flaky_runs: int = 3):
        self.source, self.commit, self.tag, self.python = source, commit, tag, python
        self.out, self.upstream_ref, self.flaky_runs = out, upstream_ref, flaky_runs
        self._baseline: Dict[str, str] | None = None

    # ---------------- baseline (computed once) ----------------
    def baseline(self) -> Dict[str, str]:
        """Outcome of the untouched upstream suite at the base commit."""
        if self._baseline is None:
            self._check_installed_version()
            repo = fresh_checkout(self.source, self.commit)
            self._baseline = pytest_junit(repo, self.python, ["tests"])
            ids = collect(repo, self.python, ["tests"])
            self._p2p = [n for n in ids if self._baseline.get(nodeid_to_key(n)) == "passed"]
            shutil.rmtree(repo.parent, ignore_errors=True)
            failed = [k for k, v in self._baseline.items() if v == "failed"]
            if failed:
                hint = ""
                try:
                    import importlib.metadata as md
                    md.version("click")
                except Exception:
                    hint = ("\nHint: install the target repo into this environment first: "
                            "pip install -e upstream-click (click's tests read package metadata).")
                raise FactoryError(f"base commit is not green: {failed[:5]}{hint}")
        return self._baseline

    def _check_installed_version(self) -> None:
        """click's suite embeds the installed version in test ids; it must equal the base release
        or pass_to_pass.json would not match what the Docker container sees."""
        import re as _re
        if not _re.fullmatch(r"\d+\.\d+(\.\d+)?", self.tag):
            return
        p = sh([self.python, "-c", "import importlib.metadata as m; print(m.version('click'))"], check=False)
        installed = p.stdout.strip()
        if installed != self.tag:
            raise FactoryError(
                f"installed click metadata is {installed or 'missing'!r}, expected {self.tag!r}.\n"
                f"Fix: git -C <repo> checkout {self.tag} && pip install -e <repo>")

    # ---------------- gates ----------------
    def g_novelty(self, spec: TaskSpec) -> dict:
        hits = {}
        for ref in (self.commit, self.upstream_ref):
            for term in spec.novelty_terms:
                p = sh(["git", "grep", "-n", "-F", term, ref, "--", "src"], cwd=self.source, check=False)
                if p.stdout.strip():
                    hits[f"{ref}:{term}"] = p.stdout.strip().splitlines()[:3]
        return {"ok": not hits, "checked_refs": [self.commit, self.upstream_ref],
                "terms": spec.novelty_terms, "hits": hits}

    @staticmethod
    def g_leak(spec: TaskSpec, patch: str) -> dict:
        added = [ln[1:].strip() for ln in patch.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
        code_lines = {ln for ln in added if len(ln) >= 25 and not ln.startswith(("#", '"""', "'"))}
        leaked = [ln for ln in code_lines if ln in spec.instruction]
        return {"ok": not leaked, "leaked_lines": leaked, "solution_lines_checked": len(code_lines)}

    def run(self, spec: TaskSpec) -> dict:
        t0 = time.time()
        ev: dict = {"task_id": spec.task_id, "family": spec.family, "category": spec.category,
                    "difficulty": spec.difficulty, "gates": {}, "accepted": False}
        repo = fresh_checkout(self.source, self.commit)
        try:
            # G1 + reference patch
            try:
                apply_edits(repo, spec.edits)
                ev["gates"]["anchors"] = {"ok": True, "edits": len(spec.edits)}
            except FactoryError as e:
                ev["gates"]["anchors"] = {"ok": False, "error": str(e)}
                return self._finish(ev, t0)
            patch = diff(repo)
            ev["patch_stats"] = {"added": patch.count("\n+") - patch.count("\n+++"),
                                 "removed": patch.count("\n-") - patch.count("\n---"),
                                 "files": patch.count("diff --git")}
            ev["gates"]["novelty"] = self.g_novelty(spec)
            ev["gates"]["leak"] = self.g_leak(spec, patch)

            test_path = repo / "tests" / spec.test_module
            test_path.write_text(spec.test_code, encoding="utf-8")
            f2p = collect(repo, self.python, [f"tests/{spec.test_module}"])
            base = self.baseline()
            p2p_ids = list(self._p2p)  # every upstream test that passes at the base commit
            ev["counts"] = {"fail_to_pass": len(f2p), "pass_to_pass": len(p2p_ids)}
            if not f2p:
                ev["gates"]["oracle"] = {"ok": False, "error": "no feature tests collected"}
                return self._finish(ev, t0)

            # G5 oracle (solution applied)
            oracle = pytest_junit(repo, self.python, ["tests"])
            r1 = reward(oracle, f2p, p2p_ids)
            failing = [t for t in f2p + p2p_ids if oracle.get(nodeid_to_key(t)) != "passed"]
            ev["gates"]["oracle"] = {"ok": r1 == 1.0, "reward": r1, "not_passing": failing[:10]}

            # G6 flaky
            stable = True
            for _ in range(self.flaky_runs - 1):
                again = pytest_junit(repo, self.python, [f"tests/{spec.test_module}"])
                if any(again.get(nodeid_to_key(t)) != "passed" for t in f2p):
                    stable = False
            ev["gates"]["flaky"] = {"ok": stable, "runs": self.flaky_runs}

            # G7 mutation (manual + automatic mutants on the solved repo)
            ev["gates"]["mutation"] = self.g_mutation(repo, spec, patch, f2p)

            # G4 nop: revert solution, keep new tests
            sh(["git", "checkout", "-q", "--", "src"], cwd=repo)
            nop = pytest_junit(repo, self.python, ["tests"])
            r0 = reward(nop, f2p, p2p_ids)
            f2p_passing_on_base = [t for t in f2p if nop.get(nodeid_to_key(t)) == "passed"]
            p2p_broken = [t for t in p2p_ids if nop.get(nodeid_to_key(t)) != "passed"]
            ev["gates"]["nop"] = {"ok": r0 == 0.0 and not f2p_passing_on_base and not p2p_broken,
                                  "reward": r0, "feature_tests_passing_on_base": f2p_passing_on_base,
                                  "regressions_on_base": p2p_broken[:10]}

            ev["accepted"] = all(g.get("ok") for g in ev["gates"].values())
            if ev["accepted"]:
                d = write_task(self.out / "tasks", spec, commit=self.commit, tag=self.tag, patch=patch,
                               f2p=f2p, p2p=p2p_ids,
                               extra_meta={"mutants_killed": ev["gates"]["mutation"]["killed"],
                                           "mutants_total": ev["gates"]["mutation"]["total"]})
                ev["package"] = str(d.relative_to(self.out))
            return self._finish(ev, t0)
        finally:
            shutil.rmtree(repo.parent, ignore_errors=True)

    def g_mutation(self, repo: Path, spec: TaskSpec, patch: str, f2p: List[str]) -> dict:
        mutants: List[Mutant] = list(spec.mutants) + auto_mutants(repo, patch)
        results = []
        for m in mutants:
            snapshot = {m.path: (repo / m.path).read_text(encoding="utf-8")}
            try:
                apply_mutant(repo, m)
            except FactoryError as e:
                results.append({"why": m.why, "status": "not-applicable", "error": str(e)[:120]})
                continue
            try:
                out = pytest_junit(repo, self.python, [f"tests/{spec.test_module}"], extra=["-x"])
                killed = any(out.get(nodeid_to_key(t)) != "passed" for t in f2p)
                results.append({"why": m.why, "status": "killed" if killed else "SURVIVED",
                                "origin": "manual" if m in spec.mutants else "auto"})
            finally:
                for p, txt in snapshot.items():
                    (repo / p).write_text(txt, encoding="utf-8")
        applicable = [r for r in results if r["status"] != "not-applicable"]
        killed = sum(r["status"] == "killed" for r in applicable)
        manual_ok = all(r["status"] == "killed" for r in applicable if r.get("origin") == "manual")
        score = killed / len(applicable) if applicable else 0.0
        return {"ok": manual_ok and score >= 0.8, "killed": killed, "total": len(applicable),
                "score": round(score, 3), "results": results}

    def _finish(self, ev: dict, t0: float) -> dict:
        ev["seconds"] = round(time.time() - t0, 1)
        ev.setdefault("accepted", False)
        return ev


