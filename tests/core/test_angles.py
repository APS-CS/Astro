"""Position format."""
import unittest

from astrocal.core.angles import (difference, format_angle, format_position,
                                  sign_and_degree, truncate_dms)


class PositionFormatTest(unittest.TestCase):
    def test_truncates_instead_of_rounding(self):
        self.assertEqual(format_position(29.9999), "29°59′ Aries")
        self.assertEqual(format_position(359.99999), "29°59′ Pisces")

    def test_examples(self):
        self.assertEqual(format_position(0.0), "0°00′ Aries")
        self.assertEqual(format_position(360.0), "0°00′ Aries")
        self.assertEqual(format_position(173.69), "23°41′ Virgo")
        self.assertEqual(format_position(64.14), "4°08′ Gemini")

    def test_never_sixty_minutes(self):
        x = 30.0 - 1e-14
        self.assertEqual(format_position(x), "29°59′ Aries")


class TruncatedFormatTest(unittest.TestCase):
    def test_never_rounds_up(self):
        self.assertEqual(sign_and_degree(29.9999), ("Aries", "29°59′"))
        self.assertEqual(sign_and_degree(359.99999), ("Pisces", "29°59′"))
        self.assertEqual(truncate_dms(30.0 - 1e-14), (29, 59, 59))

    def test_sign_and_degree(self):
        self.assertEqual(sign_and_degree(280.1), ("Capricorn", "10°06′"))
        self.assertEqual(sign_and_degree(360.0), ("Aries", "0°00′"))
        self.assertEqual(sign_and_degree(-0.5), ("Pisces", "29°30′"))
        self.assertEqual(sign_and_degree(280.1, minute_mark="’"), ("Capricorn", "10°06’"))

    def test_speeds(self):
        self.assertEqual(format_angle(1 + 1 / 60 + 9.9 / 3600, seconds=True), "1°01′09″")
        self.assertEqual(format_angle(-19.5 / 3600, seconds=True), "−0°00′19″")
        # A negative value keeps its sign even when it truncates to zero.
        self.assertEqual(format_angle(-0.3 / 3600, seconds=True), "−0°00′00″")
        self.assertEqual(format_angle(0.0, seconds=True), "0°00′00″")

    def test_moon_phase_format(self):
        self.assertEqual(format_angle(270.05), "270°03′")

    def test_difference_takes_the_short_way(self):
        self.assertAlmostEqual(difference(1.0, 359.0), 2.0)
        self.assertAlmostEqual(difference(359.0, 1.0), -2.0)
        self.assertAlmostEqual(difference(180.0, 0.0), 180.0)


if __name__ == "__main__":
    unittest.main()
