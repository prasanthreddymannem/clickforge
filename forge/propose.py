"""LLM-driven proposal loop: the factory keeps producing NEW tasks.

    propose -> parse -> diversity guard -> validation gate (G1-G7) -> accept
                     ^                                          |
                     +-------- repair with gate feedback -------+   (max N retries)

The model only *proposes*. Nothing is accepted unless the same deterministic
gates used for the seed blueprints pass (nop 0.0, oracle 1.0, mutants killed,
novelty, no leak, not flaky). The six hand-built blueprints are used as
few-shot exemplars and as the "already covered" list for diversity.

Providers:
  gemini  - Google Generative Language REST API, key in $GEMINI_API_KEY
  replay  - reads proposal JSON files from a folder (offline demos / tests)
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from pathlib import Path
from typing import Callable, List, Optional

from .blueprint import TaskSpec
from .serialize import dump, spec_from_dict

# Stable, named insertion points the model can target instead of guessing anchors.
INSERTION_POINTS = {
    "TYPES_NEW_CLASS": ("src/click/types.py", "\n\nclass FileInfoDict(ParamTypeInfoDict):", "before"),
    "INIT_EXPORT_TYPES": ("src/click/__init__.py", "from .types import BOOL as BOOL\n", "after"),
    "COMMAND_FORMAT_EPILOG": ("src/click/core.py",
                              "    def format_epilog(self, ctx: Context, formatter: HelpFormatter) -> None:\n", "before"),
}

SYSTEM = """You design realistic NEW feature-development tasks for the Python library pallets/click.
A task = a precise requirement document + a reference implementation + pytest tests.
Hard rules:
- The feature must NOT exist in click today and must be a plausible addition a maintainer could accept.
- It must change behaviour, rules or interactions in a way that is substantively different from every
  task listed under ALREADY COVERED (renaming or rewording is not a new task).
- Not a bug fix. No security exploits, no network access, no real credentials.
- Tests must FAIL on unmodified click and PASS with your implementation; existing click tests must keep passing.
- Do not change to_info_dict() output or any existing help output.
- instruction.md must specify every behaviour the tests check (exact messages, names, defaults) but must
  not contain implementation code.
- Edits: each anchor must be an EXACT substring that occurs exactly once in the file shown, OR use
  {"insertion_point": NAME, "text": ...} with one of the named insertion points.
- Provide 3-5 mutants: realistic wrong implementations (old text -> new text inside your solved code) that
  your tests must catch.
Return ONLY one JSON object with keys:
task_id, title, category, difficulty, instruction, edits, test_module, test_code, novelty_terms, mutants.
test_module must start with "test_forge_".
"""


def _excerpt(repo: Path, path: str, pattern: str, before: int = 5, after: int = 60) -> str:
    lines = (repo / path).read_text(encoding="utf-8").splitlines()
    for i, ln in enumerate(lines):
        if re.search(pattern, ln):
            return f"--- {path} (lines {max(0, i - before) + 1}-{i + after}) ---\n" + "\n".join(lines[max(0, i - before):i + after])
    return ""


def build_prompt(repo: Path, covered: List[TaskSpec], exemplar: TaskSpec, feedback: str = "") -> str:
    ctx = "\n\n".join(filter(None, [
        _excerpt(repo, "src/click/__init__.py", r"from \.types import", 2, 20),
        _excerpt(repo, "src/click/types.py", r"^class UUIDParameterType", 2, 30),
        _excerpt(repo, "src/click/core.py", r"^class Option\(Parameter\)", 0, 140),
        _excerpt(repo, "src/click/core.py", r"    def format_help\(self, ctx", 0, 70),
        _excerpt(repo, "src/click/termui.py", r"^def confirm\(", 0, 40),
    ]))
    cov = "\n".join(f"- [{s.category}] {s.title} (API: {', '.join(s.touched_api)})" for s in covered)
    points = "\n".join(f"- {k}: {v[0]} ({v[2]} the anchor)" for k, v in INSERTION_POINTS.items())
    fb = f"\n\nYOUR PREVIOUS ATTEMPT WAS REJECTED BY THE VALIDATION GATE:\n{feedback}\nFix it and return the full JSON again." if feedback else ""
    return (f"ALREADY COVERED:\n{cov}\n\nNAMED INSERTION POINTS:\n{points}\n\n"
            f"CLICK SOURCE EXCERPTS (base commit):\n{ctx}\n\n"
            f"EXAMPLE OF A COMPLETE, ACCEPTED TASK (format reference only, do not copy the feature):\n{dump(exemplar)}"
            f"{fb}")


def parse_proposal(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in model output")
    d = json.loads(m.group(0))
    edits = []
    for e in d.get("edits", []):
        if "insertion_point" in e:
            path, anchor, mode = INSERTION_POINTS[e["insertion_point"]]
            edits.append({"path": path, "anchor": anchor, "text": e["text"], "mode": mode})
        else:
            edits.append({k: e[k] for k in ("path", "anchor", "text", "mode") if k in e})
    d["edits"] = edits
    d["task_id"] = re.sub(r"[^a-z0-9-]", "-", d.get("task_id", "proposal").lower())[:60]
    d["family"] = "llm:" + d["task_id"]
    return d


def jaccard(a: str, b: str) -> float:
    ta, tb = set(re.findall(r"[a-z_]{4,}", a.lower())), set(re.findall(r"[a-z_]{4,}", b.lower()))
    return len(ta & tb) / max(1, len(ta | tb))


def diversity_guard(spec: TaskSpec, covered: List[TaskSpec], max_sim: float = 0.45) -> Optional[str]:
    for c in covered:
        sim = jaccard(spec.instruction, c.instruction)
        if sim > max_sim:
            return f"too similar to '{c.task_id}' (instruction similarity {sim:.2f} > {max_sim})"
        if set(spec.novelty_terms) & set(c.novelty_terms):
            return f"reuses identifiers of '{c.task_id}'"
    return None


# ------------------------------ providers ------------------------------
def gemini(model: str) -> Callable[[str, str], str]:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("Set GEMINI_API_KEY in your environment (never paste keys into files).")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def call(system: str, prompt: str) -> str:
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"}}
        req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        with urllib.request.urlopen(req, timeout=300) as r:
            data = json.load(r)
        return data["candidates"][0]["content"]["parts"][0]["text"]
    return call


def replay(folder: Path) -> Callable[[str, str], str]:
    files = sorted(folder.glob("*.json"))
    it = iter(files)

    def call(system: str, prompt: str) -> str:
        return next(it).read_text(encoding="utf-8")
    return call


def propose_loop(factory, repo: Path, covered: List[TaskSpec], exemplar: TaskSpec,
                 llm: Callable[[str, str], str], n: int, retries: int, log_dir: Path) -> List[dict]:
    log_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for i in range(n):
        feedback = ""
        for attempt in range(retries + 1):
            stamp = f"{i:02d}-{attempt}"
            try:
                raw = llm(SYSTEM, build_prompt(repo, covered, exemplar, feedback))
            except StopIteration:
                return results
            (log_dir / f"{stamp}.raw.txt").write_text(raw, encoding="utf-8")
            try:
                spec = spec_from_dict(parse_proposal(raw))
            except Exception as e:  # malformed proposal
                feedback = f"Could not parse your JSON: {e}"
                results.append({"proposal": stamp, "accepted": False, "reason": feedback})
                continue
            why = diversity_guard(spec, covered)
            if why:
                feedback = f"Diversity guard: {why}. Propose a different kind of feature."
                results.append({"proposal": stamp, "task_id": spec.task_id, "accepted": False, "reason": feedback})
                continue
            ev = factory.run(spec)
            ev["proposal"] = stamp
            results.append(ev)
            if ev["accepted"]:
                covered.append(spec)
                (log_dir / f"{stamp}.accepted.json").write_text(dump(spec), encoding="utf-8")
                break
            bad = {k: v for k, v in ev["gates"].items() if not v.get("ok")}
            feedback = json.dumps(bad, indent=1, default=str)[:3000]
        time.sleep(1)
    return results
