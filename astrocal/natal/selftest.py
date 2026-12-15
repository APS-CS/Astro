"""Self-tests run at start (natal specification, section 15).

If any test fails, the app explains why in the console and does not start.

    python -I -m astrocal.natal.selftest --data DATA_FOLDER
"""
from __future__ import annotations

import argparse
import datetime as _dt
import importlib.util
import os
import sys
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from ..core import ephemeris as eph
from ..core import timezones
from ..core.angles import format_angle, sign_and_degree
from ..core.datafiles import DataFileError, files_under, parse_checksums, read_file, sha256_of
from ..core.text import console_safe
from . import aspects, asteroids, chart

CHECKSUM_LIST = "checksums.sha256"
EPHEMERIS_FOLDER = "ephe"
ZONEINFO_FOLDER = "zoneinfo"
GEONAMES_FOLDER = "geonames"
# Files Windows itself may create in a folder; ignored when looking for
# unknown files (decided in natal phase 0).
WINDOWS_FILES = frozenset({"desktop.ini", "thumbs.db"})

# Offsets at 12:00 local time. Stockholm from the specification; Oslo and
# Copenhagen chosen where the old history differs from Europe/Berlin, the
# zone they are aliases of in the PyPI package tzdata.
UTC_OFFSETS = (
    ("Europe/Stockholm", _dt.date(1916, 6, 1), 2),
    ("Europe/Stockholm", _dt.date(1945, 7, 1), 1),
    ("Europe/Stockholm", _dt.date(1980, 7, 1), 2),
    ("Europe/Oslo", _dt.date(1945, 7, 1), 2),        # Berlin: +3
    ("Europe/Oslo", _dt.date(1947, 7, 1), 1),        # Berlin: +2
    ("Europe/Oslo", _dt.date(1959, 7, 1), 2),        # Berlin: +1
    ("Europe/Copenhagen", _dt.date(1945, 7, 1), 2),  # Berlin: +3
    ("Europe/Copenhagen", _dt.date(1948, 9, 1), 1),  # Berlin: +2
)

# Reference chart, section 15.1: 1970-01-01 00:00 Europe/Stockholm.
REFERENCE_UTC = _dt.datetime(1969, 12, 31, 23, 0, tzinfo=_dt.timezone.utc)
REFERENCE_LAT = 59 + 20 / 60
REFERENCE_LON = 18 + 4 / 60
# name: (sign, degree, house or None, retrograde or None); None = not tested.
REFERENCE_ROWS = {
    "Sun": ("Capricorn", "10°06′", 3, False),
    "Moon": ("Libra", "10°10′", 1, False),
    "Mercury": ("Capricorn", "28°59′", 4, False),
    "Venus": ("Capricorn", "4°24′", 3, False),
    "Mars": ("Pisces", "12°12′", 5, False),
    "Jupiter": ("Scorpio", "2°19′", 2, False),
    "Saturn": ("Taurus", "2°03′", 8, True),
    "Uranus": ("Libra", "8°43′", 1, False),
    "Neptune": ("Scorpio", "29°53′", 2, False),
    "Pluto": ("Virgo", "27°23′", 12, True),
    "Node (M)": ("Pisces", "15°17′", 5, True),
    "Node (T)": ("Pisces", "14°03′", None, None),   # speed too close to zero
    "Lilith (M)": ("Leo", "2°45′", 10, False),
    "Lilith (T)": ("Leo", "12°06′", None, True),
    "Chiron": ("Aries", "2°31′", 6, False),
    "Fortune": ("Capricorn", "8°16′", 3, None),
    "Vertex": ("Aries", "19°14′", 7, None),
}
REFERENCE_ANGLES = {"ASC": ("Libra", "8°20′"), "MC": ("Cancer", "12°11′")}
REFERENCE_CUSPS = (
    ("Libra", "8°20′"), ("Scorpio", "1°26′"), ("Sagittarius", "2°13′"),
    ("Capricorn", "12°11′"), ("Aquarius", "19°43′"), ("Pisces", "17°44′"),
    ("Aries", "8°20′"), ("Taurus", "1°26′"), ("Gemini", "2°13′"),
    ("Cancer", "12°11′"), ("Leo", "19°43′"), ("Virgo", "17°44′"),
)
REFERENCE_MOON_PHASE = "270°03′"
# The fixed star catalogue (fact sheet R23): required, pinned to the file
# from github.com/aloistr/swisseph commit e28c2653, and Regulus in the
# reference chart (149.4171°, truncated).
FIXED_STAR_CATALOGUE = f"{EPHEMERIS_FOLDER}/{eph.FIXED_STAR_FILE}"
FIXED_STAR_SHA256 = "a9e3fbc1ac121f36458e2829848b41913d5d13b90c2b8c905bfb3811cea55599"
REFERENCE_FIXED_STAR = ("Regulus", "Leo", "29°25′")
# Speeds in arcseconds per day (truncated values), allowed to differ by 2″.
REFERENCE_SPEEDS = {"Sun": 3669, "Moon": 45117, "Mercury": 2045, "Chiron": 58, "Saturn": -19}
SPEED_TOLERANCE = 2.0
# Aspects of the reference chart in astro-seek's export (steps 2-3, section
# 1.9): a light's orb, an orb of 0°00′ that applies, and a point's aspect to
# an axis; and how many there are.
REFERENCE_ASPECTS = (
    "Sun Square Moon (Orb: 0°03’, Separating)",
    "MC Trine Mars (Orb: 0°00’, Applying)",
    "Chiron Square Sun (Orb: 7°35’, Separating)",
    "Fortune Square Ascendant (Orb: 0°03’, Separating)",
)
REFERENCE_ASPECT_COUNT = 64
# The asteroids in seas_18.se1, which every installation has (section 2.6).
REFERENCE_ASTEROIDS = {
    "Ceres": "Ceres,Aquarius,21°06’", "Pallas": "Pallas,Capricorn,28°03’",
    "Juno": "Juno,Aquarius,4°39’", "Vesta": "Vesta,Leo,26°07’,R",
    "Pholus": "Pholus,Aquarius,26°02’",
}


@dataclass
class Report:
    problems: List[str] = field(default_factory=list)
    missing_optional: List[str] = field(default_factory=list)  # asteroid files
    notes: List[str] = field(default_factory=list)             # shown at start, not fatal
    asteroid_list: Tuple[asteroids.Entry, ...] = ()
    checksums: Dict[str, str] = field(default_factory=dict)
    checksum_list_sha256: str = ""

    @property
    def ok(self) -> bool:
        return not self.problems


def check_tzdata_absent() -> List[str]:
    """The PyPI package tzdata must not be importable (it is never imported
    here, only looked up, so none of its code runs)."""
    if importlib.util.find_spec("tzdata") is not None:
        return ["the Python package 'tzdata' is installed; it has wrong time zone "
                "history for Sweden, Norway and Denmark and must be removed"]
    return []


def check_utc_offsets() -> List[str]:
    problems = []
    for zone, day, hours in UTC_OFFSETS:
        try:
            got = timezones.resolve(_dt.datetime.combine(day, _dt.time(12)), zone)[0].offset
        except timezones.TimeZoneError as exc:
            problems.append(f"time zone check: {exc}")
            continue
        if got != _dt.timedelta(hours=hours):
            problems.append(f"time zone check: {zone} on {day} at 12:00 is "
                            f"{timezones.format_offset(got)}, expected UTC+{hours}")
    return problems


def _is_optional(rel: str) -> bool:
    """Asteroid files (ephe/astN/...) may be missing without stopping start."""
    parts = rel.split("/")
    return len(parts) == 3 and parts[0] == EPHEMERIS_FOLDER and parts[1].startswith("ast")


def check_data_files(data: str, report: Report) -> None:
    """Every listed file must exist and match; no unknown file may sit in the
    ephemeris folder, since Swiss Ephemeris reads files from it by name."""
    try:
        info, raw = read_file(os.path.join(data, CHECKSUM_LIST))
        report.checksum_list_sha256 = info.sha256
        report.checksums = parse_checksums(raw.decode("utf-8"))
    except (DataFileError, UnicodeDecodeError) as exc:
        report.problems.append(f"checksum list: {exc}")
        return
    for rel, expected in sorted(report.checksums.items()):
        path = os.path.join(data, *rel.split("/"))
        if not os.path.isfile(path):
            (report.missing_optional if _is_optional(rel) else report.problems).append(
                rel if _is_optional(rel) else f"data file missing: {rel}")
            continue
        try:
            digest = sha256_of(path)
        except OSError as exc:  # locked or no permission: fail closed, with a clear reason
            report.problems.append(f"data file cannot be read: {rel} ({exc.strerror or exc})")
            continue
        if digest != expected:
            report.problems.append(f"data file changed (checksum differs): {rel}")
    try:
        present = files_under(data, EPHEMERIS_FOLDER)
    except DataFileError as exc:
        report.problems.append(f"ephemeris folder: {exc}")
        present = []
    for rel in present:
        if rel not in report.checksums and rel.rsplit("/", 1)[-1].lower() not in WINDOWS_FILES:
            report.problems.append(f"unknown file in the ephemeris folder: {rel}")
    for folder in (EPHEMERIS_FOLDER, ZONEINFO_FOLDER, GEONAMES_FOLDER):
        if not any(rel.startswith(folder + "/") for rel in report.checksums):
            report.problems.append(f"checksum list has no entries for {folder}/")
    report.problems += check_fixed_star_catalogue(report.checksums)


def check_fixed_star_catalogue(checksums: Dict[str, str]) -> List[str]:
    """sefstars.txt is required and must be the pinned file: listed with
    exactly its SHA-256 (the loop above has checked the file against the list)."""
    listed = checksums.get(FIXED_STAR_CATALOGUE)
    if listed is None:
        return [f"checksum list has no entry for {FIXED_STAR_CATALOGUE}"]
    if listed != FIXED_STAR_SHA256:
        return [f"{FIXED_STAR_CATALOGUE} is listed with SHA-256 {listed}, "
                f"expected {FIXED_STAR_SHA256}"]
    return []


def check_reference_chart() -> List[str]:
    c = chart.compute(REFERENCE_UTC, REFERENCE_LAT, REFERENCE_LON)
    problems = []

    def expect(what, got, wanted):
        if got != wanted:
            problems.append(f"reference chart: {what} is {got}, expected {wanted}")

    expect("house system", c.house_system, chart.PLACIDUS)
    for name, (sign, degree, house, retro) in REFERENCE_ROWS.items():
        p = c.row(name)
        expect(name, f"{p.sign} {p.degree}", f"{sign} {degree}")
        if house is not None:
            expect(f"{name} house", p.house, house)
        if retro is not None:
            expect(f"{name} retrograde", p.retrograde, retro)
    for name, (sign, degree) in REFERENCE_ANGLES.items():
        expect(name, " ".join(sign_and_degree(c.angles[name].lon)), f"{sign} {degree}")
    found = aspects.compute(c)
    lines = [r.line() for r in found.planet + found.other]
    expect("number of aspects", len(lines), REFERENCE_ASPECT_COUNT)
    for line in REFERENCE_ASPECTS:
        if line not in lines:
            problems.append(f"reference chart: aspect missing: {line}")
    for number, (cusp, wanted) in enumerate(zip(c.cusps, REFERENCE_CUSPS), 1):
        expect(f"house {number} cusp", " ".join(sign_and_degree(cusp)), " ".join(wanted))
    expect("moon phase", format_angle(c.moon_phase), REFERENCE_MOON_PHASE)
    star, sign, degree = REFERENCE_FIXED_STAR
    expect(star, " ".join(sign_and_degree(c.fixed_stars[star])), f"{sign} {degree}")
    for name, arcsec in REFERENCE_SPEEDS.items():
        got = c.row(name).speed * 3600.0
        if abs(got - arcsec) > SPEED_TOLERANCE:
            problems.append(f"reference chart: {name} speed is {got:.1f}″/day, "
                            f"expected {arcsec}″ ± {SPEED_TOLERANCE:g}″")
    return problems


def check_reference_asteroids(entries: Sequence[asteroids.Entry],
                              pinned) -> Tuple[List[str], List[str]]:
    """(problems, notes) for the asteroids of the reference chart. The seas_18
    asteroids must match; an asteroid file that is present but is not the
    file read, or does not cover 1900-2099, is a note: its rows say so too."""
    c = chart.compute(REFERENCE_UTC, REFERENCE_LAT, REFERENCE_LON)
    rows = asteroids.compute(entries, c.jd, c.cusps, pinned)
    problems, notes = [], []
    got = {r.entry.name: r.csv_line() for r in rows if r.entry.source == asteroids.SEAS_18}
    for name, wanted in REFERENCE_ASTEROIDS.items():
        if got.get(name) != wanted:
            problems.append(f"reference chart: asteroid {got.get(name, name)}, expected {wanted}")
    reported = set()
    for r in rows:
        if r.entry.source == asteroids.FILE and r.status not in (asteroids.OK, asteroids.MISSING) \
                and r.entry.path not in reported:
            reported.add(r.entry.path)
            notes.append(f"asteroid file {r.entry.path}: {r.text}")
    return problems, notes


def run(data: str) -> Report:
    """All self-tests. Configures the time zone catalogue and the ephemeris
    folder for the rest of the process, but only after their files passed."""
    report = Report()
    report.problems += check_tzdata_absent()
    check_data_files(data, report)
    if report.problems:  # nothing below may use unchecked files
        return report
    prefix = ZONEINFO_FOLDER + "/"
    timezones.use_catalogue(os.path.join(data, ZONEINFO_FOLDER),
                            {rel[len(prefix):]: digest for rel, digest in report.checksums.items()
                             if rel.startswith(prefix)})
    eph.set_ephemeris_dir(os.path.join(data, EPHEMERIS_FOLDER))
    try:
        report.asteroid_list = asteroids.load(data, report.checksums)
    except DataFileError as exc:
        report.problems.append(f"asteroid list: {exc}")
    report.problems += check_utc_offsets()
    try:
        report.problems += check_reference_chart()
        if report.asteroid_list:
            problems, notes = check_reference_asteroids(report.asteroid_list, report.checksums)
            report.problems += problems
            report.notes += notes
    except (eph.EphemerisError, eph.SwissEphError) as exc:
        report.problems.append(f"reference chart: {exc}")
    return report


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="astrocal.natal.selftest")
    p.add_argument("--data", required=True, help="the app's data folder")
    args = p.parse_args(argv)
    start = time.perf_counter()
    report = run(args.data)
    for rel in report.missing_optional:
        print(console_safe(f"note: asteroid file missing: {rel}"))
    for note in report.notes:
        print(console_safe(f"note: {note}"))
    if not report.ok:
        print("Self-test failed:")
        for problem in report.problems:
            print(console_safe(f"  {problem}"))
        return 1
    print(f"Self-test passed ({len(report.checksums)} data files, "
          f"{time.perf_counter() - start:.2f} s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
