# clickforge: a self-validating feature-task factory for `pallets/click`

**Innodata AI Hackathon, Track 1: Coding Task Factory**
Author: Prasanth Reddy Mannem

clickforge reads a clean clone of [pallets/click](https://github.com/pallets/click) at a
release commit and produces **Harbor 0.25 task packages**: realistic *new-feature*
tasks for evaluating AI coding systems. Each package contains a requirement document, a
reference implementation, hidden feature tests and the full regression suite.

The factory's core design decision: **nothing ships unless it proves itself**. Every
candidate task (hand-designed blueprint or LLM proposal) passes through the same seven
automatic gates, and every accept or reject decision is logged as evidence.

```
blueprints/  ─┐                      ┌─ G1 anchors   edits land exactly once at the base commit
LLM proposals ┼─> candidate TaskSpec ┼─ G2 novelty   feature identifiers absent upstream (tag AND main)
(repair loop) ┘                      ├─ G3 leak      requirement text contains no solution code
                                     ├─ G4 nop       base repo: feature tests fail, regressions pass -> 0.0
                                     ├─ G5 oracle    base + solution: everything passes           -> 1.0
                                     ├─ G6 flaky     feature tests stable across 3 runs
                                     └─ G7 mutation  deliberately wrong solutions are caught
                                              │
                                   accepted ──┴──> Harbor package + evidence.json + REPORT.md
```

## Results (click 8.5.1 @ `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)

| Task | Kind of change | Difficulty | Feature tests | Regression tests | nop | oracle | Mutants caught |
|---|---|---|---|---|---|---|---|
| `click-duration-param-type` | new parameter type (unit grammar, ordering rule, bounds) | medium | 24 | 2434 | 0.0 | 1.0 | 12/12 |
| `click-bytesize-param-type` | new parameter type (SI vs binary unit systems) | medium | 30 | 2434 | 0.0 | 1.0 | 12/12 |
| `click-option-exclusive-with` | interaction between parameters (parameter sources, ordering) | hard | 10 | 2434 | 0.0 | 1.0 | 5/5 |
| `click-group-command-aliases` | command dispatch, registration rules, help listing | hard | 10 | 2434 | 0.0 | 1.0 | 7/7 |
| `click-path-allowed-extensions` | validation rule inside an existing type | easy | 17 | 2434 | 0.0 | 1.0 | 11/11 |
| `click-help-examples-section` | help-page rendering pipeline | medium | 7 | 2434 | 0.0 | 1.0 | 8/8 |

* **6/6 accepted**, **55/55 mutants killed**, no flaky tests, no instruction leaks.
* **Official Harbor 0.25 validation in Docker: 12/12 checks passed** (nop = 0.0 and oracle = 1.0 for
  every task; Docker Desktop + WSL2 Ubuntu, arm64). Results: `out/harbor_results.json`.
* The six tasks touch different subsystems (`types.py`, `Option`, `Command`, `Group`,
  `Path`, `HelpFormatter` pipeline) and test different behaviour: parsing grammars,
  cross-parameter rules, dispatch, filesystem validation and output formatting.
* Full per-task evidence: `out/evidence.json`; readable summary: `out/REPORT.md`.

## Quick start

```bash
# 1. clone the target repository (the pipeline never modifies this clone)
git clone https://github.com/pallets/click.git upstream-click

# 2. environment for the factory (click's tests need only pytest)
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt          # + requirements-harbor.txt for the Docker step
git -C upstream-click checkout 8.5.1   # install the BASE release (test ids include the version)
pip install -e upstream-click          # click's own tests read the installed package metadata

# 3. generate + validate all tasks (about 1.5 minutes, no Docker needed)
python -m forge generate --repo upstream-click --ref 8.5.1 --out out

# 4. rehearse each package's own solve.sh / test.sh without Docker
python -m forge selftest --repo upstream-click --out out

# 5. authoritative Harbor validation in Docker (nop -> 0.0, oracle -> 1.0)
python -m forge harbor --out out

# 6. (optional) let an LLM propose more tasks; the same gate decides
export GEMINI_API_KEY=...            # never commit keys
python -m forge propose --repo upstream-click -n 3 --out out
```

A container for the factory itself is provided (`Dockerfile.factory`); see `RUN_GUIDE.md`.

## Task package layout (Harbor 0.25)

```
out/tasks/click-duration-param-type/
├── instruction.md            # the only file the coding agent sees
├── task.toml                 # base_commit (40 chars), tag, licence, family, difficulty
├── environment/Dockerfile    # python:3.12-slim + git clone click @ base_commit + pip install -e .
├── solution/solve.sh         # git apply solution.patch (used by Harbor's oracle agent)
├── solution/solution.patch
└── tests/
    ├── test.sh               # copies hidden tests in, runs the full suite, writes reward.txt
    ├── compute_reward.py     # reward rule from the brief (any regression -> 0; else share of F2P)
    ├── test_forge_duration.py
    ├── fail_to_pass.json     # SWE-bench style lists
    └── pass_to_pass.json
```

## Design decisions

**Why blueprints plus an LLM, and not only an LLM?**
Judges re-run the pipeline, and reliability beats volume. The six blueprints give a
deterministic, reproducible core: same commit in, byte-identical tasks out. The
`propose` command adds open-ended generation. An LLM (Gemini by default) receives real
source excerpts, named insertion points, a complete accepted task as a format example
and the list of tasks already covered. Its proposal must then pass the *same* gates.
On failure the gate output is fed back for up to two repair attempts. The model can
only propose; it never decides.

**Variation strategy.** Variation is enforced, not hoped for:
1. each blueprint targets a different subsystem and kind of behaviour (see table);
2. LLM proposals pass a *diversity guard* that rejects them when the instruction's
   token overlap with any covered task exceeds 0.45, or when they reuse another task's
   identifiers;
3. novelty terms are checked against both the base tag and upstream `main`, so a task
   is never "implement something that already exists".

**Why mutation testing?** A fail-to-pass test proves a feature is *missing*; it does not
prove a *wrong* implementation would be caught. Each task ships hand-written semantic
mutants (mistakes an agent would plausibly make: non-inclusive bounds, ignored flags,
wrong message order, case sensitivity) plus up to 8 automatic operator mutants on the
solution's code lines (docstrings excluded). Every hand-written mutant must be killed,
and at least 80% overall. The gate caught real weaknesses during development: two tests
that passed without the feature, one redundant branch (an equivalent mutant) and one
meaningless mutant. They were fixed and are listed in the evidence log.

**Reproducibility.** Generation is deterministic: a fresh unzip, a fresh clone and a
fresh virtualenv produce byte-identical task packages. Testing in a clean environment
exposed two traps that a "works on my machine" pipeline would ship:
1. click's suite reads the *installed* package metadata, so the factory must run with
   click installed;
2. one upstream test id embeds the installed version (`...__version__-8.5.1]`). Installing
   from `main` would generate a `pass_to_pass.json` that never matches the Docker image,
   and every oracle run would score 0. The factory now refuses to run unless the
   installed click metadata equals the base release.

3. The first real Docker run found that click's pager tests call the `less` program,
   which `python:3.12-slim` does not include, so 24 regression tests failed in the
   container and every oracle scored 0. The task image now installs `less`, and
   Harbor scores 1.0. The local rehearsal could not catch this, which is why the
   Docker check is part of the pipeline.

**Why `environment_mode = "shared"`?** Harbor's linter suggests a separate verifier. A
separate verifier starts from a fresh copy of the environment, which would discard the
agent's changes; Innodata's nop/oracle semantics require grading the agent's `/app`.
Hidden tests and the reward script stay in `/tests`, which the agent never sees, and
the verifier copies them in only at grading time.

**Anchored edits.** Solutions are expressed as edits anchored on exact source snippets
that must occur exactly once. If click changes, the task is rejected rather than
patched in the wrong place.

**Requirement clarity.** Each `instruction.md` states every behaviour the tests check:
names, defaults, exact error messages, ordering rules and what must *not* change
(`to_info_dict()`, existing help). The leak gate guarantees it contains no solution code.

## Assumptions and limits

* Base commit: the `8.5.1` release tag; all 2,434 upstream tests pass there.
* Verification runs offline; the Docker image fetches click only at build time.
* LLM proposals need an API key and network access. The offline `replay` provider
  (`examples/replay/`) demonstrates the full loop deterministically: a duplicate proposal
  is rejected by the diversity guard, a proposal with a bad anchor is rejected by G1
  and repaired, and the repaired version is accepted.

## Tools and models used (declared as required by the rules)

* Python 3.12, git, pytest 8.4.1 inside task containers, Harbor 0.25.0, Docker.
* LLM in the pipeline (optional `propose` step): Google Gemini (`gemini-2.5-pro` by default).
* AI coding assistant used during development: Anthropic Claude (design discussion,
  code drafting, documentation). All generated code was run and verified by the
  pipeline's own gates.

## Repository map

```
forge/
  blueprint.py        TaskSpec / Edit / Mutant data model
  blueprints/         six feature families (instruction, solution edits, tests, mutants)
  pipeline.py         validation gates G1-G7 and acceptance
  mutate.py           automatic mutation operators
  harbor_pkg.py       Harbor package writer (Dockerfile, test.sh, reward rule, task.toml)
  propose.py          LLM proposal + diversity guard + repair loop
  selftest.py         Docker-free rehearsal of the shipped scripts
  report.py           REPORT.md
tests/                unit tests for the factory itself
examples/replay/      offline LLM-proposal demo
out/                  generated tasks + evidence (committed as sample output)
```
