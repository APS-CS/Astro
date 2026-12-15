"""Chart, step 1: houses, Part of Fortune, polar circle and the reference
chart of section 15.1, also against the astro-seek reference file."""
import datetime as dt
import os
import re
import unittest

from astrocal.core import ephemeris as eph
from astrocal.core.angles import normalize, sign_and_degree
from astrocal.natal import chart, rules, selftest

from . import astroseek

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EPHE = os.path.join(ROOT, "data", "ephe")
FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures",
                       "astroseek_1970_natal.txt")
UTC = dt.timezone.utc
PACKAGE_DIR = os.path.dirname(os.path.abspath(eph.__file__))


def setUpModule():
    if not os.path.isfile(os.path.join(EPHE, "seas_18.se1")):
        raise unittest.SkipTest("data/ephe/seas_18.se1 not present")
    eph.set_ephemeris_dir(EPHE)


def tearDownModule():
    eph.set_ephemeris_dir(PACKAGE_DIR)


def reference():
    return chart.compute(selftest.REFERENCE_UTC, selftest.REFERENCE_LAT, selftest.REFERENCE_LON)


class HouseTest(unittest.TestCase):
    CUSPS = (350.0, 20.0, 50.0, 80.0, 110.0, 140.0, 170.0, 200.0, 230.0, 260.0, 290.0, 320.0)

    def test_across_zero(self):
        self.assertEqual(chart.house_of(355.0, self.CUSPS), 1)
        self.assertEqual(chart.house_of(0.0, self.CUSPS), 1)
        self.assertEqual(chart.house_of(19.999, self.CUSPS), 1)
        self.assertEqual(chart.house_of(349.999, self.CUSPS), 12)

    def test_exactly_on_a_cusp(self):
        self.assertEqual(chart.house_of(20.0, self.CUSPS), 2)
        self.assertEqual(chart.house_of(350.0, self.CUSPS), 1)
        self.assertEqual(chart.house_of(320.0, self.CUSPS), 12)


class FortuneTest(unittest.TestCase):
    def test_day_and_night_formulas(self):
        self.assertEqual(chart.fortune(100.0, 30.0, 50.0, day=True), 120.0)    # ASC + Moon - Sun
        self.assertEqual(chart.fortune(100.0, 30.0, 50.0, day=False), 80.0)    # ASC + Sun - Moon
        self.assertEqual(chart.fortune(350.0, 10.0, 40.0, day=True), 20.0)     # wraps

    def test_reference_birth_is_at_night(self):
        c = reference()
        self.assertFalse(c.day)
        self.assertEqual((c.row("Fortune").sign, c.row("Fortune").degree), ("Capricorn", "8°16′"))
        # The day formula would have given Cancer 8°24′ (section 9.5).
        sun, moon = c.row("Sun").lon, c.row("Moon").lon
        day = chart.fortune(c.angles["ASC"].lon, sun, moon, day=True)
        self.assertEqual(sign_and_degree(day), ("Cancer", "8°24′"))

    def test_day_birth(self):
        c = chart.compute(dt.datetime(1970, 1, 1, 11, 0, tzinfo=UTC), 59.33, 18.07)
        self.assertTrue(c.day)
        self.assertEqual(c.row("Fortune").lon,
                         chart.fortune(c.angles["ASC"].lon, c.row("Sun").lon, c.row("Moon").lon, True))


class PolarCircleTest(unittest.TestCase):
    def test_kiruna_uses_porphyry(self):
        c = chart.compute(dt.datetime(1980, 7, 1, 12, 0, tzinfo=UTC), 67.85, 20.22)
        self.assertEqual(c.house_system, chart.PORPHYRY)
        self.assertEqual(c.note, "Placidus is undefined at this latitude; Porphyry used.")
        # Porphyry divides each quadrant in three equal parts.
        quadrant = normalize(c.cusps[3] - c.cusps[0])
        self.assertAlmostEqual(normalize(c.cusps[1] - c.cusps[0]), quadrant / 3, places=9)

    def test_stockholm_uses_placidus(self):
        self.assertEqual(reference().house_system, chart.PLACIDUS)
        self.assertEqual(reference().note, "")


class ReferenceChartTest(unittest.TestCase):
    def test_section_15_1(self):
        self.assertEqual(selftest.check_reference_chart(), [])

    def test_moon_phase_name(self):
        c = reference()
        self.assertEqual(c.phase_name, "Last Quarter")  # 270°03′: the sector 270-315

    def test_points_that_follow_the_houses_move_about_once_a_day(self):
        c = reference()
        self.assertEqual(c.angles["DSC"].lon, normalize(c.angles["ASC"].lon + 180))
        self.assertEqual(c.angles["IC"].lon, normalize(c.angles["MC"].lon + 180))
        for name in ("ASC", "MC"):
            self.assertTrue(200 < c.angles[name].speed < 500, name)

    def test_order_of_calls_does_not_change_the_result(self):
        first = reference()
        chart.compute(dt.datetime(2050, 6, 1, 3, 0, tzinfo=UTC), -33.9, 151.2)
        self.assertEqual(reference(), first)

    def test_fixed_stars(self):
        # R23: every star of the rules, by name; Regulus 149.4171° = 29°25′ Leo.
        c = reference()
        self.assertEqual(list(c.fixed_stars), [name for name, _ in rules.FIXED_STARS])
        self.assertEqual(sign_and_degree(c.fixed_stars["Regulus"]), ("Leo", "29°25′"))
        self.assertAlmostEqual(c.fixed_stars["Regulus"], 149.4171, places=4)

    def test_fixed_stars_default_to_empty(self):
        c = reference()
        old = chart.Chart(c.jd, c.lat, c.lon, c.house_system, c.cusps, c.rows, c.angles, c.day,
                          c.moon_phase, c.stations)
        self.assertEqual(old.fixed_stars, {})

    def test_rows(self):
        names = [p.name for p in reference().rows]
        self.assertEqual(names, ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn",
                                 "Uranus", "Neptune", "Pluto", "Node (M)", "Node (T)",
                                 "Lilith (M)", "Lilith (T)", "Chiron", "Fortune", "Vertex"])


@unittest.skipUnless(os.path.isfile(FIXTURE), "astro-seek reference file not present")
class AstroSeekFileTest(unittest.TestCase):
    """Positions, houses and speeds against astro-seek's own export, by the
    comparison rule of steps 2-3, section 1.8 (tests/natal/astroseek.py)."""

    NAMES = {"North Node": "Node (M)", "Lilith": "Lilith (M)"}

    @classmethod
    def setUpClass(cls):
        with open(FIXTURE, encoding="utf-8") as fh:
            cls.sections = {}
            current = None
            for line in fh.read().replace("’", "′").splitlines():
                if line.endswith(":") and not line.startswith(" "):
                    current = cls.sections.setdefault(line[:-1], [])
                elif line.strip() and current is not None:
                    current.append(line)
        cls.chart = reference()

    def test_planet_positions(self):
        pattern = re.compile(r"(.+?) in (\w+) (\d+°\d\d′)(, Retrograde)?(?:, in (\d+)\w\w House)?$")
        checked = 0
        for line in self.sections["Planet positions"]:
            name, sign, degree, retro, house = pattern.match(line).groups()
            if name in ("ASC", "MC"):
                p = self.chart.angles[name]
            else:
                p = self.chart.row(self.NAMES.get(name, name))
                self.assertEqual(p.retrograde, bool(retro), line)
                self.assertEqual(p.house, int(house), line)
            self.assertIsNone(astroseek.check_minutes(
                p.lon, astroseek.position_minutes(sign, degree), True, line))
            checked += 1
        self.assertEqual(checked, 17)

    def test_house_positions(self):
        for line in self.sections["House positions"]:
            number, sign, degree = re.match(r"(\d+)\w\w House in (\w+) (\S+)$", line).groups()
            self.assertIsNone(astroseek.check_minutes(
                self.chart.cusps[int(number) - 1], astroseek.position_minutes(sign, degree), True, line))

    def test_speeds(self):
        for line in self.sections["Planet speed"]:
            name, sign, d, m, s = re.match(r"(.+?): (-?)(\d+)°(\d\d)′(\d\d)′′", line).groups()
            wanted = (-1 if sign else 1) * (int(d) * 3600 + int(m) * 60 + int(s))
            got = self.chart.row(self.NAMES.get(name, name)).speed * 3600
            self.assertLessEqual(abs(got - wanted), selftest.SPEED_TOLERANCE, line)


if __name__ == "__main__":
    unittest.main()
