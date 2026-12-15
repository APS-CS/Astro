"""The only gateway to pyswisseph in the package.

Every call to the Swiss Ephemeris goes through this module, so the checks
live in one place: positions must come from the requested ephemeris, the
ephemeris path is pinned, every call is serialised by one lock, and the
constants the programs need are exported from here. Positions are apparent geocentric and tropical (no FLG_TRUEPOS,
FLG_HELCTR or FLG_SIDEREAL).
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from importlib import metadata
from typing import Tuple

import swisseph as swe

FLAGS = swe.FLG_MOSEPH | swe.FLG_SPEED  # without FLG_SPEED the speed is silently 0
# Bodies that need an ephemeris file (seas_18.se1 and the asteroid files).
FILE_FLAGS = swe.FLG_SWIEPH | swe.FLG_SPEED

# Bodies and eclipse flags, re-exported so that no other module needs swisseph.
SUN, MOON, MERCURY, VENUS, MARS = swe.SUN, swe.MOON, swe.MERCURY, swe.VENUS, swe.MARS
JUPITER, SATURN, URANUS, NEPTUNE, PLUTO = swe.JUPITER, swe.SATURN, swe.URANUS, swe.NEPTUNE, swe.PLUTO
ECL_TOTAL, ECL_ANNULAR, ECL_ANNULAR_TOTAL = swe.ECL_TOTAL, swe.ECL_ANNULAR, swe.ECL_ANNULAR_TOTAL
ECL_PARTIAL, ECL_PENUMBRAL, ECL_CENTRAL = swe.ECL_PARTIAL, swe.ECL_PENUMBRAL, swe.ECL_CENTRAL
MEAN_NODE, TRUE_NODE, MEAN_APOG, OSCU_APOG = swe.MEAN_NODE, swe.TRUE_NODE, swe.MEAN_APOG, swe.OSCU_APOG
CHIRON = swe.CHIRON
# Asteroids in seas_18.se1, and the offset for every other numbered asteroid
# (body = AST_OFFSET + its number), read from the files in ephe/astN/.
CERES, PALLAS, JUNO, VESTA, PHOLUS = swe.CERES, swe.PALLAS, swe.JUNO, swe.VESTA, swe.PHOLUS
AST_OFFSET = swe.AST_OFFSET
SwissEphError = swe.Error

# pyswisseph is not thread-safe, and the natal app's server handles requests
# in threads. Every call below holds this lock, and a caller that needs
# several calls to see the same state holds it around all of them (it is
# re-entrant).
LOCK = threading.RLock()

PLANETS = (MERCURY, VENUS, MARS, JUPITER, SATURN, URANUS, NEPTUNE, PLUTO)
ALL_BODIES = (SUN, MOON) + PLANETS

BODY_NAMES = {
    SUN: "Sun", MOON: "Moon", MERCURY: "Mercury", VENUS: "Venus", MARS: "Mars",
    JUPITER: "Jupiter", SATURN: "Saturn", URANUS: "Uranus", NEPTUNE: "Neptune",
    PLUTO: "Pluto",
}

# Swiss Ephemeris reads optional data files from its ephemeris path even with
# the Moshier ephemeris; swe_deltat.txt replaces the built-in Delta T and so
# shifts every UT-based result. pyswisseph sets the path
# /usr/share/swisseph:/usr/local/share/swisseph (C:\usr\share\swisseph on
# Windows) when it is imported, and the SE_EPHE_PATH environment variable
# overrides any path set from code. The path is also thread-local (found in
# natal phase 2): a new thread starts with the library default \sweph\ephe\,
# on Windows a folder on the current drive that any signed-in user can
# create. So the path is pinned to a trusted folder in every thread before
# its first call: this package's own directory, or the folder given to
# set_ephemeris_dir.
os.environ.pop("SE_EPHE_PATH", None)
_ephe_path = os.path.dirname(os.path.abspath(__file__))
_thread = threading.local()


def _pin_thread() -> None:
    """Set the trusted path in the calling thread unless it is already set.
    Called with LOCK held, before every call into swisseph."""
    if getattr(_thread, "path", None) != _ephe_path:
        swe.set_ephe_path(_ephe_path)
        _thread.path = _ephe_path


def set_ephemeris_dir(path: str) -> None:
    """Point the ephemeris at a data folder (the natal app's data/ephe), in
    every thread.

    The single place where the path changes. The caller must make sure the
    folder holds only checked files, since swe_deltat.txt and similar files
    there would be read too.
    """
    global _ephe_path
    os.environ.pop("SE_EPHE_PATH", None)
    with LOCK:
        _ephe_path = os.path.abspath(path)
        _pin_thread()


def ephemeris_dir() -> str:
    """The folder the ephemeris reads its files from (absolute)."""
    return _ephe_path


def release_thread() -> None:
    """Close the files Swiss Ephemeris holds open for the calling thread and
    free its memory. Call it before a thread that used the ephemeris ends.

    The library keeps this state per thread and never releases it by itself,
    so every finished thread kept a file handle open; the C runtime allows
    about 500, after which seas_18.se1 could no longer be opened (found in
    review). The next call in the same thread pins the path again.
    """
    with LOCK:
        if getattr(_thread, "path", None) is not None:
            swe.close()
            _thread.path = None


with LOCK:
    _pin_thread()


class EphemerisError(RuntimeError):
    """The ephemeris did not compute what was asked for."""


class EphemerisFileMissing(EphemerisError):
    """A body needs an ephemeris file that is not in the ephemeris folder."""


class EphemerisRangeError(EphemerisError):
    """The date lies outside the range of the body's ephemeris file."""


class PolarCircleError(EphemerisError):
    """The house system is undefined at this latitude."""


def pyswisseph_version() -> str:
    return metadata.version("pyswisseph")


def _calc(jd: float, body: int, flags: int) -> Tuple[float, ...]:
    """swe.calc_ut, refusing any result not computed with the Moshier ephemeris."""
    with LOCK:
        _pin_thread()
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


@dataclass(frozen=True)
class FilePosition:
    """A position read from an ephemeris file, with the file that was read."""
    lon: float      # apparent geocentric ecliptic longitude, degrees
    speed: float    # degrees per day
    path: str       # the file Swiss Ephemeris actually read, full path
    start: float    # first and last Julian day (TT) the file covers
    end: float


# Slots for swe.get_current_file_data: 2 is the main asteroid file
# (seas_18.se1), 3 the file of any other asteroid.
_MAIN_ASTEROID_SLOT, _OTHER_ASTEROID_SLOT = 2, 3


def _file_calc(jd: float, body: int):
    """swe.calc_ut for a body from a file; called with LOCK held. A missing
    file raises EphemerisFileMissing, a date outside the file's range
    EphemerisRangeError (the library's messages, verified with 2.10.03)."""
    _pin_thread()
    try:
        xx, _ = swe.calc_ut(jd, body, FILE_FLAGS)
    except swe.Error as exc:
        text = str(exc)
        if "not found" in text:
            raise EphemerisFileMissing(text) from None
        if "lower limit" in text or "upper limit" in text:
            raise EphemerisRangeError(text) from None
        raise
    return xx


def file_body_position(jd: float, body: int) -> Tuple[float, float]:
    """Longitude and speed of a body read from an ephemeris file (Chiron,
    asteroids).

    The returned flags show Moshier even when the file is read, because the
    Earth's position comes from Moshier (verified in natal phase 0), so they
    cannot tell whether the file exists. A missing file raises swe.Error
    naming the file; that becomes EphemerisFileMissing. Use
    file_body_source to learn which file was read.
    """
    with LOCK:
        xx = _file_calc(jd, body)
    return xx[0], xx[3]


def file_body_source(jd: float, body: int) -> FilePosition:
    """As file_body_position, together with the file the library actually
    read and the dates it covers.

    Swiss Ephemeris tries several file names for an asteroid (long file,
    short file, then the ephemeris folder itself; see core.asteroid_files),
    so the caller compares the returned path with the file it expects.
    swe.get_current_file_data reports the file used by the last calculation;
    it is read under the same lock, so no other call can come between.
    """
    slot = _OTHER_ASTEROID_SLOT if body > swe.AST_OFFSET else _MAIN_ASTEROID_SLOT
    with LOCK:
        xx = _file_calc(jd, body)
        path, start, end, _ = swe.get_current_file_data(slot)
    return FilePosition(xx[0], xx[3], path, start, end)


# The fixed star catalogue Swiss Ephemeris reads from the ephemeris folder.
FIXED_STAR_FILE = "sefstars.txt"


def fixed_star_position(jd: float, designation: str) -> float:
    """Apparent geocentric ecliptic longitude (degrees) of a fixed star from
    sefstars.txt, looked up by its designation (",alLeo"), not by its name:
    the catalogue lists several names for some stars.

    With pyswisseph 2.10.3.2 a missing catalogue and an unknown star give the
    same text ("could not find star name"), so whether the file is in the
    ephemeris folder decides between EphemerisFileMissing and EphemerisError;
    both carry the library's text. The star the library found must be the one
    asked for: its returned name ends with the designation. Once read, the
    catalogue stays in the library's memory for the thread until
    release_thread, also if the ephemeris folder changes.
    """
    with LOCK:
        _pin_thread()
        try:
            xx, name, retflags = swe.fixstar2_ut(designation, jd, swe.FLG_MOSEPH)
        except swe.Error as exc:
            text = str(exc)
            if not os.path.isfile(os.path.join(_ephe_path, FIXED_STAR_FILE)):
                raise EphemerisFileMissing(text) from None
            raise EphemerisError(text) from None
    if not name.endswith(designation):
        raise EphemerisError(f"fixed star {designation!r}: the ephemeris returned {name!r}")
    if not retflags & swe.FLG_MOSEPH:
        raise EphemerisError(
            f"Moshier ephemeris not used for fixed star {designation!r} at JD {jd} "
            f"(returned flags {retflags})")
    return xx[0]


def houses(jd: float, lat: float, lon: float, system: bytes) -> Tuple[Tuple[float, ...], Tuple[float, ...]]:
    """House cusps 1-12 and ascmc (0 ASC, 1 MC, 2 ARMC, 3 Vertex; verified in
    natal phase 0) for a house system such as b"P" (Placidus) or b"O" (Porphyry)."""
    with LOCK:
        _pin_thread()
        try:
            cusps, ascmc, _, _ = swe.houses_ex2(jd, lat, lon, system)
        except swe.Error as exc:
            if "within polar circle" in str(exc):
                raise PolarCircleError(str(exc)) from None
            raise
    return tuple(cusps), tuple(ascmc)


def moon_equatorial(jd: float) -> Tuple[float, float, float]:
    """The Moon's apparent right ascension and declination (degrees) and its
    distance (astronomical units)."""
    xx = _calc(jd, swe.MOON, swe.FLG_MOSEPH | swe.FLG_EQUATORIAL)
    return xx[0], xx[1], xx[2]


def sidereal_hours(jd: float) -> float:
    """Greenwich apparent sidereal time in hours (apparent: verified in phase 0)."""
    with LOCK:
        _pin_thread()
        return swe.sidtime(jd)


# --- eclipses ---------------------------------------------------------------

def next_solar_eclipse(jd: float) -> Tuple[int, Tuple[float, ...]]:
    """Type flags and contact times of the next solar eclipse after jd."""
    with LOCK:
        _pin_thread()
        return swe.sol_eclipse_when_glob(jd, swe.FLG_MOSEPH, 0, False)


def next_lunar_eclipse(jd: float) -> Tuple[int, Tuple[float, ...]]:
    """Type flags and contact times of the next lunar eclipse after jd."""
    with LOCK:
        _pin_thread()
        return swe.lun_eclipse_when(jd, swe.FLG_MOSEPH, 0, False)


def eclipse_central_point(jd: float) -> Tuple[int, float, float]:
    """Flags and geographic longitude and latitude of a solar eclipse's central
    line (or point of maximum when non-central). Return order verified in phase 0."""
    with LOCK:
        _pin_thread()
        flags, geopos, _ = swe.sol_eclipse_where(jd, swe.FLG_MOSEPH)
    return flags, geopos[0], geopos[1]
