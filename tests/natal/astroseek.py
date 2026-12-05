"""Comparison with astro-seek.com's exports, by one rule for every test
(natal specification steps 2-3, section 1.8).

A value must give the same text as astro-seek's, except when our untruncated
value lies at most 1″ from a minute boundary: then the minute on the other
side of exactly that boundary is accepted too, never the one in the other
direction. An aspect whose exact orb lies at most 1″ from the orb limit may
be missing on either side. Every such case is a *boundary case*: it does not
fail the test but is written to stderr, so it is always reported.

Not a test module itself (no test_ prefix); the tests import it.
"""
import os
import re
import sys
from typing import Dict, List, Optional, Tuple

from astrocal.core.angles import SIGNS

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
TOLERANCE_ARCSEC = 1.0
CIRCLE_MINUTES = 360 * 60

def report(what: str) -> None:
    """Write a boundary case to stderr."""
    sys.stderr.write(f"\n  boundary case: {what}\n")


def fixture(name: str) -> Optional[str]:
    """The path of a fixture file, or None if it has not been delivered."""
    path = os.path.join(FIXTURES, name)
    return path if os.path.isfile(path) else None


def accepted_minutes(value_deg: float, circle: bool) -> Tuple[int, Optional[int], float]:
    """(truncated minute, the other accepted minute or None, distance to the
    nearest minute boundary in arcseconds) for a value in degrees.

    With circle=True the minutes count from 0° Aries modulo 360°, so the rule
    also works across a sign boundary (and across 0°/360°).
    """
    total = value_deg * 60.0
    if circle:
        total %= CIRCLE_MINUTES
    minute = int(total // 1)
    above = (total - minute) * 60.0          # arcseconds above the lower boundary
    below = 60.0 - above                     # arcseconds below the upper boundary
    other = None
    if above <= TOLERANCE_ARCSEC:
        other = minute - 1
    elif below <= TOLERANCE_ARCSEC:
        other = minute + 1
    if other is not None and circle:
        other %= CIRCLE_MINUTES
    if other is not None and not circle and other < 0:
        other = None
    return minute, other, min(above, below)


def check_minutes(value_deg: float, theirs: int, circle: bool, what: str) -> Optional[str]:
    """None if astro-seek's minute count is accepted, else a failure message.
    Accepted differences are reported as boundary cases."""
    minute, other, distance = accepted_minutes(value_deg, circle)
    if theirs == minute:
        return None
    if theirs == other:
        report(f"{what}: ours {fmt_minutes(minute, circle)}, astro-seek {fmt_minutes(theirs, circle)}, "
               f"{distance:.2f}″ from the minute boundary")
        return None
    return f"{what}: ours {fmt_minutes(minute, circle)}, astro-seek {fmt_minutes(theirs, circle)}"


def fmt_minutes(minutes: int, circle: bool) -> str:
    if circle:
        sign, within = divmod(minutes, 30 * 60)
        return f"{SIGNS[sign]} {within // 60}°{within % 60:02d}′"
    return f"{minutes // 60}°{minutes % 60:02d}′"


def position_minutes(sign: str, degree: str) -> int:
    """Minutes from 0° Aries for ('Capricorn', "10°06’") or with ′."""
    d, m = re.fullmatch(r"(\d+)°(\d\d)[’′]", degree).groups()
    return SIGNS.index(sign) * 30 * 60 + int(d) * 60 + int(m)


# --- aspect sections of a natal export ----------------------------------------

ASPECT_LINE = re.compile(
    r"(?P<a>.+?) (?P<type>Conjunction|Sextile|Square|Trine|Opposition) (?P<b>.+?) "
    r"\(Orb: (?P<deg>\d+)°(?P<min>\d\d)’, (?P<motion>Applying|Separating)\)$")


def sections(text: str) -> Dict[str, List[str]]:
    """{'Planet aspects': [lines], ...}: the non-empty lines below each
    heading line ('Name:' alone on a line)."""
    found: Dict[str, List[str]] = {}
    current = None
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.endswith(":") and not line.startswith(" ") and "," not in line:
            current = found.setdefault(line[:-1], [])
        elif line and current is not None:
            current.append(line)
    return found


def compare_aspects(ours: List[str], theirs: List[str], exact_orbs: Dict[Tuple[str, str, str], Tuple[float, float]],
                    what: str) -> List[str]:
    """Failure messages comparing two lists of aspect lines.

    exact_orbs maps (a, type, b), as named in the lines, to (exact orb, orb
    limit) in degrees for every pair and aspect type that either side lists
    or that lies near a limit; it lets a line missing on one side be
    accepted when the exact orb is within 1″ of the limit.
    """
    failures = []

    def key(line):
        m = ASPECT_LINE.match(line)
        if not m:
            failures.append(f"{what}: unreadable line {line!r}")
            return None
        return m.group("a"), m.group("type"), m.group("b")

    ours_keys = [key(line) for line in ours]
    theirs_keys = [key(line) for line in theirs]
    if failures:
        return failures

    def near_limit(k):
        if k not in exact_orbs:
            return False
        orb, limit = exact_orbs[k]
        return abs(orb - limit) * 3600.0 <= TOLERANCE_ARCSEC

    for k in set(ours_keys) ^ set(theirs_keys):
        side = "only ours" if k in ours_keys else "only astro-seek"
        if near_limit(k):
            orb, limit = exact_orbs[k]
            report(f"{what}: {' '.join(k)} {side}, exact orb {(orb - limit) * 3600:+.2f}″ from the limit")
        else:
            failures.append(f"{what}: {' '.join(k)} {side}")
    common = [k for k in ours_keys if k in theirs_keys]
    if common != [k for k in theirs_keys if k in ours_keys]:
        failures.append(f"{what}: order differs:\n  ours   {common}\n  theirs "
                        f"{[k for k in theirs_keys if k in ours_keys]}")
    ours_by = dict(zip(ours_keys, ours))
    theirs_by = dict(zip(theirs_keys, theirs))
    for k in common:
        mo, mt = ASPECT_LINE.match(ours_by[k]), ASPECT_LINE.match(theirs_by[k])
        if mo.group("motion") != mt.group("motion"):
            failures.append(f"{what}: {' '.join(k)}: ours {mo.group('motion')}, astro-seek {mt.group('motion')}")
        theirs_min = int(mt.group("deg")) * 60 + int(mt.group("min"))
        if k in exact_orbs:
            problem = check_minutes(exact_orbs[k][0], theirs_min, False, f"{what}: {' '.join(k)} orb")
        else:
            ours_min = int(mo.group("deg")) * 60 + int(mo.group("min"))
            problem = None if ours_min == theirs_min else f"{what}: {' '.join(k)} orb differs"
        if problem:
            failures.append(problem)
    return failures
