"""Aspect definitions shared by the programs.

The calendar writes aspects as verbs ("Jupiter square Saturn"), the natal
app as nouns ("Sun Square Moon"); both come from this one table. Minor
aspects are added when the natal app needs them (its phase 5).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Aspect:
    angle: int    # degrees
    noun: str     # "Square"
    verb: str     # "square"
    major: bool


ASPECTS = (
    Aspect(0, "Conjunction", "conjunct", True),
    Aspect(60, "Sextile", "sextile", True),
    Aspect(90, "Square", "square", True),
    Aspect(120, "Trine", "trine", True),
    Aspect(180, "Opposition", "opposite", True),
)
