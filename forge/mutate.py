"""Automatic mutation operators applied to the lines a reference solution adds.

Hand-written mutants (in each blueprint) encode *semantic* mistakes a coding
agent is likely to make. These automatic operators add breadth: if feature
tests survive a flipped comparison or a negated condition, the tests are too
weak and the task is rejected.
"""
from __future__ import annotations

import random
import re
from pathlib import Path
from typing import List

from .blueprint import Mutant

OPERATORS = [
    (r" <= ", " < ", "<= -> <"),
    (r" >= ", " > ", ">= -> >"),
    (r" < ", " <= ", "< -> <="),
    (r" > ", " >= ", "> -> >="),
    (r" == ", " != ", "== -> !="),
    (r" != ", " == ", "!= -> =="),
    (r" and ", " or ", "and -> or"),
    (r" or ", " and ", "or -> and"),
    (r"\bif not ", "if ", "drop 'not'"),
    (r"\bTrue\b", "False", "True -> False"),
    (r"\.lower\(\)", "", "drop .lower()"),
    (r"\breturn (\w+)$", r"return None", "return None"),
]


def auto_mutants(repo: Path, patch: str, limit: int = 8, seed: int = 0) -> List[Mutant]:
    current = None
    cands: List[Mutant] = []
    in_doc = False
    for ln in patch.splitlines():
        if ln.startswith("+++ b/"):
            current = ln[6:]
            in_doc = False
            continue
        if not ln.startswith("+") or ln.startswith("+++") or current is None:
            continue
        code = ln[1:]
        stripped = code.strip()
        # skip docstrings: only real code is mutated
        quotes = stripped.count('"""') + stripped.count("\'\'\'")
        if in_doc or quotes:
            if quotes % 2 == 1:
                in_doc = not in_doc
            continue
        if not stripped or stripped.startswith(("#", '"""', "'", '"', ":param", "raise TypeError")):
            continue
        src = (repo / current).read_text(encoding="utf-8")
        if src.count(code) != 1:
            continue
        for pat, rep, why in OPERATORS:
            if re.search(pat, code):
                new = re.sub(pat, rep, code, count=1)
                if new != code:
                    cands.append(Mutant(current, code, new, f"auto: {why} in `{stripped[:60]}`"))
    rng = random.Random(seed)
    rng.shuffle(cands)
    return cands[:limit]
