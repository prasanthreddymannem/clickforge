"""Feature blueprints.

A blueprint is a *family* of feature-development tasks for pallets/click.
It knows how to:
  * describe the feature to an AI coding system (instruction.md),
  * implement it (anchored source edits -> reference patch),
  * test it (a new pytest module whose tests must FAIL before and PASS after),
  * break it on purpose (hand-written mutants on top of automatic ones),
  * prove novelty (identifiers that must not exist anywhere upstream).

Blueprints are parameterised by a `variant` dict so the factory can emit
several concrete tasks per family; families differ in behaviour, rules or
interactions, which is what the brief means by substantive variation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple


@dataclass
class Edit:
    """Insert or replace code in a repo file, located by an exact anchor string.

    mode = "after"   -> insert `text` right after the anchor
           "before"  -> insert `text` right before the anchor
           "replace" -> replace the anchor with `text`
    The anchor must occur exactly once; otherwise the factory rejects the task
    (this protects us from silently patching the wrong place on a new commit).
    """
    path: str
    anchor: str
    text: str
    mode: str = "after"


@dataclass
class Mutant:
    """A deliberately wrong implementation: replace `old` by `new` in the SOLVED repo."""
    path: str
    old: str
    new: str
    why: str


@dataclass
class TaskSpec:
    task_id: str
    family: str
    title: str
    category: str              # e.g. "new-param-type", "param-interaction"
    difficulty: str            # easy | medium | hard
    instruction: str           # markdown shown to the coding agent
    edits: List[Edit]
    test_module: str           # file name placed under tests/ in the repo
    test_code: str
    novelty_terms: List[str]   # must not appear in upstream src/ at ANY branch head
    mutants: List[Mutant] = field(default_factory=list)
    touched_api: List[str] = field(default_factory=list)


@dataclass
class Blueprint:
    family: str
    category: str
    variants: List[Dict]
    build: Callable[[Dict], TaskSpec]

    def tasks(self) -> List[TaskSpec]:
        return [self.build(v) for v in self.variants]
