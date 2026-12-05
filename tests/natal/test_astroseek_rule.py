"""The comparison rule with astro-seek (natal specification steps 2-3,
section 1.8), tested on its own so that no acceptance test can pass by a
rule that accepts too much."""
import io
import unittest
from contextlib import redirect_stderr

from . import astroseek

ARCSEC = 1 / 3600


def deg(d, m, s=0.0):
    return d + m / 60 + s / 3600


class MinuteRuleTest(unittest.TestCase):
    def check(self, value, theirs, circle=False):
        with redirect_stderr(io.StringIO()) as err:
            problem = astroseek.check_minutes(value, theirs, circle, "x")
        return problem, err.getvalue()

    def test_identical_text_passes_silently(self):
        self.assertEqual(self.check(deg(28, 54, 30), 28 * 60 + 54), (None, ""))

    def test_example_from_the_specification(self):
        # 28°54′00.1″ accepts 28°54′ and 28°53′, but not 28°55′.
        value = deg(28, 54, 0.1)
        self.assertEqual(self.check(value, 28 * 60 + 54)[0], None)
        problem, err = self.check(value, 28 * 60 + 53)
        self.assertIsNone(problem)
        self.assertIn("boundary case", err)
        self.assertIsNotNone(self.check(value, 28 * 60 + 55)[0])

    def test_just_below_a_boundary_accepts_only_the_next_minute(self):
        value = deg(28, 53, 59.5)
        self.assertIsNone(self.check(value, 28 * 60 + 54)[0])
        self.assertIsNotNone(self.check(value, 28 * 60 + 52)[0])

    def test_more_than_one_arcsecond_away_accepts_nothing_else(self):
        value = deg(28, 54, 1.01)
        self.assertIsNotNone(self.check(value, 28 * 60 + 53)[0])
        value = deg(28, 54, 58.99)
        self.assertIsNotNone(self.check(value, 28 * 60 + 55)[0])

    def test_exactly_one_arcsecond_is_accepted(self):
        self.assertIsNone(self.check(deg(10, 0, 1.0), 9 * 60 + 59)[0])

    def test_across_a_sign_boundary_and_zero(self):
        aries = 0.5 * ARCSEC                      # 0°00′00.5″ Aries
        pisces_29_59 = 11 * 1800 + 29 * 60 + 59
        self.assertIsNone(self.check(aries, pisces_29_59, circle=True)[0])
        taurus = 30 + 0.5 * ARCSEC                # 0°00′00.5″ Taurus
        self.assertIsNone(self.check(taurus, 29 * 60 + 59, circle=True)[0])

    def test_an_orb_cannot_go_below_zero(self):
        self.assertIsNotNone(self.check(0.2 * ARCSEC, -1)[0])


class AspectRuleTest(unittest.TestCase):
    LINE = "Sun Square Moon (Orb: {}, Separating)"

    def compare(self, ours, theirs, orbs):
        with redirect_stderr(io.StringIO()) as err:
            failures = astroseek.compare_aspects(ours, theirs, orbs, "x")
        return failures, err.getvalue()

    def test_aspect_near_the_limit_may_be_missing_on_either_side(self):
        key = ("Sun", "Square", "Moon")
        line = self.LINE.format("9°59’")
        for orbs in ({key: (10.0 - 0.5 * ARCSEC, 10.0)}, {key: (10.0 + 0.5 * ARCSEC, 10.0)}):
            self.assertEqual(self.compare([line], [], orbs)[0], [])
            self.assertEqual(self.compare([], [line], orbs)[0], [])
            self.assertIn("boundary case", self.compare([], [line], orbs)[1])

    def test_aspect_further_from_the_limit_must_be_on_both_sides(self):
        key = ("Sun", "Square", "Moon")
        orbs = {key: (10.0 - 1.5 * ARCSEC, 10.0)}
        self.assertEqual(len(self.compare([self.LINE.format("9°59’")], [], orbs)[0]), 1)

    def test_motion_and_order_must_be_identical(self):
        a = "Sun Square Moon (Orb: 1°00’, Separating)"
        b = "Sun Trine Mars (Orb: 2°00’, Applying)"
        orbs = {("Sun", "Square", "Moon"): (1 + 30 * ARCSEC, 10.0), ("Sun", "Trine", "Mars"): (2 + 30 * ARCSEC, 10.0)}
        self.assertEqual(self.compare([a, b], [a, b], orbs)[0], [])
        self.assertEqual(len(self.compare([b, a], [a, b], orbs)[0]), 1)
        self.assertEqual(len(self.compare([a.replace("Separating", "Applying")], [a], orbs)[0]), 1)


if __name__ == "__main__":
    unittest.main()
