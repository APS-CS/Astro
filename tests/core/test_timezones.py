"""Local time to UTC with the program's own catalogue (needs data/zoneinfo)."""
import datetime as dt
import hashlib
import os
import tempfile
import unittest
import zoneinfo

from astrocal.core import timezones

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CATALOGUE = os.path.join(ROOT, "data", "zoneinfo")


def setUpModule():
    if not os.path.isdir(CATALOGUE):
        raise unittest.SkipTest("data/zoneinfo not present (tools/extract_zoneinfo.py)")
    timezones.use_catalogue(CATALOGUE)


def local(*args):
    return dt.datetime(*args)


class OffsetTest(unittest.TestCase):
    def test_swedish_history(self):
        # Section 7.1: the old history that the PyPI package tzdata lacks.
        for day, hours in (((1916, 6, 1), 2), ((1940, 7, 1), 1), ((1945, 7, 1), 1),
                           ((1947, 7, 1), 1), ((1950, 7, 1), 1), ((1980, 7, 1), 2)):
            (r,) = timezones.resolve(local(*day, 12), "Europe/Stockholm")
            self.assertEqual(r.offset, dt.timedelta(hours=hours), day)

    def test_reference_moment(self):
        (r,) = timezones.resolve(local(1970, 1, 1, 0, 0), "Europe/Stockholm")
        self.assertEqual(r.utc, dt.datetime(1969, 12, 31, 23, 0, tzinfo=dt.timezone.utc))
        self.assertEqual((r.abbreviation, r.dst), ("CET", False))
        self.assertEqual(timezones.format_offset(r.offset), "UTC+1")

    def test_summer_time_is_reported(self):
        (r,) = timezones.resolve(local(1980, 7, 1, 12), "Europe/Stockholm")
        self.assertEqual((r.abbreviation, r.dst), ("CEST", True))


class ClockChangeTest(unittest.TestCase):
    def test_autumn_change_is_ambiguous(self):
        # Sweden's clocks went back at 03:00 on 28 September 1980 (verified
        # against the catalogue), so 02:30 happened twice.
        readings = timezones.resolve(local(1980, 9, 28, 2, 30), "Europe/Stockholm")
        self.assertEqual([timezones.format_offset(r.offset) for r in readings], ["UTC+2", "UTC+1"])
        self.assertEqual([r.abbreviation for r in readings], ["CEST", "CET"])
        self.assertEqual(readings[1].utc - readings[0].utc, dt.timedelta(hours=1))

    def test_spring_change_does_not_exist(self):
        with self.assertRaises(timezones.NonexistentTime):
            timezones.resolve(local(1980, 4, 6, 2, 30), "Europe/Stockholm")

    def test_times_next_to_the_changes(self):
        self.assertEqual(len(timezones.resolve(local(1980, 9, 28, 3, 0), "Europe/Stockholm")), 1)
        self.assertEqual(len(timezones.resolve(local(1980, 4, 6, 3, 0), "Europe/Stockholm")), 1)


class CatalogueTest(unittest.TestCase):
    def test_unknown_zone(self):
        with self.assertRaises(timezones.TimeZoneError):
            timezones.get_zone("Mars/Olympus_Mons")
        with self.assertRaises(timezones.TimeZoneError):
            timezones.get_zone("../../etc/passwd")

    def test_no_fallback_to_other_sources(self):
        with tempfile.TemporaryDirectory() as empty:
            try:
                timezones.use_catalogue(empty)
                with self.assertRaises(timezones.TimeZoneError):
                    timezones.get_zone("Europe/Stockholm")
            finally:
                timezones.use_catalogue(CATALOGUE)

    def test_missing_catalogue(self):
        with self.assertRaises(timezones.TimeZoneError):
            timezones.use_catalogue(os.path.join(CATALOGUE, "missing"))
        self.assertEqual(zoneinfo.TZPATH, (os.path.abspath(CATALOGUE),))

    def test_checked_catalogue(self):
        """With checksums, a zone is read from exactly the checked bytes when
        first used, and only listed names exist."""
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "Europe"))
            sums = {}
            for name in ("Europe/Stockholm", "Europe/Oslo"):
                with open(os.path.join(CATALOGUE, *name.split("/")), "rb") as fh:
                    raw = fh.read()
                with open(os.path.join(d, *name.split("/")), "wb") as fh:
                    fh.write(raw)
                sums[name] = hashlib.sha256(raw).hexdigest()
            try:
                timezones.use_catalogue(d, sums)
                (r,) = timezones.resolve(local(1945, 7, 1, 12), "Europe/Stockholm")
                self.assertEqual(r.offset, dt.timedelta(hours=1))
                # Not listed: unknown, even though zoneinfo itself would find it.
                with self.assertRaises(timezones.TimeZoneError):
                    timezones.get_zone("Europe/Berlin")
                with self.assertRaises(timezones.TimeZoneError):
                    timezones.get_zone("../Europe/Oslo")
                # Changed after the start-up check, before first use: refused.
                with open(os.path.join(d, "Europe", "Oslo"), "ab") as fh:
                    fh.write(b"x")
                with self.assertRaises(timezones.TimeZoneError) as cm:
                    timezones.get_zone("Europe/Oslo")
                self.assertIn("checksum differs", str(cm.exception))
                # Once loaded, a zone keeps the checked content.
                with open(os.path.join(d, "Europe", "Stockholm"), "ab") as fh:
                    fh.write(b"x")
                self.assertEqual(timezones.get_zone("Europe/Stockholm").key, "Europe/Stockholm")
            finally:
                timezones.use_catalogue(CATALOGUE)

    def test_offset_format(self):
        f = timezones.format_offset
        self.assertEqual(f(dt.timedelta(hours=-3, minutes=-30)), "UTC-3:30")
        self.assertEqual(f(dt.timedelta(minutes=20, seconds=8)), "UTC+0:20:08")
        self.assertEqual(f(dt.timedelta(0)), "UTC+0")


if __name__ == "__main__":
    unittest.main()
