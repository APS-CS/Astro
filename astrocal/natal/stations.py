"""The nearest station of each planet and Chiron (fact sheet R5).

A station is where the speed in longitude changes sign (retrograde is a
negative speed). The search steps a day at a time outward from the birth, on
both sides, and refines the first change it meets by halving the interval
until it is at most STATION_PRECISION_HOURS wide; the station is the
interval's midpoint. All ephemeris access goes through core.ephemeris; the
caller holds eph.LOCK so that the whole chart sees one state.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Optional, Tuple

from ..core import ephemeris as eph
from .rules import STATION_PRECISION_HOURS, STATION_SEARCH_DAYS

# Chart names, in the order of rules.STATION_BODIES.
BODIES = ("Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "Chiron")
_MOSHIER = {"Mercury": eph.MERCURY, "Venus": eph.VENUS, "Mars": eph.MARS,
            "Jupiter": eph.JUPITER, "Saturn": eph.SATURN, "Uranus": eph.URANUS,
            "Neptune": eph.NEPTUNE, "Pluto": eph.PLUTO}
_FROM_FILE = {"Chiron": eph.CHIRON}


@dataclass(frozen=True)
class Station:
    jd: float               # UT, the refined station
    days: int               # whole days between birth and station (truncated)
    after: bool             # the station comes after the birth
    turns_retrograde: bool  # retrograde after the station, in the direction of time


def _retrograde(speed: float) -> bool:
    return speed < 0


def _refine(speed: Callable[[float], float], lo: float, hi: float) -> Tuple[float, bool]:
    """Halve [lo, hi] (lo < hi, a sign change inside) to at most the
    precision; the midpoint and whether the body is retrograde at hi."""
    retro_lo = _retrograde(speed(lo))
    retro_hi = not retro_lo
    precision = STATION_PRECISION_HOURS / 24
    while hi - lo > precision:
        mid = (lo + hi) / 2
        if _retrograde(speed(mid)) == retro_lo:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2, retro_hi


def find(speed: Callable[[float], float], jd: float) -> Optional[Station]:
    """The station nearest jd within STATION_SEARCH_DAYS, or None.

    The first day step (on either side) holding a sign change decides; when
    both sides change in the same step, the nearer refined station wins, and
    on equal distance the one before the birth."""
    cache: Dict[float, bool] = {}

    def retro(t: float) -> bool:
        if t not in cache:
            cache[t] = _retrograde(speed(t))
        return cache[t]

    for k in range(1, STATION_SEARCH_DAYS + 1):
        found = []
        for lo, hi in ((jd - k, jd - k + 1), (jd + k - 1, jd + k)):  # before first
            if retro(lo) != retro(hi):
                when, turns_retrograde = _refine(speed, lo, hi)
                found.append((abs(when - jd), when, turns_retrograde))
        if found:
            distance, when, turns_retrograde = min(found, key=lambda f: f[0])
            return Station(when, int(distance), when > jd, turns_retrograde)
    return None


def compute(jd: float) -> Dict[str, Station]:
    """The nearest station of each body in BODIES that has one in reach.
    Raises eph.EphemerisFileMissing if seas_18.se1 is absent."""
    result = {}
    with eph.LOCK:
        for name in BODIES:
            if name in _MOSHIER:
                body = _MOSHIER[name]
                station = find(lambda t: eph.body_position(t, body)[1], jd)
            else:
                body = _FROM_FILE[name]
                station = find(lambda t: eph.file_body_position(t, body)[1], jd)
            if station is not None:
                result[name] = station
    return result
