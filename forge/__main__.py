"""clickforge command line.

    python -m forge generate --repo PATH --ref 8.5.1 --out out/
    python -m forge harbor   --out out/          # print / run Harbor nop+oracle checks (needs Docker)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from .blueprints import ALL_BLUEPRINTS
from .pipeline import Factory
from .repo import head_commit, sh
from .report import write_report


def cmd_generate(a):
    src = Path(a.repo).resolve()
    commit = sh(["git", "rev-parse", f"{a.ref}^{{commit}}"], cwd=src).stdout.strip()
    out = Path(a.out).resolve()
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    fac = Factory(src, commit, a.ref, a.python, out, upstream_ref=a.upstream_ref)
    print(f"base commit {commit} ({a.ref})")
    print(f"baseline: {sum(v == 'passed' for v in fac.baseline().values())} upstream tests passing")
    evidence = []
    families = [b for b in ALL_BLUEPRINTS if not a.only or b.family in a.only]
    for bp in families:
        for spec in bp.tasks():
            ev = fac.run(spec)
            evidence.append(ev)
            gates = " ".join(f"{k}={'ok' if v.get('ok') else 'FAIL'}" for k, v in ev["gates"].items())
            mut = ev["gates"].get("mutation", {})
            print(f"[{'ACCEPT' if ev['accepted'] else 'REJECT'}] {spec.task_id:36s} {gates} "
                  f"mutants {mut.get('killed', 0)}/{mut.get('total', 0)} ({ev['seconds']}s)")
    (out / "evidence.json").write_text(json.dumps({
        "base_commit": commit, "base_tag": a.ref, "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "tasks": evidence}, indent=1), encoding="utf-8")
    write_report(out, commit, a.ref, evidence)
    acc = sum(e["accepted"] for e in evidence)
    print(f"\n{acc}/{len(evidence)} candidate tasks accepted -> {out/'tasks'}")
    return 0 if acc >= 5 else 1


def cmd_harbor(a):
    out = Path(a.out).resolve()
    results = {}
    for d in sorted((out / "tasks").iterdir()):
        row = {}
        for agent, expected in (("nop", 0.0), ("oracle", 1.0)):
            jobs = out / "harbor-jobs" / d.name / agent
            cmd = ["harbor", "run", "-p", str(d), "-a", agent, "-k", "1", "-o", str(jobs), "--no-delete", "-y"]
            print("$", " ".join(cmd))
            if a.dry_run:
                continue
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            rewards = [float(x.read_text(encoding="utf-8").strip()) for x in jobs.rglob("reward.txt") if x.read_text(encoding="utf-8").strip()]
            got = rewards[-1] if rewards else None
            if got is None:
                print(p.stdout[-1500:], p.stderr[-1500:])
            row[agent] = {"expected": expected, "reward": got, "ok": got == expected, "exit": p.returncode}
            print(f"   -> reward {got} (expected {expected})")
        results[d.name] = row
    if not a.dry_run:
        (out / "harbor_results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
        ok = all(v["ok"] for r in results.values() for v in r.values())
        print("ALL HARBOR CHECKS PASSED" if ok else "SOME HARBOR CHECKS FAILED")
        return 0 if ok else 1
    return 0


def cmd_propose(a):
    from .blueprints import path_ext
    from .propose import gemini, propose_loop, replay
    src = Path(a.repo).resolve()
    commit = sh(["git", "rev-parse", f"{a.ref}^{{commit}}"], cwd=src).stdout.strip()
    out = Path(a.out).resolve()
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    fac = Factory(src, commit, a.ref, a.python, out, upstream_ref=a.upstream_ref)
    fac.baseline()
    covered = [s for b in ALL_BLUEPRINTS for s in b.tasks()]
    llm = gemini(a.model) if a.provider == "gemini" else replay(Path(a.replay_dir))
    res = propose_loop(fac, src, covered, path_ext.BLUEPRINT.tasks()[0], llm, a.n, a.retries, out / "proposals")
    for r in res:
        print(f"[{'ACCEPT' if r.get('accepted') else 'REJECT'}] {r.get('proposal')} {r.get('task_id', '')} {r.get('reason', '')}")
    log = out / "proposals" / "proposal_log.json"
    log.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(f"{sum(bool(r.get('accepted')) for r in res)} proposals accepted; log: {log}")
    return 0


def cmd_selftest(a):
    import tomllib
    from .selftest import selftest
    out = Path(a.out).resolve()
    ok_all = True
    results = {}
    for d in sorted((out / "tasks").iterdir()):
        meta = tomllib.loads((d / "task.toml").read_text(encoding="utf-8"))["metadata"]
        r = selftest(d, Path(a.repo).resolve(), meta["base_commit"], a.python)
        ok = r["nop"]["reward"] == 0.0 and r["oracle"]["reward"] == 1.0
        ok_all &= ok
        results[d.name] = r
        print(f"[{'PASS' if ok else 'FAIL'}] {d.name:36s} nop={r['nop']['reward']} oracle={r['oracle']['reward']}")
    (out / "selftest_results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0 if ok_all else 1


def main(argv=None):
    p = argparse.ArgumentParser(prog="clickforge")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="generate + validate task packages")
    g.add_argument("--repo", required=True, help="local clone of pallets/click")
    g.add_argument("--ref", default="8.5.1", help="release tag or commit to start from")
    g.add_argument("--upstream-ref", default="origin/HEAD", help="ref used for the novelty check")
    g.add_argument("--python", default=sys.executable, help="python with click's test deps")
    g.add_argument("--out", default="out")
    g.add_argument("--only", nargs="*", help="limit to these blueprint families")
    g.set_defaults(fn=cmd_generate)
    h = sub.add_parser("harbor", help="run Harbor nop/oracle validation on generated tasks")
    h.add_argument("--out", default="out")
    h.add_argument("--dry-run", action="store_true")
    h.set_defaults(fn=cmd_harbor)
    pr = sub.add_parser("propose", help="LLM proposes new features; same validation gate decides")
    pr.add_argument("--repo", required=True)
    pr.add_argument("--ref", default="8.5.1")
    pr.add_argument("--upstream-ref", default="origin/HEAD")
    pr.add_argument("--python", default=sys.executable)
    pr.add_argument("--out", default="out")
    pr.add_argument("--provider", choices=["gemini", "replay"], default="gemini")
    pr.add_argument("--model", default="gemini-2.5-pro")
    pr.add_argument("--replay-dir", default="examples/replay")
    pr.add_argument("-n", type=int, default=3, help="number of new tasks to try to add")
    pr.add_argument("--retries", type=int, default=2)
    pr.set_defaults(fn=cmd_propose)
    st = sub.add_parser("selftest", help="docker-free rehearsal of each package's solve.sh/test.sh")
    st.add_argument("--repo", required=True)
    st.add_argument("--python", default=sys.executable)
    st.add_argument("--out", default="out")
    st.set_defaults(fn=cmd_selftest)
    a = p.parse_args(argv)
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
