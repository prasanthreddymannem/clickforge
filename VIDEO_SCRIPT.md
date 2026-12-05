# Demo video script (about 3 minutes, screen recording + voice)

Record at 1080p. Open beforehand: VS Code on the project, a terminal with the venv active,
Docker Desktop running. Use a large terminal font (18 pt or more).

---

**0:00 to 0:20 Hook** (screen: README top)
> "Hi, I'm Prasanth. This is **clickforge**, a factory that turns the click library into
> realistic feature tasks for testing AI coding agents. One rule drives it: no task ships
> unless it proves itself."

**0:20 to 0:45 The problem** (screen: the gate diagram in the README)
> "A coding benchmark is only as good as its tests. If a test passes without the feature,
> or misses a wrong implementation, the benchmark lies. So every candidate task goes
> through seven automatic gates: anchors, novelty, leak check, nop, oracle, flakiness and
> mutation testing."

**0:45 to 1:30 Run it live** (terminal)
```bash
python -m forge generate --repo upstream-click --ref 8.5.1 --out out
```
> "It starts from the untouched 8.5.1 release, where all 2,434 upstream tests pass. Six
> different features: two new parameter types, mutually exclusive options, command aliases,
> a file-extension rule and a help Examples section. Each one gets nop 0, oracle 1, and
> every deliberately broken solution caught: 55 out of 55 mutants."

**1:30 to 2:00 Inside a task** (VS Code: `out/tasks/click-option-exclusive-with/`)
> "This is the Harbor format: the instruction the agent sees, a Dockerfile pinned to the
> 40-character commit, the reference patch, hidden tests, and fail-to-pass and
> pass-to-pass lists. The instruction states every rule the tests check, exact error
> messages included, and the leak gate guarantees it contains no solution code."
(Show `instruction.md`, then `tests/fail_to_pass.json`.)

**2:00 to 2:25 Harbor in Docker** (terminal)
```bash
python -m forge harbor --out out
```
> "Here is the official validation matrix in Docker: nop gives reward 0, oracle gives
> reward 1, for every task." (Fast-forward the build; show `ALL HARBOR CHECKS PASSED`.)

**2:25 to 2:50 It keeps producing** (terminal)
```bash
python -m forge propose --provider replay --replay-dir examples/replay -n 1 --repo upstream-click --out out_replay
```
> "The factory isn't limited to six tasks. An LLM proposes new features, but the model only
> proposes; the same gates decide. Here a duplicate is rejected by the diversity guard, a
> broken anchor is rejected and repaired, and the repaired task is accepted."

**2:50 to 3:00 Close** (screen: REPORT.md table)
> "Reproducible, validated, varied tasks, with the evidence to prove it. Thank you."

---
Tip: if Harbor's first image build is slow, record that segment separately and cut it.
