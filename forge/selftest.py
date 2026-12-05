"""Docker-free rehearsal of the exact Harbor scripts shipped in each package.

Runs the package's own solution/solve.sh and tests/test.sh against a clean
checkout, with container paths (/app, /tests, /solution, /logs) remapped to
temporary folders. Expected: nop -> reward 0, oracle -> reward 1.
This is a rehearsal only; the authoritative check is `harbor run` in Docker.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .repo import fresh_checkout


def _run_script(script: Path, mapping: dict, python: str, cwd: Path) -> subprocess.CompletedProcess:
    text = script.read_text(encoding="utf-8")
    import re
    for k in sorted(mapping, key=len, reverse=True):
        text = re.sub(r"(?<![\w/.])" + re.escape(k) + r"(?=/|\s|$)", str(mapping[k]), text)
    text = text.replace("python ", f"{python} ")
    tmp = script.parent / (script.name + ".local")
    tmp.write_text(text, encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(mapping["/app"] / "src"))
    return subprocess.run(["bash", str(tmp)], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)


def selftest(task_dir: Path, source: Path, commit: str, python: str) -> dict:
    out = {}
    for agent in ("nop", "oracle"):
        work = Path(tempfile.mkdtemp(prefix=f"selftest-{agent}-"))
        app = fresh_checkout(source, commit)
        tests, sol, logs = work / "tests", work / "solution", work / "logs"
        shutil.copytree(task_dir / "tests", tests)
        shutil.copytree(task_dir / "solution", sol)
        (logs / "verifier").mkdir(parents=True)
        mapping = {"/app": app, "/tests": tests, "/solution": sol, "/logs": logs}
        if agent == "oracle":
            p = _run_script(sol / "solve.sh", mapping, python, app)
            if p.returncode != 0:
                out[agent] = {"reward": None, "error": p.stderr[-400:]}
                continue
        p = _run_script(tests / "test.sh", mapping, python, app)
        r = (logs / "verifier" / "reward.txt").read_text(encoding="utf-8").strip() if (logs / "verifier" / "reward.txt").exists() else None
        out[agent] = {"reward": float(r) if r else None, "log_tail": p.stdout[-200:] + p.stderr[-300:]}
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(app.parent, ignore_errors=True)
    return out
