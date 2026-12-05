"""Write a task as a Harbor 0.25 task package.

    <task>/
      instruction.md          only file the coding agent reads
      task.toml               metadata incl. 40-char base_commit
      environment/Dockerfile  click checked out at base_commit, deps installed
      solution/solve.sh       applies solution.patch (used by the oracle agent)
      solution/solution.patch
      tests/test.sh           runs the suite in the container, writes reward.txt
      tests/compute_reward.py reward rule from the Innodata brief
      tests/<test_module>.py  NEW feature tests (copied into repo at verify time)
      tests/fail_to_pass.json SWE-bench style id lists
      tests/pass_to_pass.json
"""
from __future__ import annotations

import json
import textwrap
from pathlib import Path
from typing import List

from .blueprint import TaskSpec

PYTEST_PIN = "8.4.1"

DOCKERFILE = """FROM python:3.12-slim

RUN apt-get update \\
 && apt-get install -y --no-install-recommends git less \\
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# Starting point: an unmodified upstream commit of pallets/click.
RUN git clone https://github.com/pallets/click.git /app \\
 && git -C /app checkout {commit} \\
 && git -C /app rev-parse HEAD
RUN pip install --no-cache-dir -e /app "pytest=={pytest}"
"""

SOLVE_SH = """#!/bin/bash
set -euo pipefail
cd /app
git apply --whitespace=nowarn /solution/solution.patch
"""

TEST_SH = """#!/bin/bash
# Verifier for a clickforge task. Runs inside the task container from /app.
mkdir -p /logs/verifier
cd /app
# Install the hidden feature tests (the agent never sees them).
cp /tests/{test_module} /app/tests/{test_module}
python -m pytest -p no:cacheprovider -q -o junit_family=xunit2 \\
  --junitxml=/logs/verifier/junit.xml tests > /logs/verifier/pytest.log 2>&1
python /tests/compute_reward.py /logs/verifier/junit.xml \\
  /tests/fail_to_pass.json /tests/pass_to_pass.json > /logs/verifier/reward.txt \\
  || echo 0 > /logs/verifier/reward.txt
cat /logs/verifier/reward.txt
"""

COMPUTE_REWARD = '''"""Reward rule from the Innodata brief.

* any pass_to_pass (regression) test not passing -> 0.0
* otherwise share of fail_to_pass (feature) tests that pass (1.0 = all)
Prints the reward to stdout. Details go to stderr for debugging.
"""
import json
import sys
import xml.etree.ElementTree as ET


def key(nodeid):
    base, bracket, params = nodeid.partition("[")  # parametrize ids may contain '::'
    path, *rest = base.split("::")
    mod = path[:-3].replace("/", ".") if path.endswith(".py") else path.replace("/", ".")
    return ".".join([mod, *rest[:-1]]) + "::" + rest[-1] + bracket + params


def main(junit, f2p_path, p2p_path):
    outcomes = {}
    try:
        root = ET.parse(junit).getroot()
    except Exception as exc:  # no report -> environment problem, fail closed
        print(f"cannot read junit: {exc}", file=sys.stderr)
        print("0")
        return
    for tc in root.iter("testcase"):
        k = tc.get("classname", "") + "::" + tc.get("name", "")
        if tc.find("failure") is not None or tc.find("error") is not None:
            outcomes[k] = "failed"
        elif tc.find("skipped") is not None:
            outcomes[k] = "skipped"
        else:
            outcomes[k] = "passed"
    f2p = json.load(open(f2p_path, encoding="utf-8"))
    p2p = json.load(open(p2p_path, encoding="utf-8"))
    broken = [t for t in p2p if outcomes.get(key(t)) != "passed"]
    if broken:
        print(f"{len(broken)} regression tests not passing, e.g. {broken[:3]}", file=sys.stderr)
        print("0")
        return
    passed = sum(outcomes.get(key(t)) == "passed" for t in f2p)
    reward = passed / len(f2p) if f2p else 0.0
    print(f"feature tests passing: {passed}/{len(f2p)}", file=sys.stderr)
    print(round(reward, 4) if reward not in (0.0, 1.0) else int(reward))


if __name__ == "__main__":
    main(*sys.argv[1:4])
'''


def toml_str(s: str) -> str:
    return json.dumps(s)


def write_task(out: Path, spec: TaskSpec, *, commit: str, tag: str, patch: str,
               f2p: List[str], p2p: List[str], extra_meta: dict) -> Path:
    d = out / spec.task_id
    (d / "environment").mkdir(parents=True, exist_ok=True)
    (d / "solution").mkdir(exist_ok=True)
    (d / "tests").mkdir(exist_ok=True)

    (d / "instruction.md").write_text(spec.instruction.strip() + "\n", encoding="utf-8")
    (d / "environment" / "Dockerfile").write_text(DOCKERFILE.format(commit=commit, pytest=PYTEST_PIN), encoding="utf-8")
    (d / "solution" / "solution.patch").write_text(patch, encoding="utf-8")
    (d / "solution" / "solve.sh").write_text(SOLVE_SH, encoding="utf-8")
    (d / "tests" / "test.sh").write_text(TEST_SH.format(test_module=spec.test_module), encoding="utf-8")
    (d / "tests" / "compute_reward.py").write_text(COMPUTE_REWARD, encoding="utf-8")
    (d / "tests" / spec.test_module).write_text(spec.test_code, encoding="utf-8")
    (d / "tests" / "fail_to_pass.json").write_text(json.dumps(f2p, indent=1), encoding="utf-8")
    (d / "tests" / "pass_to_pass.json").write_text(json.dumps(p2p, indent=1), encoding="utf-8")
    for f in ("solution/solve.sh", "tests/test.sh"):
        (d / f).chmod(0o755)

    meta_lines = "\n".join(f"{k} = {toml_str(str(v)) if not isinstance(v, (int, float, bool)) else str(v).lower() if isinstance(v, bool) else v}"
                           for k, v in extra_meta.items())
    toml = f"""schema_version = "1.4"

[task]
name = {toml_str("clickforge/" + spec.task_id)}
description = {toml_str(spec.title)}
keywords = {json.dumps(["click", "python", "feature-development", spec.category])}

[metadata]
repo = "https://github.com/pallets/click"
base_commit = {toml_str(commit)}
base_tag = {toml_str(tag)}
license = "BSD-3-Clause"
family = {toml_str(spec.family)}
category = {toml_str(spec.category)}
difficulty = {toml_str(spec.difficulty)}
test_module = {toml_str(spec.test_module)}
generator = "clickforge"
{meta_lines}

[verifier]
timeout_sec = 900.0
# Shared on purpose: the verifier must grade the agent's edited /app. Hidden
# feature tests and the reward script live in /tests, which the agent never sees.
environment_mode = "shared"

[agent]
timeout_sec = 1800.0

[environment]
build_timeout_sec = 900.0
"""
    (d / "task.toml").write_text(toml, encoding="utf-8")
    return d
