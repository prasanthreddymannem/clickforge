"""TaskSpec <-> JSON, so LLM proposals and hand-written blueprints share one format."""
from __future__ import annotations

import json
from dataclasses import asdict

from .blueprint import Edit, Mutant, TaskSpec


def spec_to_dict(spec: TaskSpec) -> dict:
    return asdict(spec)


def spec_from_dict(d: dict) -> TaskSpec:
    d = dict(d)
    d["edits"] = [Edit(**e) for e in d.get("edits", [])]
    d["mutants"] = [Mutant(**m) for m in d.get("mutants", [])]
    d.setdefault("touched_api", [])
    d.setdefault("family", d.get("task_id", "proposal"))
    allowed = TaskSpec.__dataclass_fields__.keys()
    return TaskSpec(**{k: v for k, v in d.items() if k in allowed})


def dump(spec: TaskSpec) -> str:
    return json.dumps(spec_to_dict(spec), indent=1)
