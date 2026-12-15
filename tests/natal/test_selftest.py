"""Self-tests at start (section 15), on a copy of the data folder."""
import os
import shutil
import tempfile
import unittest
from unittest import mock

from astrocal.core import ephemeris as eph
from astrocal.core import timezones
from astrocal.core.datafiles import parse_checksums, sha256_of
from astrocal.natal import selftest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
PACKAGE_DIR = os.path.dirname(os.path.abspath(eph.__file__))
NEEDED = ("checksums.sha256", "asteroids.csv", "ephe", "zoneinfo", "geonames")


@unittest.skipUnless(all(os.path.exists(os.path.join(DATA, n)) for n in NEEDED),
                     "natal data files not present")
class SelfTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = os.path.join(cls.tmp.name, "base")
        os.makedirs(cls.base)
        for name in NEEDED:
            src = os.path.join(DATA, name)
            (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, os.path.join(cls.base, name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.data = os.path.join(self.tmp.name, self.id().rsplit(".", 1)[-1])
        shutil.copytree(self.base, self.data)

    def tearDown(self):
        # run() points the process at the copy; point it back before it is removed.
        eph.set_ephemeris_dir(PACKAGE_DIR)
        timezones.use_catalogue(os.path.join(DATA, "zoneinfo"))
        shutil.rmtree(self.data)

    def write(self, rel, content=b"x"):
        path = os.path.join(self.data, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(content)

    def test_passes_on_good_data(self):
        report = selftest.run(self.data)
        self.assertEqual(report.problems, [])
        self.assertIn("ephe/seas_18.se1", report.checksums)

    def test_planted_delta_t_file_stops_start(self):
        # swe_deltat.txt in the ephemeris folder would silently shift every time.
        self.write("ephe/swe_deltat.txt", b"1970 500.0\n")
        report = selftest.run(self.data)
        self.assertEqual(report.problems, ["unknown file in the ephemeris folder: ephe/swe_deltat.txt"])

    def test_unknown_file_in_a_subfolder_stops_start(self):
        self.write("ephe/ast0/se00433s.se1")
        self.assertFalse(selftest.run(self.data).ok)

    def test_windows_files_are_ignored(self):
        self.write("ephe/desktop.ini")
        self.write("ephe/ast0/Thumbs.db")
        self.assertTrue(selftest.run(self.data).ok)

    def test_changed_file_stops_start(self):
        self.write("geonames/countryInfo.txt", b"changed")
        self.assertEqual(selftest.run(self.data).problems,
                         ["data file changed (checksum differs): geonames/countryInfo.txt"])

    def test_missing_file_stops_start(self):
        os.remove(os.path.join(self.data, "zoneinfo", "Europe", "Oslo"))
        self.assertEqual(selftest.run(self.data).problems,
                         ["data file missing: zoneinfo/Europe/Oslo"])

    def test_missing_fixed_star_catalogue_stops_start(self):
        # sefstars.txt is required, unlike the asteroid files.
        os.remove(os.path.join(self.data, "ephe", "sefstars.txt"))
        report = selftest.run(self.data)
        self.assertEqual((report.problems, report.missing_optional),
                         (["data file missing: ephe/sefstars.txt"], []))

    def test_missing_asteroid_file_is_only_listed(self):
        with open(os.path.join(self.data, "checksums.sha256"), "a", encoding="utf-8") as fh:
            fh.write("a" * 64 + "  ephe/ast0/se00433s.se1\n")
        report = selftest.run(self.data)
        self.assertEqual((report.problems, report.missing_optional), ([], ["ephe/ast0/se00433s.se1"]))

    def test_asteroid_list_is_read(self):
        report = selftest.run(self.data)
        self.assertEqual(len(report.asteroid_list), 196)
        self.assertEqual(report.asteroid_list[0].name, "Ceres")

    def test_changed_asteroid_list_stops_start(self):
        with open(os.path.join(self.data, "asteroids.csv"), "ab") as fh:
            fh.write(b"x")
        self.assertEqual(selftest.run(self.data).problems,
                         ["data file changed (checksum differs): asteroids.csv"])

    def test_asteroid_list_outside_the_checksum_list_stops_start(self):
        path = os.path.join(self.data, "checksums.sha256")
        with open(path, encoding="utf-8") as fh:
            lines = [line for line in fh if not line.endswith("  asteroids.csv\n")]
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.writelines(lines)
        self.assertEqual(selftest.run(self.data).problems,
                         ["asteroid list: asteroids.csv is not in the checksum list"])

    def test_missing_checksum_list_stops_start(self):
        os.remove(os.path.join(self.data, "checksums.sha256"))
        problems = selftest.run(self.data).problems
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("checksum list:"))

    def test_installed_tzdata_stops_start(self):
        with mock.patch.object(selftest.importlib.util, "find_spec", return_value=object()):
            problems = selftest.run(self.data).problems
        self.assertEqual(len(problems), 1)
        self.assertIn("'tzdata' is installed", problems[0])

    def test_wrong_time_zone_history_stops_start(self):
        # A catalogue where Stockholm is Berlin, as in the PyPI package tzdata.
        berlin = os.path.join(self.data, "zoneinfo", "Europe", "Berlin")
        shutil.copy(berlin, os.path.join(self.data, "zoneinfo", "Europe", "Stockholm"))
        lines = []
        with open(os.path.join(self.data, "checksums.sha256"), encoding="utf-8") as fh:
            for line in fh:
                if line.endswith("  zoneinfo/Europe/Stockholm\n"):
                    line = selftest.sha256_of(berlin) + line[64:]
                lines.append(line)
        with open(os.path.join(self.data, "checksums.sha256"), "w", encoding="utf-8", newline="\n") as fh:
            fh.writelines(lines)
        problems = selftest.run(self.data).problems
        self.assertIn("time zone check: Europe/Stockholm on 1945-07-01 at 12:00 is UTC+3, "
                      "expected UTC+1", problems)

    def test_unreadable_file_is_reported_not_raised(self):
        real = selftest.sha256_of

        def locked(path):
            if path.endswith("countryInfo.txt"):
                raise PermissionError(13, "Permission denied")
            return real(path)

        with mock.patch.object(selftest, "sha256_of", side_effect=locked):
            problems = selftest.run(self.data).problems
        self.assertEqual(problems, ["data file cannot be read: geonames/countryInfo.txt (Permission denied)"])

    def test_unlistable_ephemeris_folder_stops_start(self):
        # Fail closed: a folder that cannot be listed is not taken as empty.
        with mock.patch.object(selftest, "files_under",
                               side_effect=selftest.DataFileError("cannot list ephe: Access is denied")):
            problems = selftest.run(self.data).problems
        self.assertEqual(problems, ["ephemeris folder: cannot list ephe: Access is denied"])

    def test_ephemeris_errors_are_reported_not_raised(self):
        with mock.patch.object(selftest.chart, "compute", side_effect=eph.SwissEphError("read error")):
            problems = selftest.run(self.data).problems
        self.assertEqual(problems, ["reference chart: read error"])

    def test_zone_files_are_checked_when_used(self):
        # After a passing start, a zone file changed before its first use is refused.
        self.assertTrue(selftest.run(self.data).ok)
        with open(os.path.join(self.data, "zoneinfo", "America", "Lima"), "ab") as fh:
            fh.write(b"x")
        with self.assertRaises(timezones.TimeZoneError):
            timezones.get_zone("America/Lima")

    def test_tzdata_is_not_importable_here(self):
        self.assertEqual(selftest.check_tzdata_absent(), [])

    def test_main_prints_no_personal_data(self):
        # The console shows only the result; there is no input to leak.
        with mock.patch("sys.stdout") as out:
            self.assertEqual(selftest.main(["--data", self.data]), 0)
        printed = "".join(c.args[0] for c in out.write.call_args_list)
        self.assertTrue(printed.startswith("Self-test passed"))


class FixedStarCatalogueTest(unittest.TestCase):
    """sefstars.txt (R23): required and pinned, checked without the other data files."""
    def test_pinned_in_the_checksum_list(self):
        with open(os.path.join(DATA, "checksums.sha256"), encoding="utf-8") as fh:
            listed = parse_checksums(fh.read())
        self.assertEqual(listed["ephe/sefstars.txt"], selftest.FIXED_STAR_SHA256)
        self.assertEqual(selftest.check_fixed_star_catalogue(listed), [])

    @unittest.skipUnless(os.path.isfile(os.path.join(DATA, "ephe", "sefstars.txt")),
                         "data/ephe/sefstars.txt not present")
    def test_file_matches(self):
        self.assertEqual(sha256_of(os.path.join(DATA, "ephe", "sefstars.txt")),
                         "a9e3fbc1ac121f36458e2829848b41913d5d13b90c2b8c905bfb3811cea55599")

    def test_not_optional(self):
        self.assertFalse(selftest._is_optional("ephe/sefstars.txt"))
        self.assertTrue(selftest._is_optional("ephe/ast0/se00433s.se1"))

    def test_unlisted_or_other_file_stops_start(self):
        self.assertEqual(selftest.check_fixed_star_catalogue({}),
                         ["checksum list has no entry for ephe/sefstars.txt"])
        problems = selftest.check_fixed_star_catalogue({"ephe/sefstars.txt": "0" * 64})
        self.assertEqual(len(problems), 1)
        self.assertIn("expected " + selftest.FIXED_STAR_SHA256, problems[0])


if __name__ == "__main__":
    unittest.main()
