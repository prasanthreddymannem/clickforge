"""Human-readable validation report (Markdown) built from evidence.json."""
from __future__ import annotations

from pathlib import Path
from typing import List


def write_report(out: Path, commit: str, tag: str, evidence: List[dict]) -> Path:
    acc = [e for e in evidence if e["accepted"]]
    L = [f"# clickforge validation report", "",
         f"* Repository: pallets/click @ `{tag}` (`{commit}`)",
         f"* Candidates: {len(evidence)}, accepted: **{len(acc)}**, rejected: {len(evidence) - len(acc)}", "",
         "| Task | Category | Difficulty | F2P | P2P | nop | oracle | flaky | mutants killed | novelty | leak |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for e in evidence:
        g = e["gates"]
        c = e.get("counts", {})
        mk = g.get("mutation", {})
        f = lambda k, key="ok": ("✅" if g.get(k, {}).get(key) else "❌") if k in g else "–"
        L.append(f"| `{e['task_id']}` | {e['category']} | {e['difficulty']} | {c.get('fail_to_pass', '–')} | "
                 f"{c.get('pass_to_pass', '–')} | {f('nop')} {g.get('nop', {}).get('reward', '')} | "
                 f"{f('oracle')} {g.get('oracle', {}).get('reward', '')} | {f('flaky')} | "
                 f"{mk.get('killed', 0)}/{mk.get('total', 0)} | {f('novelty')} | {f('leak')} |")
    L += ["", "## Mutation testing details", ""]
    for e in evidence:
        mk = e["gates"].get("mutation")
        if not mk:
            continue
        L.append(f"### `{e['task_id']}`")
        for r in mk["results"]:
            L.append(f"* {'✅ killed' if r['status'] == 'killed' else '⚠️ ' + r['status']} - {r['why']}")
        L.append("")
    rej = [e for e in evidence if not e["accepted"]]
    if rej:
        L += ["## Rejected candidates", ""]
        for e in rej:
            bad = {k: v for k, v in e["gates"].items() if not v.get("ok")}
            L.append(f"* `{e['task_id']}`: failed {', '.join(bad)}")
    p = out / "REPORT.md"
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    return p
