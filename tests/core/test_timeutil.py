"""Time conversion."""
import datetime as dt
import unittest

from astrocal.core.timeutil import datetime_to_jd, format_utc, jd_to_minute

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


if __name__ == "__main__":
    unittest.main()
