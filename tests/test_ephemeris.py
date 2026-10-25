"""Time conversion, position format and the ephemeris wrapper."""
import datetime as dt
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import swisseph as swe

from astrocal import ephemeris
from astrocal.ephemeris import (EphemerisError, body_position, datetime_to_jd,
                                format_position, format_utc, jd_to_minute)

UTC = dt.timezone.utc


class TimeTest(unittest.TestCase):
    def test_rollover_at_half_minute(self):
        jd = datetime_to_jd(dt.datetime(2026, 12, 31, 23, 59, 30, tzinfo=UTC))
        self.assertEqual(format_utc(jd_to_minute(jd)), "2027-01-01 00:00 UTC")

    def test_rounds_down_below_half_minute(self):
        jd = datetime_to_jd(dt.datetime(2026, 12, 31, 23, 59, 29, 999000, tzinfo=UTC))
        self.assertEqual(format_utc(jd_to_minute(jd)), "2026-12-31 23:59 UTC")

    def test_epoch(self):
        self.assertEqual(jd_to_minute(2440587.5),
                         dt.datetime(1970, 1, 1, tzinfo=UTC))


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


class EphemerisTest(unittest.TestCase):
    def test_speed_is_returned(self):
        lon, speed = body_position(2461041.5, swe.MARS)
        self.assertTrue(0.0 <= lon < 360.0)
        self.assertNotEqual(speed, 0.0)

    def test_rejects_non_moshier_result(self):
        fake = ((1.0, 0.0, 1.0, 0.5, 0.0, 0.0), swe.FLG_SWIEPH | swe.FLG_SPEED)
        with mock.patch.object(ephemeris.swe, "calc_ut", return_value=fake):
            with self.assertRaises(EphemerisError):
                body_position(2461041.5, swe.MARS)

    def test_extend_back_matches_fresh_grid(self):
        bodies = (swe.JUPITER, swe.PLUTO)
        g = ephemeris.Grid(2461000.5, 2461010.5, bodies)
        g.extend_back(3.2)  # rounds up to 7 whole steps
        fresh = ephemeris.Grid(2460997.0, 2461010.5, bodies)
        self.assertEqual((g.start, g.n, g.end), (fresh.start, fresh.n, fresh.end))
        for b in bodies:
            self.assertEqual(list(g.lon[b]), list(fresh.lon[b]))
            self.assertEqual(list(g.speed[b]), list(fresh.speed[b]))

    def test_extend_forward_matches_fresh_grid(self):
        bodies = (swe.SATURN,)
        g = ephemeris.Grid(2461000.5, 2461010.5, bodies)
        g.extend_forward(3.2)  # rounds up to 7 whole steps
        fresh = ephemeris.Grid(2461000.5, 2461014.0, bodies)
        self.assertEqual((g.start, g.n, g.end), (fresh.start, fresh.n, fresh.end))
        self.assertEqual(list(g.lon[swe.SATURN]), list(fresh.lon[swe.SATURN]))
        self.assertEqual(list(g.speed[swe.SATURN]), list(fresh.speed[swe.SATURN]))

    def test_subset_is_independent(self):
        g = ephemeris.Grid(2461000.5, 2461002.5, (swe.SUN, swe.MARS))
        sub = g.subset((swe.MARS,))
        sub.extend_back(1.0)
        sub.extend_forward(1.0)
        self.assertEqual(g.n, 5)
        self.assertEqual(set(sub.lon), {swe.MARS})

    def test_window(self):
        start, end = ephemeris.search_window(2027)
        self.assertEqual(jd_to_minute(start + 400), dt.datetime(2027, 1, 1, tzinfo=UTC))
        self.assertEqual(jd_to_minute(end - 400), dt.datetime(2028, 1, 1, tzinfo=UTC))


class EphemerisPathTest(unittest.TestCase):
    """Swiss Ephemeris reads swe_deltat.txt from its ephemeris path, and the
    SE_EPHE_PATH environment variable overrides any path set from code. A
    planted file must not change the program's results."""

    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    JD = 2461041.5  # 2026-01-01

    def moon_in_child(self, protected, ephe_dir):
        code = ("import swisseph as swe\n"
                + ("import astrocal.ephemeris\n" if protected else "")
                + f"xx, _ = swe.calc_ut({self.JD}, swe.MOON, swe.FLG_MOSEPH | swe.FLG_SPEED)\n"
                + "print(repr(xx[0]))\n")
        env = dict(os.environ, SE_EPHE_PATH=ephe_dir)
        out = subprocess.run([sys.executable, "-c", code], cwd=self.ROOT, env=env,
                             capture_output=True, text=True, check=True)
        return float(out.stdout)

    def test_planted_delta_t_file_is_ignored(self):
        expected = body_position(self.JD, swe.MOON)[0]
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "swe_deltat.txt"), "w") as fh:
                fh.write("".join(f"{y} 500.0\n" for y in range(2020, 2031)))
            # Control: without the package's protection the file takes effect.
            self.assertNotEqual(self.moon_in_child(False, d), expected)
            self.assertEqual(self.moon_in_child(True, d), expected)


if __name__ == "__main__":
    unittest.main()
