"""Natal chart, step 1: positions, houses and points (natal specification, section 9).

Tropical, apparent geocentric positions. Planets, nodes and Lilith come from
the Moshier ephemeris, Chiron from seas_18.se1. Houses are Placidus, with
Porphyry inside the polar circles where Placidus is undefined.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from typing import Dict, Tuple

from ..core import ephemeris as eph
from ..core.angles import difference, format_angle, normalize, sign_and_degree
from ..core.timeutil import datetime_to_jd
from . import stations as _stations
from .rules import FIXED_STARS

PLACIDUS, PORPHYRY = "Placidus", "Porphyry"
POLAR_NOTE = "Placidus is undefined at this latitude; Porphyry used."

# Rows of the positions table in display order (section 9.2).
MOSHIER_BODIES = (
    (eph.SUN, "Sun"), (eph.MOON, "Moon"), (eph.MERCURY, "Mercury"), (eph.VENUS, "Venus"),
    (eph.MARS, "Mars"), (eph.JUPITER, "Jupiter"), (eph.SATURN, "Saturn"),
    (eph.URANUS, "Uranus"), (eph.NEPTUNE, "Neptune"), (eph.PLUTO, "Pluto"),
    (eph.MEAN_NODE, "Node (M)"), (eph.TRUE_NODE, "Node (T)"),
    (eph.MEAN_APOG, "Lilith (M)"), (eph.OSCU_APOG, "Lilith (T)"),
)
FILE_BODIES = ((eph.CHIRON, "Chiron"),)

# Moon phase: eight sectors of 45 degrees, the first starting at PHASE_START
# degrees of Moon - Sun. Change PHASE_START (to -22.5, say) to centre the
# sectors on the exact phases instead.
PHASE_NAMES = ("New", "Crescent", "First Quarter", "Gibbous", "Full",
               "Disseminating", "Last Quarter", "Balsamic")
PHASE_START = 0.0

MINUTE = 1.0 / 1440.0  # days


@dataclass(frozen=True)
class Point:
    """A body or point: longitude and speed in degrees and degrees per day."""
    name: str
    lon: float
    speed: float
    house: int

    @property
    def retrograde(self) -> bool:
        return self.speed < 0

    @property
    def sign(self) -> str:
        return sign_and_degree(self.lon)[0]

    @property
    def degree(self) -> str:
        """'10°06′', truncated."""
        return sign_and_degree(self.lon)[1]

    @property
    def speed_text(self) -> str:
        """'1°01′09″' per day, truncated to the arcsecond, '−' when negative."""
        return format_angle(self.speed, seconds=True)


@dataclass(frozen=True)
class Chart:
    jd: float                     # UT
    lat: float
    lon: float
    house_system: str             # PLACIDUS or PORPHYRY
    cusps: Tuple[float, ...]      # houses 1-12
    rows: Tuple[Point, ...]       # positions table, section 9.2
    angles: Dict[str, Point]      # ASC, MC, DSC, IC
    day: bool                     # Sun in houses 7-12
    moon_phase: float             # (Moon - Sun) mod 360
    # The nearest station of Mercury-Pluto and Chiron (fact sheet R5), by name.
    stations: Dict[str, _stations.Station] = field(default_factory=dict)
    # Longitudes of the fixed stars of fact sheet R23, by name (rules.FIXED_STARS).
    fixed_stars: Dict[str, float] = field(default_factory=dict)

    @property
    def note(self) -> str:
        return POLAR_NOTE if self.house_system == PORPHYRY else ""

    @property
    def phase_name(self) -> str:
        return PHASE_NAMES[phase_index(self.moon_phase)]

    def row(self, name: str) -> Point:
        for p in self.rows:
            if p.name == name:
                return p
        raise KeyError(name)


def phase_index(angle: float) -> int:
    """The sector 0-7 of PHASE_NAMES for an angle Moon - Sun."""
    return int(normalize(angle - PHASE_START) // 45.0)


def house_of(lon: float, cusps: Tuple[float, ...]) -> int:
    """House 1-12 of a longitude. A body exactly on a cusp belongs to the
    house that begins there; the step from 360 to 0 degrees is handled."""
    for i in range(12):
        start, end = cusps[i], cusps[(i + 1) % 12]
        if normalize(lon - start) < normalize(end - start):
            return i + 1
    raise ValueError("house cusps do not cover the circle")


def fortune(asc: float, sun: float, moon: float, day: bool) -> float:
    """Part of Fortune: ASC + Moon - Sun by day, ASC + Sun - Moon by night."""
    return normalize(asc + moon - sun if day else asc + sun - moon)


def _houses(jd: float, lat: float, lon: float):
    try:
        return (PLACIDUS,) + eph.houses(jd, lat, lon, b"P")
    except eph.PolarCircleError:
        return (PORPHYRY,) + eph.houses(jd, lat, lon, b"O")


def house_system(utc: _dt.datetime, lat: float, lon: float) -> str:
    """PLACIDUS, or PORPHYRY where Placidus is undefined (for the summary
    shown before the chart is computed)."""
    with eph.LOCK:
        return _houses(datetime_to_jd(utc), lat, lon)[0]


def _moving_points(jd: float, lat: float, lon: float, day: bool) -> Dict[str, float]:
    """Longitudes of the points that follow the houses, at jd.

    ASC, MC and Vertex do not depend on the house system, so Porphyry is used
    here: it is defined at every latitude, also where Placidus is not.
    """
    _, ascmc = eph.houses(jd, lat, lon, b"O")
    asc, mc, vertex = ascmc[0], ascmc[1], ascmc[3]
    sun, moon = eph.body_position(jd, eph.SUN)[0], eph.body_position(jd, eph.MOON)[0]
    return {"ASC": asc, "MC": mc, "DSC": normalize(asc + 180.0), "IC": normalize(mc + 180.0),
            "Vertex": vertex, "Fortune": fortune(asc, sun, moon, day)}


def compute(utc: _dt.datetime, lat: float, lon: float) -> Chart:
    """The chart for a moment (aware UTC) and a place (degrees, east and
    north positive). Raises eph.EphemerisFileMissing if seas_18.se1 or
    sefstars.txt is absent."""
    jd = datetime_to_jd(utc)
    with eph.LOCK:  # one consistent ephemeris state for the whole chart
        system, cusps, ascmc = _houses(jd, lat, lon)
        found = {name: eph.body_position(jd, body) for body, name in MOSHIER_BODIES}
        found.update((name, eph.file_body_position(jd, body)) for body, name in FILE_BODIES)
        sun, moon = found["Sun"][0], found["Moon"][0]
        day = house_of(sun, cusps) >= 7
        # Points that follow the houses turn about once a day; their speed is
        # taken numerically over two minutes (section 9.6).
        now = _moving_points(jd, lat, lon, day)
        before = _moving_points(jd - MINUTE, lat, lon, day)
        after = _moving_points(jd + MINUTE, lat, lon, day)
        stations = _stations.compute(jd)
        fixed_stars = {name: eph.fixed_star_position(jd, designation)
                       for name, designation in FIXED_STARS}
    speeds = {k: difference(after[k], before[k]) / (2 * MINUTE) for k in now}

    def point(name, lon_, speed):
        return Point(name, lon_, speed, house_of(lon_, cusps))

    rows = [point(name, *found[name]) for name in found]
    rows.append(point("Fortune", now["Fortune"], speeds["Fortune"]))
    rows.append(point("Vertex", now["Vertex"], speeds["Vertex"]))
    angles = {k: point(k, now[k], speeds[k]) for k in ("ASC", "MC", "DSC", "IC")}
    return Chart(jd, lat, lon, system, cusps, tuple(rows), angles, day,
                 normalize(moon - sun), stations, fixed_stars)
