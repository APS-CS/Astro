"""Aspect definitions shared by the programs.

The calendar writes aspects as verbs ("Jupiter square Saturn"), the natal
app as nouns ("Sun Square Moon"); both come from this one table. Minor
aspects are added when the natal app needs them (its phase 5).

The orbs are those of astro-seek.com, the natal app's reference.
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

# Default orbs of astro-seek.com, from its FAQ on aspect orbs
# (astro-seek.com/faq?question=31): 7°00′ for the major aspects, 10°00′ when
# the Sun or Moon takes part; 4°00′ for the sextile, enlarged by 1°30′ to
# 5°30′ when the Sun or Moon takes part. The limit is inclusive and compared
# with the exact orb (the FAQ: a Sun sextile Mars with orb 5°30′01″ is not
# shown). Confirmed by astro-seek's export of the natal reference chart
# (natal specification steps 2-3, section 1.2).
ORB_MAJOR = 7.0
ORB_MAJOR_LUMINARY = 10.0
ORB_SEXTILE = 4.0
ORB_SEXTILE_LUMINARY = 5.5


def orb_limit(aspect: Aspect, luminary: bool) -> float:
    """The largest orb, in degrees, at which the aspect counts; luminary is
    True when the Sun or the Moon takes part."""
    if aspect.angle == 60:
        return ORB_SEXTILE_LUMINARY if luminary else ORB_SEXTILE
    return ORB_MAJOR_LUMINARY if luminary else ORB_MAJOR
