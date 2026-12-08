"""Git / pytest helpers used by the factory. Everything runs locally and offline."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from .blueprint import Edit, Mutant


class FactoryError(RuntimeError):
    pass


def sh(cmd: List[str], cwd: Path | None = None, check: bool = True, env=None) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if check and p.returncode != 0:
        raise FactoryError(f"command failed: {' '.join(cmd)}\n{p.stdout}\n{p.stderr}")
    return p


def head_commit(repo: Path) -> str:
    return sh(["git", "rev-parse", "HEAD"], cwd=repo).stdout.strip()


def fresh_checkout(source: Path, commit: str) -> Path:
    """Clean, isolated checkout of `commit` (never touches the source clone)."""
    tmp = Path(tempfile.mkdtemp(prefix="clickforge-"))
    sh(["git", "clone", "-q", "--no-hardlinks", str(source), str(tmp / "repo")])
    sh(["git", "checkout", "-q", commit], cwd=tmp / "repo")
    sh(["git", "config", "user.email", "forge@local"], cwd=tmp / "repo")
    sh(["git", "config", "user.name", "clickforge"], cwd=tmp / "repo")
    return tmp / "repo"


def apply_edits(repo: Path, edits: Iterable[Edit]) -> None:
    for e in edits:
        f = repo / e.path
        src = f.read_text(encoding="utf-8")
        n = src.count(e.anchor)
        if n != 1:
            raise FactoryError(f"anchor occurs {n}x in {e.path} (must be exactly 1): {e.anchor[:60]!r}")
        if e.mode == "after":
            src = src.replace(e.anchor, e.anchor + e.text)
        elif e.mode == "before":
            src = src.replace(e.anchor, e.text + e.anchor)
        elif e.mode == "replace":
            src = src.replace(e.anchor, e.text)
        else:
            raise FactoryError(f"unknown edit mode {e.mode}")
        f.write_text(src, encoding="utf-8")


def apply_mutant(repo: Path, m: Mutant) -> None:
    f = repo / m.path
    src = f.read_text(encoding="utf-8")
    if src.count(m.old) != 1:
        raise FactoryError(f"mutant anchor occurs {src.count(m.old)}x: {m.old[:60]!r}")
    f.write_text(src.replace(m.old, m.new), encoding="utf-8")


def diff(repo: Path) -> str:
    return sh(["git", "diff", "--no-color", "--", "src"], cwd=repo).stdout


def repo_env(repo: Path) -> dict:
    """Make sure the checkout under test is what `import click` resolves to."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _pytest_environment_args() -> List[str]:
    """Skip pager integration tests only on hosts without the external less binary.

    Click's echo_via_pager tests explicitly exercise the `less` executable. Hosted
    containers may not provide OS package installation (for example, Render's
    read-only build environment), so those environment-dependent tests cannot run
    there. All other upstream tests remain in the baseline and regression gates.
    """
    return [] if shutil.which("less") else ["-k", "not test_echo_via_pager"]


def pytest_junit(repo: Path, python: str, targets: List[str], extra: List[str] | None = None) -> Dict[str, str]:
    """Run pytest and return {nodeid: outcome} parsed from JUnit XML.

    outcome in {"passed", "failed", "skipped"}; collection errors count as failed.
    """
    with tempfile.TemporaryDirectory() as td:
        xml = Path(td) / "junit.xml"
        cmd = [python, "-m", "pytest", "-p", "no:cacheprovider", "-q", "-o", "junit_family=xunit2",
               f"--junitxml={xml}", *_pytest_environment_args(), *(extra or []), *targets]
        p = subprocess.run(cmd, cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace", env=repo_env(repo))
        if not xml.exists():
            return {"__session__": "failed"}
        return parse_junit(xml.read_text(encoding="utf-8"))


def parse_junit(text: str) -> Dict[str, str]:
    root = ET.fromstring(text)
    out: Dict[str, str] = {}
    for tc in root.iter("testcase"):
        key = junit_key(tc.get("classname", ""), tc.get("name", ""))
        if tc.find("failure") is not None or tc.find("error") is not None:
            out[key] = "failed"
        elif tc.find("skipped") is not None:
            out[key] = "skipped"
        else:
            out[key] = "passed"
    if not out and root.iter("error"):
        pass
    return out


def junit_key(classname: str, name: str) -> str:
    return f"{classname}::{name}"


def nodeid_to_key(nodeid: str) -> str:
    """tests/test_a.py::Cls::test_b[x] -> tests.test_a.Cls::test_b[x] (JUnit naming)."""
    base, bracket, params = nodeid.partition("[")   # parametrize ids may contain '::'
    path, *rest = base.split("::")
    mod = path[:-3].replace("/", ".") if path.endswith(".py") else path.replace("/", ".")
    name = rest[-1] + bracket + params
    classes = rest[:-1]
    return junit_key(".".join([mod, *classes]), name)


def collect(repo: Path, python: str, targets: List[str]) -> List[str]:
    p = sh([python, "-m", "pytest", "-p", "no:cacheprovider", "--collect-only", "-q",
            *_pytest_environment_args(), *targets], cwd=repo, check=False, env=repo_env(repo))
    return [ln.strip() for ln in p.stdout.splitlines() if "::" in ln and not ln.startswith(" ")]
