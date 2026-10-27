"""pyswisseph wrapper: positions, time conversion, sampling grid and formatting.

All computations use the built-in Moshier ephemeris and apparent geocentric
tropical positions (no FLG_TRUEPOS, FLG_HELCTR or FLG_SIDEREAL).
"""
from __future__ import annotations

import datetime as _dt
import math
import os
from array import array
from importlib import metadata
from typing import Dict, Iterable, Tuple

import swisseph as swe

from .search import Series, unwrap

FLAGS = swe.FLG_MOSEPH | swe.FLG_SPEED  # without FLG_SPEED the speed is silently 0
GRID_STEP = 0.5        # days
WINDOW_MARGIN = 400.0  # days on each side of the calendar year

JD_UNIX_EPOCH = 2440587.5  # 1970-01-01T00:00:00Z
_UNIX_EPOCH = _dt.datetime(1970, 1, 1, tzinfo=_dt.timezone.utc)

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
         "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")

PLANETS = (swe.MERCURY, swe.VENUS, swe.MARS, swe.JUPITER, swe.SATURN,
           swe.URANUS, swe.NEPTUNE, swe.PLUTO)
ALL_BODIES = (swe.SUN, swe.MOON) + PLANETS

BODY_NAMES = {
    swe.SUN: "Sun", swe.MOON: "Moon", swe.MERCURY: "Mercury",
    swe.VENUS: "Venus", swe.MARS: "Mars", swe.JUPITER: "Jupiter",
    swe.SATURN: "Saturn", swe.URANUS: "Uranus", swe.NEPTUNE: "Neptune",
    swe.PLUTO: "Pluto",
}

# Swiss Ephemeris reads optional data files from its ephemeris path even with
# the Moshier ephemeris; swe_deltat.txt replaces the built-in Delta T and so
# shifts every UT-based result. The path defaults to a system-wide location
# (\sweph\ephe\ on the current drive on Windows), and the SE_EPHE_PATH
# environment variable overrides any path set from code. Pin the path to this
# package's own directory, which is trusted exactly as much as the code.
os.environ.pop("SE_EPHE_PATH", None)
swe.set_ephe_path(os.path.dirname(os.path.abspath(__file__)))


class EphemerisError(RuntimeError):
    """The ephemeris did not compute what was asked for."""


def pyswisseph_version() -> str:
    return metadata.version("pyswisseph")


def _calc(jd: float, body: int, flags: int) -> Tuple[float, ...]:
    """swe.calc_ut, refusing any result not computed with the Moshier ephemeris."""
    xx, retflags = swe.calc_ut(jd, body, flags)
    if not retflags & swe.FLG_MOSEPH:
        raise EphemerisError(
            f"Moshier ephemeris not used for body {body} at JD {jd} "
            f"(returned flags {retflags})")
    return xx


def body_position(jd: float, body: int) -> Tuple[float, float]:
    """Apparent geocentric ecliptic longitude and its speed (deg, deg/day)."""
    xx = _calc(jd, body, FLAGS)
    return xx[0], xx[3]


def moon_equatorial(jd: float) -> Tuple[float, float, float]:
    """The Moon's apparent right ascension and declination (degrees) and its
    distance (astronomical units)."""
    xx = _calc(jd, swe.MOON, swe.FLG_MOSEPH | swe.FLG_EQUATORIAL)
    return xx[0], xx[1], xx[2]


def eclipse_central_point(jd: float) -> Tuple[int, float, float]:
    """Flags and geographic longitude and latitude of a solar eclipse's central
    line (or point of maximum when non-central). Return order verified in phase 0."""
    flags, geopos, _ = swe.sol_eclipse_where(jd, swe.FLG_MOSEPH)
    return flags, geopos[0], geopos[1]


def sidereal_hours(jd: float) -> float:
    """Greenwich apparent sidereal time in hours (apparent: verified in phase 0)."""
    return swe.sidtime(jd)


# --- time -------------------------------------------------------------------

def datetime_to_jd(t: _dt.datetime) -> float:
    return JD_UNIX_EPOCH + (t - _UNIX_EPOCH).total_seconds() / 86400.0


def jd_to_minute(jd: float) -> _dt.datetime:
    """Round a UT Julian day to the nearest whole minute; half a minute rounds up.

    The value is first rounded to whole milliseconds, so float noise (about
    40 microseconds at current dates) cannot flip an exact :30 tie.
    """
    ms = round((jd - JD_UNIX_EPOCH) * 86_400_000)
    minutes = (ms + 30_000) // 60_000
    return _UNIX_EPOCH + _dt.timedelta(minutes=minutes)


def format_utc(t: _dt.datetime) -> str:
    return t.strftime("%Y-%m-%d %H:%M UTC")


def year_start_jd(year: int) -> float:
    return datetime_to_jd(_dt.datetime(year, 1, 1, tzinfo=_dt.timezone.utc))


def search_window(year: int) -> Tuple[float, float]:
    """[1 January - margin, 1 January next year + margin] as Julian days."""
    return (year_start_jd(year) - WINDOW_MARGIN,
            year_start_jd(year + 1) + WINDOW_MARGIN)


# --- positions --------------------------------------------------------------

def format_position(lon: float) -> str:
    """Format a longitude as '23°41′ Virgo', truncating (never rounding)."""
    lon = lon % 360.0
    if lon >= 360.0:  # -1e-17 % 360 == 360.0
        lon = 0.0
    sign, within = divmod(lon, 30.0)
    deg = int(within)
    # (within - deg) * 60 can round up to exactly 60.0 in floating point.
    minute = min(int((within - deg) * 60.0), 59)
    return f"{deg}°{minute:02d}′ {SIGNS[int(sign)]}"


# --- sampling grid ----------------------------------------------------------

class Grid:
    """Raw longitude and speed for every body on one uniform time grid.

    The ephemeris is sampled once per run and every search reuses the
    samples; only the final refinement of each event calls the ephemeris
    again. Sample i lies at start + i * step for all bodies.
    """

    def __init__(self, start: float, end: float,
                 bodies: Iterable[int] = ALL_BODIES, step: float = GRID_STEP):
        n = int(math.ceil((end - start) / step - 1e-9)) + 1
        self.start = start
        self.step = step
        self.n = n
        self.lon: Dict[int, array] = {}
        self.speed: Dict[int, array] = {}
        for body in bodies:
            self.lon[body], self.speed[body] = self._sample(body, start, n)

    def _sample(self, body: int, start: float, n: int) -> Tuple[array, array]:
        lons, speeds = array("d"), array("d")
        for i in range(n):
            lon, speed = body_position(start + i * self.step, body)
            lons.append(lon)
            speeds.append(speed)
        return lons, speeds

    @property
    def end(self) -> float:
        return self.start + (self.n - 1) * self.step

    # The aspect search grows its own copy of the grid in either direction.
    def subset(self, bodies: Iterable[int]) -> "Grid":
        """An independent copy holding only the given bodies."""
        g = Grid.__new__(Grid)
        g.start, g.step, g.n = self.start, self.step, self.n
        g.lon = {b: array("d", self.lon[b]) for b in bodies}
        g.speed = {b: array("d", self.speed[b]) for b in bodies}
        return g

    def extend_back(self, days: float) -> None:
        """Prepend samples so that the grid starts at least days earlier."""
        k = int(math.ceil(days / self.step))
        new_start = self.start - k * self.step
        for body in self.lon:
            lons, speeds = self._sample(body, new_start, k)
            self.lon[body] = lons + self.lon[body]
            self.speed[body] = speeds + self.speed[body]
        self.start = new_start
        self.n += k

    def extend_forward(self, days: float) -> None:
        """Append samples so that the grid ends at least days later."""
        k = int(math.ceil(days / self.step))
        first = self.end + self.step
        for body in self.lon:
            lons, speeds = self._sample(body, first, k)
            self.lon[body].extend(lons)
            self.speed[body].extend(speeds)
        self.n += k

    # Series for the search: grid samples plus exact evaluators for refinement.
    def longitude_series(self, body: int) -> Series:
        """Unwrapped longitude of one body; f' is its speed."""
        return Series(self.start, self.step, unwrap(self.lon[body]),
                      self.speed[body],
                      lambda t: body_position(t, body)[0],
                      lambda t: body_position(t, body)[1],
                      period=360.0)

    def difference_series(self, a: int, b: int) -> Series:
        """Unwrapped longitude of body a minus body b."""
        raw = [la - lb for la, lb in zip(self.lon[a], self.lon[b])]
        derivs = array("d", (va - vb for va, vb in zip(self.speed[a], self.speed[b])))

        def func(t: float) -> float:
            return body_position(t, a)[0] - body_position(t, b)[0]

        def deriv(t: float) -> float:
            return body_position(t, a)[1] - body_position(t, b)[1]

        return Series(self.start, self.step, unwrap(raw), derivs, func, deriv,
                      period=360.0)
