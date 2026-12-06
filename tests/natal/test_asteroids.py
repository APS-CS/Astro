"""Step 3, asteroids (natal specification steps 2-3, section 2): the list in
data/asteroids.csv, file names, row statuses, and astro-seek's reference
file."""
import os
import sys
import threading
import time
import unittest
from unittest import mock

from astrocal.core import asteroid_files
from astrocal.core import ephemeris as eph
from astrocal.core.datafiles import DataFileError
from astrocal.core.timeutil import datetime_to_jd
from astrocal.natal import asteroids, chart, export, selftest

from . import astroseek

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
EPHE = os.path.join(DATA, "ephe")
LIST = os.path.join(DATA, "asteroids.csv")
PACKAGE_DIR = os.path.dirname(os.path.abspath(eph.__file__))
HAVE_EPHE = os.path.isfile(os.path.join(EPHE, "seas_18.se1"))
FIXTURE = astroseek.fixture("astroseek_1970_asteroids.csv")
GROUP_SIZES = (7, 32, 11, 7, 13, 21, 18, 3, 10, 4, 16, 5, 4, 45)


def read_list():
    with open(LIST, "rb") as fh:
        return asteroids.parse(fh.read())


def fixture_rows():
    with open(FIXTURE, "rb") as fh:
        return fh.read().decode("utf-8").split("\r\n")


def pinned_present():
    """Relative paths of the list's files that are present (in tests the
    checksum list of the developer's data folder is not used)."""
    return {e.path for e in read_list()
            if e.path and os.path.isfile(os.path.join(DATA, *e.path.split("/")))}


class FileNameTest(unittest.TestCase):
    def test_short_files_as_in_swiss_ephemeris_2_10_03(self):
        self.assertEqual(asteroid_files.relative_path(433), "ephe/ast0/se00433s.se1")
        self.assertEqual(asteroid_files.relative_path(4227), "ephe/ast4/se04227s.se1")
        self.assertEqual(asteroid_files.relative_path(37530), "ephe/ast37/se37530s.se1")
        self.assertEqual(asteroid_files.relative_path(99999), "ephe/ast99/se99999s.se1")
        self.assertEqual(asteroid_files.relative_path(100000), "ephe/ast100/s100000s.se1")
        self.assertEqual(asteroid_files.relative_path(136199), "ephe/ast136/s136199s.se1")
        self.assertEqual(asteroid_files.relative_path(215463), "ephe/ast215/s215463s.se1")

    def test_numbers_must_be_positive(self):
        for bad in (0, -1, True):
            with self.assertRaises(ValueError):
                asteroid_files.relative_path(bad)


class ListTest(unittest.TestCase):
    """data/asteroids.csv as delivered."""

    @classmethod
    def setUpClass(cls):
        cls.entries = read_list()

    def test_rows_groups_and_names(self):
        self.assertEqual(len(self.entries), 196)
        self.assertEqual([e.order for e in self.entries], list(range(1, 197)))
        sizes = [sum(1 for e in self.entries if e.group == g) for g in range(1, 15)]
        self.assertEqual(tuple(sizes), GROUP_SIZES)
        names = {e.group: e.group_name for e in self.entries}
        self.assertEqual(names[9], "Health")
        self.assertEqual(names[11], "Negative")
        self.assertEqual(names[1], "Group 1")
        self.assertEqual(len({e.name for e in self.entries}), 184)

    def test_names_in_astroseeks_order(self):
        self.assertEqual([e.name for e in self.entries], [r.split(",")[0] for r in fixture_rows()])

    def test_sources(self):
        by_name = {e.name: e for e in self.entries}
        for name, number in (("Ceres", 1), ("Pallas", 2), ("Juno", 3), ("Vesta", 4), ("Pholus", 5145)):
            self.assertEqual((by_name[name].source, by_name[name].number, by_name[name].path),
                             ("seas_18", number, "ephe/seas_18.se1"))
        self.assertEqual((by_name["Lysithea"].source, by_name["Lysithea"].number, by_name["Lysithea"].path),
                         ("none", None, ""))
        for name, number in (("Hygeia", 10), ("Michaelangelo", 3001), ("DancingAngel", 37530),
                             ("Vulcan", 4464), ("Cleopatra", 216), ("Kali", 4227), ("Lilith", 1181),
                             ("Eris", 136199), ("Jobse", 215463)):
            self.assertEqual((by_name[name].source, by_name[name].number), ("file", number), name)

    def test_one_short_file_per_asteroid(self):
        files = {e.path for e in self.entries if e.source == "file"}
        self.assertEqual(len(files), 177)
        for e in self.entries:
            if e.source == "file":
                self.assertEqual(e.path, asteroid_files.relative_path(e.number))


class ParseTest(unittest.TestCase):
    """The app reads the list strictly; any deviation stops the start."""

    @classmethod
    def setUpClass(cls):
        with open(LIST, "rb") as fh:
            cls.raw = fh.read()

    def broken(self, old, new, count=1):
        self.assertIn(old, self.raw)
        with self.assertRaises(DataFileError):
            asteroids.parse(self.raw.replace(old, new, count))

    def test_good_list_parses(self):
        self.assertEqual(len(asteroids.parse(self.raw)), 196)

    def test_deviations_are_refused(self):
        self.broken(b"group,group_name", b"grp,group_name")                  # header
        self.broken(b",seas_18,ephe/seas_18.se1\n", b",seas_18,ephe/seas_18.se1,x\n")  # extra column
        self.broken(b"1,Group 1,1,Ceres", b"1,Group 1,2,Ceres")             # order gap/duplicate
        self.broken(b",seas_18,", b",jpl,")                                  # unknown source
        self.broken(b"ephe/ast0/se00433s.se1", b"ephe/ast0/se00434s.se1")    # path not for the number
        self.broken(b"ephe/ast0/se00433s.se1", b"../ast0/se00433s.se1")
        self.broken(b"\n", b"\r\n", 1)                                       # CRLF
        self.broken(b"Ceres", b"Ce\xffres")                                  # not UTF-8

    def test_names_are_made_safe(self):
        raw = self.raw.replace(b"1,Group 1,1,Ceres", b"1,Group 1,1,Ce<b>res")
        self.assertEqual(asteroids.parse(raw)[0].name, "Ce?b?res")
        raw = self.raw.replace(b",Group 1,", b",Group <1>,")
        self.assertEqual(asteroids.parse(raw)[0].group_name, "Group ?1?")

    def test_one_name_per_group(self):
        self.broken(b"1,Group 1,1,Ceres", b"1,Group X,1,Ceres")

    def test_missing_from_the_checksum_list(self):
        with self.assertRaises(DataFileError):
            asteroids.load(DATA, {})


class StatusTest(unittest.TestCase):
    """Rows that cannot be computed stay visible, with their reason."""

    JD = datetime_to_jd(selftest.REFERENCE_UTC)
    CUSPS = tuple(float(x) for x in range(0, 360, 30))

    @classmethod
    def setUpClass(cls):
        cls.entries = read_list()

    def compute(self, fake, pinned=None):
        pinned = {e.path for e in self.entries if e.path} if pinned is None else pinned
        with mock.patch.object(eph, "file_body_source", side_effect=fake):
            return asteroids.compute(self.entries, self.JD, self.CUSPS, pinned)

    def position(self, path_of, start=2268922.5, end=2488122.5):
        def fake(jd, body):
            return eph.FilePosition(10.0, -0.1, path_of(body), start, end)
        return fake

    @staticmethod
    def real_path(body):
        number = asteroids.SEAS_18_NUMBERS.get(body, body - eph.AST_OFFSET)
        rel = "ephe/seas_18.se1" if body in asteroids.SEAS_18_NUMBERS else asteroid_files.relative_path(number)
        return os.path.join(eph.ephemeris_dir(), *rel.split("/")[1:])

    def test_all_computed(self):
        rows = self.compute(self.position(self.real_path))
        statuses = {r.entry.name: r.status for r in rows}
        self.assertEqual(statuses["Lysithea"], asteroids.NOT_COMPUTED)
        self.assertEqual({s for n, s in statuses.items() if n != "Lysithea"}, {asteroids.OK})
        self.assertEqual(len(rows), 196)
        r = rows[0]
        self.assertEqual((r.sign, r.degree, r.retrograde, r.house), ("Aries", "10°00′", True, 1))

    def test_unpinned_file_is_never_opened(self):
        calls = []

        def fake(jd, body):
            calls.append(body)
            return self.position(self.real_path)(jd, body)
        rows = self.compute(fake, pinned={"ephe/seas_18.se1"})
        self.assertEqual(sum(r.status == asteroids.MISSING for r in rows), 196 - 5 - 1)
        self.assertEqual(sorted(set(calls)), sorted(asteroids.SEAS_18_NUMBERS))

    def test_missing_file(self):
        def fake(jd, body):
            raise eph.EphemerisFileMissing("SwissEph file 'se00433s.se1' not found")
        rows = self.compute(fake)
        self.assertEqual({r.status for r in rows if r.entry.source != "none"}, {asteroids.MISSING})
        self.assertEqual(rows[0].text, "file missing")
        self.assertIsNone(rows[0].sign)

    def test_wrong_file(self):
        rows = self.compute(self.position(lambda body: os.path.join(eph.ephemeris_dir(), "se00433.se1")))
        self.assertEqual({r.status for r in rows if r.entry.source != "none"}, {asteroids.WRONG_FILE})
        self.assertEqual(rows[0].text, "wrong ephemeris file")

    def test_file_must_cover_1900_to_2099(self):
        jd_1900, jd_2100 = asteroids.FIRST_JD, asteroids.END_JD
        for start, end in ((jd_1900 + 1, jd_2100), (jd_1900, jd_2100 - 1)):
            rows = self.compute(self.position(self.real_path, start, end))
            self.assertEqual({r.status for r in rows if r.entry.source != "none"}, {asteroids.OUT_OF_RANGE})
        self.assertEqual(rows[0].text, "file does not cover 1900–2099")
        rows = self.compute(self.position(self.real_path, jd_1900, jd_2100))
        self.assertEqual(rows[0].status, asteroids.OK)

    def test_date_outside_the_file(self):
        def fake(jd, body):
            raise eph.EphemerisRangeError("jd 2000000.5 < lower limit 2268922.5")
        self.assertEqual(self.compute(fake)[10].status, asteroids.OUT_OF_RANGE)

    def test_other_ephemeris_errors(self):
        def fake(jd, body):
            raise eph.SwissEphError("read error")
        rows = self.compute(fake)
        self.assertEqual(rows[10].status, asteroids.ERROR)
        self.assertEqual(rows[10].text, "could not be computed")

    def test_repeated_asteroids_are_computed_once(self):
        calls = []

        def fake(jd, body):
            calls.append(body)
            return self.position(self.real_path)(jd, body)
        self.compute(fake)
        self.assertEqual(len(calls), len(set(calls)))
        self.assertEqual(len(calls), 177 + 5)

    def test_text_lines(self):
        rows = self.compute(self.position(self.real_path))
        lines = export.render_asteroids(rows)
        self.assertEqual(lines[:3], ["", "Asteroids:", "Ceres,Aries,10°00’,R"])
        self.assertIn("Lysithea,not computed", lines)
        self.assertEqual(len(lines), 2 + 196)


@unittest.skipUnless(HAVE_EPHE, "data/ephe/seas_18.se1 not present")
class Seas18Test(unittest.TestCase):
    """Ceres, Pallas, Juno, Vesta and Pholus come from seas_18.se1, which
    every installation has."""

    def test_reference_values(self):
        eph.set_ephemeris_dir(EPHE)
        try:
            c = chart.compute(selftest.REFERENCE_UTC, selftest.REFERENCE_LAT, selftest.REFERENCE_LON)
            rows = asteroids.compute(read_list(), c.jd, c.cusps, {"ephe/seas_18.se1"})
        finally:
            eph.set_ephemeris_dir(PACKAGE_DIR)
        got = {r.entry.name: r.csv_line() for r in rows if r.entry.source == "seas_18"}
        self.assertEqual(got, {"Ceres": "Ceres,Aquarius,21°06’", "Pallas": "Pallas,Capricorn,28°03’",
                               "Juno": "Juno,Aquarius,4°39’", "Vesta": "Vesta,Leo,26°07’,R",
                               "Pholus": "Pholus,Aquarius,26°02’"})


@unittest.skipUnless(HAVE_EPHE and os.path.isfile(os.path.join(EPHE, "ast0", "se00433s.se1")),
                     "data/ephe/seas_18.se1 or ast0/se00433s.se1 not present")
class RenamedFileTest(unittest.TestCase):
    """A short file copied to the long file's name, which Swiss Ephemeris
    tries first, is refused by the library (the header names the file); the
    row and the self-test say so instead of using it. A genuine long file is
    read and reported as the wrong file (StatusTest, and the manual check in
    the specification, section 5)."""

    def test_short_file_under_the_long_name(self):
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "ast0"))
            shutil.copy(os.path.join(EPHE, "seas_18.se1"), d)
            short = os.path.join(EPHE, "ast0", "se00433s.se1")
            shutil.copy(short, os.path.join(d, "ast0", "se00433s.se1"))
            shutil.copy(short, os.path.join(d, "ast0", "se00433.se1"))
            eph.set_ephemeris_dir(d)
            try:
                entries = read_list()
                pinned = {"ephe/seas_18.se1", "ephe/ast0/se00433s.se1"}
                rows = asteroids.compute(entries, datetime_to_jd(selftest.REFERENCE_UTC),
                                         tuple(range(0, 360, 30)), pinned)
                problems, notes = selftest.check_reference_asteroids(entries, pinned)
            finally:
                eph.release_thread()
                eph.set_ephemeris_dir(PACKAGE_DIR)
        eros = [r for r in rows if r.entry.name == "Eros"]
        self.assertEqual({r.status for r in eros}, {asteroids.ERROR})
        self.assertEqual(problems, [])
        self.assertEqual(notes, ["asteroid file ephe/ast0/se00433s.se1: could not be computed"])


class AstroSeekFileTest(unittest.TestCase):
    """All 196 rows against astro-seek's export (section 2.7). Needs the 177
    asteroid files of appendix B in data/ephe."""

    @classmethod
    def setUpClass(cls):
        if not HAVE_EPHE:
            raise unittest.SkipTest("data/ephe/seas_18.se1 not present")
        entries = read_list()
        cls.pinned = pinned_present()
        files = {e.path for e in entries if e.source == "file"}
        missing = files - cls.pinned
        if missing:
            raise unittest.SkipTest(f"asteroid files not present: {len(missing)} of {len(files)} missing "
                                    "(appendix B of docs/natal-steg-2-3.md)")
        eph.set_ephemeris_dir(EPHE)
        cls.chart = chart.compute(selftest.REFERENCE_UTC, selftest.REFERENCE_LAT, selftest.REFERENCE_LON)
        cls.entries = entries
        start = time.perf_counter()
        cls.rows = asteroids.compute(entries, cls.chart.jd, cls.chart.cusps, cls.pinned)
        cls.seconds = time.perf_counter() - start

    @classmethod
    def tearDownClass(cls):
        eph.set_ephemeris_dir(PACKAGE_DIR)

    def test_rows_against_astroseek(self):
        failures = []
        for row, theirs in zip(self.rows, fixture_rows()):
            fields = theirs.split(",")
            what = f"row {row.entry.order}: {row.entry.name} (MPC {row.entry.number or '–'})"
            if row.entry.name != fields[0]:
                failures.append(f"{what}: name {fields[0]!r} in astro-seek's file")
                continue
            if row.status == asteroids.NOT_COMPUTED:
                continue        # explicitly not computed (Lysithea)
            if row.status != asteroids.OK:
                failures.append(f"{what}: {row.text}")
                continue
            if row.csv_line() == theirs:
                continue
            if row.retrograde != (fields[3:] == ["R"]):
                failures.append(f"{what}: R differs ({row.csv_line()} / {theirs})")
                continue
            problem = astroseek.check_minutes(row.lon, astroseek.position_minutes(fields[1], fields[2]),
                                              True, what)
            if problem:
                failures.append(problem)
        self.assertEqual(len(self.rows), len(fixture_rows()))
        self.assertEqual(failures, [])
        self.assertEqual([r.entry.name for r in self.rows if r.status == asteroids.NOT_COMPUTED], ["Lysithea"])

    def test_text_block_has_astroseeks_format(self):
        """Apart from Lysithea and boundary cases the block is byte for byte
        astro-seek's file."""
        block = export.render_asteroids(self.rows)[2:]
        theirs = fixture_rows()
        differ = [i for i, (a, b) in enumerate(zip(block, theirs)) if a != b]
        names = [self.rows[i].entry.name for i in differ]
        self.assertIn("Lysithea", names)
        for i in differ:
            if self.rows[i].entry.name == "Lysithea":
                self.assertEqual(block[i], "Lysithea,not computed")
            else:   # a boundary case: accepted above, the minute is all that differs
                ours_fields, their_fields = block[i].split(","), theirs[i].split(",")
                del ours_fields[2], their_fields[2]
                self.assertEqual(ours_fields, their_fields)

    def test_under_one_second(self):
        self.assertLess(self.seconds, 1.0)

    @unittest.skipUnless(sys.platform.startswith("linux"), "counts /proc/self/fd")
    def test_file_handles_do_not_leak(self):
        def count():
            return len(os.listdir("/proc/self/fd"))

        def work():
            asteroids.compute(self.entries, self.chart.jd, self.chart.cusps, self.pinned)
            eph.release_thread()

        before = count()
        for _ in range(3):
            t = threading.Thread(target=work)
            t.start()
            t.join()
        self.assertLessEqual(count(), before)


if __name__ == "__main__":
    unittest.main()
