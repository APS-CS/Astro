"""Self-checks of the computed events (section 14).

Structural checks find impossible results (a missed or doubled crossing, a
wrong direction) and stop the run with exit code 2 before any file is
written. Plausibility checks only warn: their limits are typical values,
not laws.
"""
from __future__ import annotations

import math
from typing import Dict, List, Sequence

from ..core import ephemeris as swe
from ..core.angles import SIGNS
from ..core.ephemeris import BODY_NAMES, PLANETS, body_position
from ..core.timeutil import format_utc, jd_to_minute
from .events import Event
from .grid import Grid
from .search import unwrap

ECLIPSE_LUNATION_HOURS = 6.0


class SelfCheckError(RuntimeError):
    """A structural self-check failed (exit code 2)."""

    def __init__(self, problems: Sequence[str]):
        super().__init__(f"{len(problems)} structural self-check(s) failed")
        self.problems = list(problems)


def _when(e: Event) -> str:
    return format_utc(jd_to_minute(e.jd))


def _by(events: Sequence[Event], kind: str, name: str = "") -> List[Event]:
    """Events of one kind (and body), in time order."""
    found = [e for e in events if e.kind == kind and (not name or e.bodies == (name,))]
    return sorted(found, key=lambda e: e.jd)


def _expected_balance(start: float, end: float) -> List[int]:
    """Net crossings per sign boundary (0..11) for an unwrapped longitude
    going from start to end: +1 per boundary passed forwards, -1 backwards."""
    counts = [0] * 12
    low, high = min(start, end), max(start, end)
    step = 1 if end >= start else -1
    for k in range(math.floor(low / 30.0) + 1, math.ceil(high / 30.0)):
        counts[k % 12] += step
    return counts


def structural(grid: Grid, events: Sequence[Event]) -> None:
    """Raise SelfCheckError listing every structural problem in the window."""
    problems: List[str] = []

    for body in (swe.SUN,) + PLANETS:
        name = BODY_NAMES[body]
        # Ingress direction and balance. The balance does not catch a missed
        # pair of stations; that is the tangent guard's job (section 7.7).
        balance = [0] * 12
        for e in _by(events, "Ingress", name):
            backward = e.text.endswith("(retrograde)")
            sign = SIGNS.index(e.detail)
            balance[(sign + 1) % 12 if backward else sign] += -1 if backward else 1
            speed = body_position(e.jd, body)[1]
            if (speed < 0) != backward:
                problems.append(f"{e.text} at {_when(e)}: speed {speed:+.6f}°/day "
                                f"contradicts its direction")
        lon = unwrap(grid.lon[body])
        expected = _expected_balance(lon[0], lon[-1])
        if balance != expected:
            problems.append(f"{name}: ingresses per sign boundary {balance}, "
                            f"expected {expected}")
        # Stations must alternate retrograde, direct.
        stations = _by(events, "Station", name)
        for a, b in zip(stations, stations[1:]):
            if a.detail == b.detail:
                problems.append(f"{name}: two stations {a.detail} in a row "
                                f"({_when(a)}, {_when(b)})")

    lunations = _by(events, "Lunation")
    for a, b in zip(lunations, lunations[1:]):
        if a.text == b.text:
            problems.append(f"two {a.text}s in a row ({_when(a)}, {_when(b)})")

    # Each eclipse near the matching lunation. Eclipses within a day of the
    # window edges are skipped: their lunation may lie just outside it.
    for e in _by(events, "Eclipse"):
        if not grid.start + 1.0 < e.jd < grid.end - 1.0:
            continue
        wanted = "New Moon" if e.eclipse.solar else "Full Moon"
        nearest = min((abs(x.jd - e.jd) for x in lunations if x.text == wanted), default=math.inf)
        if nearest * 24.0 >= ECLIPSE_LUNATION_HOURS:
            problems.append(f"{e.text} at {_when(e)}: no {wanted} within "
                            f"{ECLIPSE_LUNATION_HOURS:g} hours")

    if problems:
        raise SelfCheckError(problems)


def plausibility(year: int, events: Sequence[Event]) -> List[str]:
    """Warnings for counts outside their usual range in the calendar year."""
    in_year = [e for e in events if jd_to_minute(e.jd).year == year]
    counts: Dict[str, int] = {
        "new moons": len([e for e in in_year if e.text == "New Moon"]),
        "full moons": len([e for e in in_year if e.text == "Full Moon"]),
        "Sun ingresses": len(_by(in_year, "Ingress", "Sun")),
        "Mercury stations": len(_by(in_year, "Station", "Mercury")),
    }
    usual = {"new moons": (12, 13), "full moons": (12, 13),
             "Sun ingresses": (12, 12), "Mercury stations": (6, 8)}
    warnings = [f"{year}: {counts[k]} {k} (usually {lo}–{hi})"
                for k, (lo, hi) in usual.items() if not lo <= counts[k] <= hi]
    new_moons = [e for e in _by(events, "Lunation") if e.text == "New Moon"]
    for a, b in zip(new_moons, new_moons[1:]):
        if jd_to_minute(b.jd).year == year and not 29.1 <= b.jd - a.jd <= 30.0:
            warnings.append(f"{year}: {b.jd - a.jd:.2f} days between new moons "
                            f"{_when(a)} and {_when(b)} (usually 29.1–30.0)")
    return warnings
