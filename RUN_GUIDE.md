# Run guide (Windows / macOS / Linux)

Everything except step 5 works without Docker.

## 0. One-time setup

| Tool | Get it | Check |
|---|---|---|
| Python 3.11+ | python.org (Windows: tick "Add python to PATH") | `python --version` |
| Git | git-scm.com | `git --version` |
| Docker Desktop | docker.com/products/docker-desktop (start it once) | `docker info` |

> **Windows:** run the commands below in **Git Bash** (installed with Git). Docker Desktop
> must use the WSL 2 backend (the default).

## 1. Get the project and the target repository

```bash
cd clickforge                      # folder from the zip / GitHub repo
git clone https://github.com/pallets/click.git upstream-click
python -m venv .venv
source .venv/bin/activate           # Git Bash on Windows: source .venv/Scripts/activate
pip install -r requirements.txt          # + requirements-harbor.txt for the Docker step
git -C upstream-click checkout 8.5.1   # install the BASE release (test ids include the version)
pip install -e upstream-click          # click's own tests read the installed package metadata
```

## 2. Unit tests for the factory

```bash
python -m pytest -q tests
```

## 3. Generate and validate all tasks (about 1.5 minutes)

```bash
python -m forge generate --repo upstream-click --ref 8.5.1 --out out
```

Expected ending: `6/6 candidate tasks accepted`. Open `out/REPORT.md` for the table.

## 4. Rehearse the shipped scripts without Docker

```bash
python -m forge selftest --repo upstream-click --out out
```

Expected: `[PASS] ... nop=0.0 oracle=1.0` for every task.

## 5. Official Harbor checks in Docker (the judges' validation matrix)

Start Docker Desktop first, then:

```bash
python -m forge harbor --out out
```

This runs, for each task:

```bash
harbor run -p out/tasks/<task> -a nop    -k 1 -o out/harbor-jobs/<task>/nop    --no-delete -y   # expect 0.0
harbor run -p out/tasks/<task> -a oracle -k 1 -o out/harbor-jobs/<task>/oracle --no-delete -y   # expect 1.0
```

and writes `out/harbor_results.json`. The first run builds the images (a few minutes).
Expected ending: `ALL HARBOR CHECKS PASSED`.

## 6. (Optional) LLM proposals: the factory invents new tasks

```bash
export GEMINI_API_KEY="your-key"      # from aistudio.google.com; never put it in a file
python -m forge propose --repo upstream-click -n 3 --out out_llm
```

Each proposal goes through the same gates; rejected proposals are repaired up to two
times. Everything is logged in `out_llm/proposals/`.

The offline demo needs no key:

```bash
python -m forge propose --provider replay --replay-dir examples/replay -n 1 --repo upstream-click --out out_replay
```

## 7. (Optional) Evaluate a real AI coding agent on the tasks

Harbor ships agents such as `claude-code`, `codex` and `gemini-cli`. For example:

```bash
export GEMINI_API_KEY="your-key"
harbor run -p out/tasks/click-path-allowed-extensions -a gemini-cli -k 1 -o out/agent-runs --no-delete -y
```

The reward (0 to 1) shows how much of the feature the agent implemented correctly
without breaking click.

## Troubleshooting

* `docker: command not found` or `Cannot connect to the Docker daemon`: start Docker Desktop and wait until it says "running".
* Image build fails on `git clone`: the build needs internet; retry on a stable network.
* Windows line endings: if `test.sh` fails with `\r`, run `git config --global core.autocrlf false` and re-clone.
