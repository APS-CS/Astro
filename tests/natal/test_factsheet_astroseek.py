"""The fact sheet's R16 and R17 against astro-seek (docs/natal-faktaark.md,
R16, R17 and the acceptance tests in section 5).

Two lists from astro-seek for the reference chart, default settings with
every minor aspect switched on:

- fixtures/astroseek_1970_minor.txt: the chart page ("Planet aspects" and
  "Other aspects"), its minor aspects;
- fixtures/astroseek_1970_asteroid_aspects.txt: the asteroid page, the
  aspects of Ceres, Pallas, Juno and Vesta. That page does not list DSC and
  IC, and its applying/separating is the reverse of the chart page's for the
  same pairs, so its directions are kept but are not a reference.

Values are compared by the one rule of tests/natal/astroseek.py (section
1.8). Every exact orb here is computed from the longitudes in this file,
never taken from the fact sheet. The direction of every R16 and R17 line is
checked on its own: the orb 10 minutes before and after the birth.
"""
import datetime as _dt
import os
import re
import unittest

from astrocal.core import ephemeris as eph
from astrocal.core.datafiles import parse_checksums, read_file
from astrocal.natal import asteroids, chart, rules, selftest

from . import astroseek
from .test_factsheet import DATA, EPHE, HAVE_EPHE, PACKAGE_DIR, reference_sheet

MINOR_FILE = "astroseek_1970_minor.txt"
ASTEROID_FILE = "astroseek_1970_asteroid_aspects.txt"

NAMES = {"Sun": "Solen", "Moon": "Månen", "Mercury": "Merkurius", "Venus": "Venus",
         "Mars": "Mars", "Jupiter": "Jupiter", "Saturn": "Saturnus", "Uranus": "Uranus",
         "Neptune": "Neptunus", "Pluto": "Pluto", "North Node": "Nordnoden", "Node": "Nordnoden",
         "S.Node": "Sydnoden", "Lilith": "Lilith", "Chiron": "Chiron", "Fortune": "Lyckopunkten",
         "Vertex": "Vertex", "Ascendant": "ASC", "MC": "MC", "IC": "IC", "Ceres": "Ceres",
         "Pallas": "Pallas", "Juno": "Juno", "Vesta": "Vesta"}
TYPES = {"Conjunction": 0, "Semi-Sextile": 30, "Octile": 45, "Sextile": 60, "Quintile": 72,
         "Square": 90, "Trine": 120, "Tri-Octile": 135, "Bi-Quintile": 144, "Quincunx": 150,
         "Opposition": 180}
OURS_TYPES = {"konjunktion": 0, "halvsextil": 30, "halvkvadrat": 45, "sextil": 60, "kvintil": 72,
              "kvadrat": 90, "trigon": 120, "sesquikvadrat": 135, "bikvintil": 144,
              "kvinkunx": 150, "opposition": 180}
BIG = ("Ceres", "Pallas", "Juno", "Vesta")
MINOR_LIMIT = 2.5          # 2°30′, written out by hand

THEIR_LINE = re.compile(
    r"(?P<a>.+?) (?P<type>" + "|".join(sorted(TYPES, key=len, reverse=True)) + r") (?P<b>.+?) "
    r"\(Orb: (?P<deg>\d+)°(?P<min>\d\d)’, (?P<motion>Applying|Separating)\)$")
OUR_LINE = re.compile(
    r"^  - (?P<a>\S+) (?P<type>\S+) (?P<b>\S+), orb (?P<deg>\d+)°(?P<min>\d\d)′, "
    r"(?P<motion>applicerande|separerande) \((?P<label>beräknat|R16|R17)\)(?P<rest>.*)$")
MIRROR = re.compile(r"; alltså (?P<a>\S+) (?P<type>\S+) (?P<b>\S+) \(R15\)")

# The one pair whose orb lies more than 1″ but about 2″ from a minute boundary
# (Vertex moves fast): ours 1°51′57,4″, astro-seek 1°52′. Both minutes are
# accepted, for this pair only, and the case is reported like a boundary case.
CERES_VERTEX = (frozenset(("Ceres", "Vertex")), 60)


def key(a, b, angle):
    return frozenset((a, b)), angle


def separation(x, y):
    d = abs(x - y) % 360.0
    return 360.0 - d if d > 180.0 else d


def exact_orb(lons, k):
    a, b = sorted(k[0])
    return abs(separation(lons[a], lons[b]) - k[1])


def big_entries():
    pinned = _pinned()
    _, raw = read_file(os.path.join(DATA, "asteroids.csv"), pinned["asteroids.csv"])
    return [e for e in asteroids.parse(raw) if e.number in (1, 2, 3, 4)], pinned


def _pinned():
    with open(os.path.join(DATA, "checksums.sha256"), encoding="utf-8") as fh:
        return parse_checksums(fh.read())


def longitudes(utc):
    """Every point of R16 and R17, and Sydnoden, at a moment, in the fact
    sheet's names: from the chart and the asteroid rows, nothing else."""
    entries, pinned = big_entries()
    eph.set_ephemeris_dir(EPHE)
    try:
        c = chart.compute(utc, selftest.REFERENCE_LAT, selftest.REFERENCE_LON)
        rows = asteroids.compute(entries, c.jd, c.cusps, pinned)
    finally:
        eph.set_ephemeris_dir(PACKAGE_DIR)
    lons = {}
    for p in list(c.rows) + list(c.angles.values()):
        if p.name in rules.CHART_NAMES:
            lons[rules.CHART_NAMES[p.name]] = p.lon
    for r in rows:
        lons[r.entry.name] = r.lon
    lons["Sydnoden"] = (lons["Nordnoden"] + 180.0) % 360.0
    return lons


def theirs(name):
    with open(astroseek.fixture(name), encoding="utf-8") as fh:
        lines = [l for l in fh.read().split("\n") if l]
    out = {}
    for line in lines:
        m = THEIR_LINE.match(line)
        assert m, line
        k = key(NAMES[m.group("a")], NAMES[m.group("b")], TYPES[m.group("type")])
        out[k] = (int(m.group("deg")) * 60 + int(m.group("min")), m.group("motion"), line)
    return out


def ours(text):
    """{key: (minutes, motion, label)} for every aspect line of the sheet,
    each R15 mirror as a line of its own (same orb and direction), its
    label followed by "/R15"."""
    out = {}
    for line in text.split("\n"):
        m = OUR_LINE.match(line)
        if not m:
            continue
        minutes = int(m.group("deg")) * 60 + int(m.group("min"))
        motion = "Applying" if m.group("motion") == "applicerande" else "Separating"
        value = (minutes, motion, m.group("label"))
        k = key(m.group("a"), m.group("b"), OURS_TYPES[m.group("type")])
        assert out.get(k, value) == value, line       # the same in both blocks
        out[k] = value
        mirror = MIRROR.search(m.group("rest"))
        if mirror:
            out[key(mirror.group("a"), mirror.group("b"), OURS_TYPES[mirror.group("type")])] = (
                minutes, motion, m.group("label") + "/R15")
    return out


@unittest.skipUnless(HAVE_EPHE, "data/ephe/seas_18.se1 not present")
class AstroSeekR16R17Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lons = longitudes(selftest.REFERENCE_UTC)
        cls.ours = ours(reference_sheet())
        cls.minor = theirs(MINOR_FILE)
        cls.asteroid = theirs(ASTEROID_FILE)

    def near_limit(self, k):
        """Rule 1.8: an aspect within 1″ of its orb limit may be missing on one side."""
        limit = MINOR_LIMIT if k[1] in rules.MINOR_ASPECTS else None
        if limit is None:
            luminary = bool(k[0] & {"Solen", "Månen"})
            limit = {60: 5.5 if luminary else 4.0}.get(k[1], 10.0 if luminary else 7.0)
        return abs(exact_orb(self.lons, k) - limit) * 3600.0 <= astroseek.TOLERANCE_ARCSEC

    def describe(self, k):
        a, b = sorted(k[0])
        return f"{a} {k[1]}° {b}"

    def test_minor_aspects_without_ceres_to_vesta_are_astroseeks(self):
        # The chart page lists no aspects with the south node: the R15 mirrors
        # are not compared here (the asteroid page lists one, below).
        mine = {k: v for k, v in self.ours.items() if v[2] == "R17" and not k[0] & set(BIG)}
        failures = []
        for k in set(mine) ^ set(self.minor):
            side = "only ours" if k in mine else "only astro-seek"
            if self.near_limit(k):
                astroseek.report(f"minor: {self.describe(k)} {side}, at the orb limit")
            else:
                failures.append(f"{self.describe(k)}: {side}")
        for k in set(mine) & set(self.minor):
            if mine[k][1] != self.minor[k][1]:
                failures.append(f"{self.describe(k)}: ours {mine[k][1]}, astro-seek {self.minor[k][1]}")
            problem = astroseek.check_minutes(exact_orb(self.lons, k), self.minor[k][0], False,
                                              f"minor: {self.describe(k)} orb")
            if problem:
                failures.append(problem)
        self.assertEqual(failures, [])
        self.assertEqual(len(self.minor), 15)

    def test_every_asteroid_line_is_in_the_sheet(self):
        failures = []
        for k, (minutes, _, line) in self.asteroid.items():
            if k not in self.ours:
                if not self.near_limit(k):
                    failures.append(f"missing: {line}")
                continue
            if self.ours[k][2] not in ("R16", "R17", "R16/R15", "R17/R15"):
                failures.append(f"not R16 or R17: {line}")
            what = f"asteroid page: {self.describe(k)} orb"
            orb = exact_orb(self.lons, k)
            if k == CERES_VERTEX:
                ours_min = int(orb * 60.0)
                if minutes in (ours_min, ours_min + 1) and self.ours[k][0] == ours_min:
                    if minutes != ours_min:
                        astroseek.report(f"{what}: ours {ours_min // 60}°{ours_min % 60:02d}′, "
                                         f"astro-seek {minutes // 60}°{minutes % 60:02d}′, "
                                         f"{(ours_min + 1 - orb * 60.0) * 60.0:.2f}″ from the "
                                         f"minute boundary (named exception)")
                    continue
                failures.append(f"{what}: astro-seek {minutes}′")
                continue
            problem = astroseek.check_minutes(orb, minutes, False, what)
            if problem:
                failures.append(problem)
        self.assertEqual(failures, [])
        # The south node line is an R15 mirror of Pallas halvkvadrat Nordnoden.
        self.assertEqual(self.ours[key("Pallas", "Sydnoden", 135)][2], "R17/R15")
        self.assertEqual(self.ours[key("Pallas", "Nordnoden", 45)][0],
                         self.ours[key("Pallas", "Sydnoden", 135)][0])

    def test_every_ceres_to_vesta_line_is_on_the_asteroid_page(self):
        failures = []
        for k, (_, _, label) in self.ours.items():
            if label not in ("R16", "R17", "R16/R15", "R17/R15") or not k[0] & set(BIG) \
                    or k[0] & {"DSC", "IC"}:
                continue
            if k not in self.asteroid and not self.near_limit(k):
                failures.append(f"only ours: {self.describe(k)}")
        self.assertEqual(failures, [])

    def test_the_direction_of_every_r16_and_r17_line(self):
        ten = _dt.timedelta(minutes=10)
        before = longitudes(selftest.REFERENCE_UTC - ten)
        after = longitudes(selftest.REFERENCE_UTC + ten)
        failures, checked = [], 0
        for k, (_, motion, label) in self.ours.items():
            if label not in ("R16", "R17", "R16/R15", "R17/R15"):
                continue
            checked += 1
            closing = exact_orb(after, k) < exact_orb(before, k)
            if ("Applying" if closing else "Separating") != motion:
                failures.append(f"{self.describe(k)}: sheet {motion}, orb "
                                f"{exact_orb(before, k):.4f}° → {exact_orb(after, k):.4f}°")
        self.assertEqual(failures, [])
        self.assertGreater(checked, 50)


if __name__ == "__main__":
    unittest.main()
