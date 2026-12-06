"""Step 2, aspects (natal specification steps 2-3, section 1): orbs, applying
or separating, order and names, and the astro-seek reference files."""
import itertools
import os
import unittest

from astrocal.core import aspects as core_aspects
from astrocal.core import ephemeris as eph
from astrocal.core.angles import difference
from astrocal.natal import aspects, chart, export, selftest

from . import astroseek

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EPHE = os.path.join(ROOT, "data", "ephe")
PACKAGE_DIR = os.path.dirname(os.path.abspath(eph.__file__))
HAVE_EPHE = os.path.isfile(os.path.join(EPHE, "seas_18.se1"))
SQUARE = core_aspects.ASPECTS[2]
SEXTILE = core_aspects.ASPECTS[1]
OPPOSITION = core_aspects.ASPECTS[4]


def point(name, lon, speed=0.0):
    return chart.Point(name, lon, speed, 1)


def make_chart(positions):
    """A chart with only the given points, {name: (lon, speed)}."""
    rows, angles = [], {}
    for name in aspects.POINTS:
        lon, speed = positions.get(name, (None, 0.0))
        if lon is None:
            continue
        p = point(name, lon, speed)
        (angles.__setitem__(name, p) if name in aspects.AXES else rows.append(p))
    return chart.Chart(0.0, 0.0, 0.0, chart.PLACIDUS, tuple(range(0, 360, 30)), tuple(rows),
                       angles, False, 0.0)


class OrbLimitTest(unittest.TestCase):
    def test_constants(self):
        self.assertEqual((core_aspects.ORB_MAJOR, core_aspects.ORB_MAJOR_LUMINARY,
                          core_aspects.ORB_SEXTILE, core_aspects.ORB_SEXTILE_LUMINARY),
                         (7.0, 10.0, 4.0, 5.5))

    def test_limit_is_inclusive(self):
        for angle, limit, luminary in ((90, 7.0, False), (90, 10.0, True), (60, 4.0, False), (60, 5.5, True),
                                       (0, 7.0, False), (180, 10.0, True), (120, 7.0, False)):
            with self.subTest(angle=angle, luminary=luminary):
                found = aspects.match(0.0, angle + limit, luminary)
                self.assertIsNotNone(found)
                self.assertEqual((found[0].angle, found[1]), (angle, limit))
                over = limit + 1e-9 if angle < 180 else -(limit + 1e-9)
                self.assertIsNone(aspects.match(0.0, angle + over, luminary))

    def test_across_zero(self):
        self.assertEqual(aspects.match(359.0, 1.0, False)[0].angle, 0)
        self.assertAlmostEqual(aspects.match(359.0, 1.0, False)[1], 2.0)
        self.assertIsNone(aspects.match(355.0, 65.0, False))                   # 70° apart: no aspect
        self.assertEqual(aspects.match(355.0, 52.0, False)[0].angle, 60)       # 57° apart
        self.assertAlmostEqual(aspects.match(355.0, 52.0, False)[1], 3.0)
        self.assertEqual(aspects.match(1.0, 181.5, False)[0].angle, 180)
        self.assertEqual(aspects.match(359.5, 180.0, False)[0].angle, 180)

    def test_luminary_against_point(self):
        # Square with orb 9°50′30″: within the light's 10°, not within 7°.
        sun_chiron = make_chart({"Sun": (0.0, 1.0), "Chiron": (99.0 + 50.5 / 60, 0.0)})
        mercury_chiron = make_chart({"Mercury": (0.0, 1.0), "Chiron": (99.0 + 50.5 / 60, 0.0)})
        self.assertEqual([r.line() for r in aspects.compute(sun_chiron).other],
                         ["Chiron Square Sun (Orb: 9°50’, Applying)"])
        self.assertEqual(aspects.compute(mercury_chiron).other, ())

    def test_axes_never_aspect_each_other(self):
        c = make_chart({"ASC": (0.0, 360.0), "DSC": (180.0, 360.0), "MC": (91.0, 360.0), "IC": (271.0, 360.0)})
        result = aspects.compute(c)
        self.assertEqual((result.planet, result.other), ((), ()))

    def test_one_aspect_per_pair(self):
        # Two limits add to at most 20°, the nearest aspects are 30° apart.
        for lon in [x / 4 for x in range(0, 720)]:
            hits = [a for a in core_aspects.ASPECTS
                    if abs(abs(difference(lon, 0.0)) - a.angle) <= core_aspects.ORB_MAJOR_LUMINARY]
            self.assertLessEqual(len(hits), 1, lon)


class ApplyingTest(unittest.TestCase):
    def state(self, lon_a, speed_a, lon_b, speed_b, aspect):
        return aspects.applying(point("A", lon_a, speed_a), point("B", lon_b, speed_b), aspect)

    def test_four_sign_combinations(self):
        # B ahead of A by 88° (square, orb 2°, separation below 90°).
        self.assertTrue(self.state(0.0, 1.0, 88.0, 2.0, SQUARE))     # separation grows towards 90
        self.assertFalse(self.state(0.0, 2.0, 88.0, 1.0, SQUARE))    # shrinks away from 90
        # B ahead by 92° (beyond the square).
        self.assertFalse(self.state(0.0, 1.0, 92.0, 2.0, SQUARE))
        self.assertTrue(self.state(0.0, 2.0, 92.0, 1.0, SQUARE))
        # B behind A: the same, mirrored.
        self.assertTrue(self.state(88.0, 2.0, 0.0, 1.0, SQUARE))
        self.assertFalse(self.state(92.0, 2.0, 0.0, 1.0, SQUARE))

    def test_across_zero_and_near_opposition(self):
        self.assertTrue(self.state(358.0, 0.0, 56.0, 1.0, SEXTILE))     # 58° apart across 0°, growing to 60
        self.assertTrue(self.state(0.0, 0.0, 178.0, 1.0, OPPOSITION))    # 178 -> 180
        self.assertTrue(self.state(0.0, 0.0, 182.0, -1.0, OPPOSITION))   # separation 178, B moves back to 180
        self.assertFalse(self.state(0.0, 0.0, 182.0, 1.0, OPPOSITION))   # separation 178 shrinking

    def test_no_change_is_separating(self):
        # Not attested at astro-seek (decision F5).
        self.assertFalse(self.state(0.0, 1.0, 88.0, 1.0, SQUARE))
        self.assertFalse(self.state(0.0, 0.0, 90.0, 0.0, SQUARE))


class OrderAndNamesTest(unittest.TestCase):
    def test_head_of_each_kind_of_pair(self):
        cases = {
            ("ASC", "Chiron"): "ASC", ("DSC", "Lilith (M)"): "DSC", ("MC", "Node (M)"): "MC",
            ("Lilith (M)", "Chiron"): "Lilith (M)", ("Node (M)", "Chiron"): "Node (M)",
            ("Fortune", "ASC"): "Fortune", ("Fortune", "Chiron"): "Fortune", ("Sun", "Node (M)"): "Node (M)",
            ("Vertex", "Sun"): "Vertex",
        }
        for (x, y), head in cases.items():
            with self.subTest(pair=(x, y)):
                self.assertEqual(aspects.head_and_partner(x, y)[0], head)
                self.assertEqual(aspects.head_and_partner(y, x)[0], head)

    def test_names_depend_on_the_place_in_the_line(self):
        c = make_chart({"Sun": (0.0, 1.0), "Node (M)": (61.0, -0.05), "MC": (180.0, 300.0)})
        lines = [r.line() for r in aspects.compute(c).other]
        self.assertIn("North Node Sextile Sun (Orb: 1°00’, Applying)", lines)
        self.assertIn("MC Trine Node (Orb: 1°00’, Applying)", lines)
        c = make_chart({"Fortune": (0.0, 200.0), "ASC": (90.0, 300.0), "DSC": (270.0, 300.0)})
        self.assertEqual([r.line() for r in aspects.compute(c).other],
                         ["Fortune Square Ascendant (Orb: 0°00’, Separating)",
                          "Fortune Square DSC (Orb: 0°00’, Separating)"])

    def test_axes_order_differs_as_head_and_as_partner(self):
        self.assertEqual(aspects.HEAD_ORDER[:4], ("ASC", "DSC", "MC", "IC"))
        self.assertEqual([p for p in aspects.PARTNER_ORDER if p in aspects.AXES], ["ASC", "MC", "IC", "DSC"])

    def test_planet_aspects_in_planet_order(self):
        c = make_chart({"Sun": (0.0, 1.0), "Moon": (90.0, 13.0), "Mars": (120.0, 0.5), "Venus": (2.0, 1.2)})
        self.assertEqual([(r.a, r.b) for r in aspects.compute(c).planet],
                         [("Sun", "Moon"), ("Sun", "Venus"), ("Sun", "Mars"), ("Moon", "Venus"),
                          ("Venus", "Mars")])

    def test_empty_sections_keep_their_headings(self):
        # Not attested at astro-seek (decision F4).
        text = export.render_aspects(aspects.compute(make_chart({"Sun": (0.0, 1.0)})))
        self.assertEqual(text, ["", "Planet aspects:", "", "Other aspects:"])

    def test_fortune_and_vertex_by_our_own_convention(self):
        # Not attested at astro-seek (specification 1.5): Vertex follows
        # Fortune's rules, after it; Fortune-Vertex stands in the Fortune
        # block between Chiron and Ascendant.
        c = make_chart({"Chiron": (0.0, 0.0), "Fortune": (90.0, 200.0), "Vertex": (210.0, 500.0),
                        "ASC": (180.0, 300.0), "DSC": (0.5, 300.0), "MC": (211.0, 300.0),
                        "Node (M)": (330.0, -0.05)})
        self.assertEqual([r.line() for r in aspects.compute(c).other], [
            "Ascendant Opposition Chiron (Orb: 0°00’, Separating)",
            "DSC Conjunction Chiron (Orb: 0°30’, Separating)",
            "MC Trine Node (Orb: 1°00’, Separating)",
            "Fortune Trine Node (Orb: 0°00’, Separating)",
            "Fortune Square Chiron (Orb: 0°00’, Separating)",
            "Fortune Trine Vertex (Orb: 0°00’, Separating)",
            "Fortune Square Ascendant (Orb: 0°00’, Separating)",
            "Fortune Trine MC (Orb: 1°00’, Separating)",
            "Fortune Square DSC (Orb: 0°30’, Separating)",
            "Vertex Trine Node (Orb: 0°00’, Separating)",
            "Vertex Conjunction MC (Orb: 1°00’, Applying)",
        ])
        self.assertEqual(aspects.head_and_partner("Vertex", "Fortune"), ("Fortune", "Vertex"))

    def test_true_node_and_lilith_are_not_used(self):
        self.assertNotIn("Node (T)", aspects.POINTS)
        self.assertNotIn("Lilith (T)", aspects.POINTS)


def exact_orbs(c):
    """{(a name, type, b name): (exact orb, limit)} for every pair, both ways."""
    points = {p.name: p for p in c.rows}
    points.update(c.angles)
    found = {}
    for x, y in itertools.permutations([n for n in aspects.POINTS if n in points], 2):
        if x in aspects.AXES and y in aspects.AXES:
            continue
        sep = abs(difference(points[x].lon, points[y].lon))
        luminary = bool({x, y} & aspects.LUMINARIES)
        both_planets = x in aspects.PLANETS and y in aspects.PLANETS
        a = x if both_planets else aspects.HEAD_NAMES.get(x, x)
        b = y if both_planets else aspects.PARTNER_NAMES.get(y, y)
        for asp in core_aspects.ASPECTS:
            found[(a, asp.noun, b)] = (abs(sep - asp.angle), core_aspects.orb_limit(asp, luminary))
    return found


class AstroSeekCase:
    """The aspect sections of one astro-seek export against our chart."""
    FIXTURE = None
    UTC = None

    @classmethod
    def setUpClass(cls):
        path = astroseek.fixture(cls.FIXTURE)
        if path is None:
            raise unittest.SkipTest(f"tests/natal/fixtures/{cls.FIXTURE} not delivered yet")
        if not HAVE_EPHE:
            raise unittest.SkipTest("data/ephe/seas_18.se1 not present")
        eph.set_ephemeris_dir(EPHE)
        with open(path, encoding="utf-8") as fh:
            cls.theirs = astroseek.sections(fh.read())
        cls.chart = chart.compute(cls.UTC, selftest.REFERENCE_LAT, selftest.REFERENCE_LON)
        cls.ours = astroseek.sections(export.render_text(cls.chart, ""))

    @classmethod
    def tearDownClass(cls):
        eph.set_ephemeris_dir(PACKAGE_DIR)

    def compare(self, section):
        failures = astroseek.compare_aspects(self.ours[section], self.theirs[section],
                                             exact_orbs(self.chart), f"{self.FIXTURE} {section}")
        self.assertEqual(failures, [])

    def test_planet_aspects(self):
        self.compare("Planet aspects")

    def test_other_aspects(self):
        self.compare("Other aspects")


class AstroSeek1970Test(AstroSeekCase, unittest.TestCase):
    FIXTURE = "astroseek_1970_natal.txt"
    UTC = selftest.REFERENCE_UTC

    def test_count_and_the_cases_named_in_the_specification(self):
        self.assertEqual(len(self.theirs["Planet aspects"]) + len(self.theirs["Other aspects"]), 64)
        result = aspects.compute(self.chart)
        lines = [r.line() for r in result.planet + result.other]
        self.assertEqual(len(lines), 64)
        for line in ("MC Trine Mars (Orb: 0°00’, Applying)", "IC Sextile Mars (Orb: 0°00’, Applying)",
                     "Ascendant Square Sun (Orb: 1°46’, Applying)",
                     "North Node Sextile Sun (Orb: 5°10’, Applying)"):
            self.assertIn(line, lines)

    def test_the_only_missing_pairs_in_orb_are_axis_against_axis(self):
        points = {p.name: p for p in self.chart.rows}
        points.update(self.chart.angles)
        listed = {frozenset((r.a, r.b)) for r in aspects.compute(self.chart).other + aspects.compute(self.chart).planet}
        for x, y in itertools.combinations(aspects.POINTS, 2):
            hit = aspects.match(points[x].lon, points[y].lon, bool({x, y} & aspects.LUMINARIES))
            if hit and frozenset((x, y)) not in listed:
                self.assertTrue(x in aspects.AXES and y in aspects.AXES, (x, y))


if __name__ == "__main__":
    unittest.main()
