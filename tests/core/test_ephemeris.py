"""The ephemeris wrapper: Moshier only, and a pinned ephemeris path."""
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

import swisseph

from astrocal.core import ephemeris as swe
from astrocal.core.ephemeris import EphemerisError, body_position

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EPHE = os.path.join(ROOT, "data", "ephe")


class EphemerisTest(unittest.TestCase):
    def test_speed_is_returned(self):
        lon, speed = body_position(2461041.5, swe.MARS)
        self.assertTrue(0.0 <= lon < 360.0)
        self.assertNotEqual(speed, 0.0)

    def test_rejects_non_moshier_result(self):
        fake = ((1.0, 0.0, 1.0, 0.5, 0.0, 0.0), swisseph.FLG_SWIEPH | swisseph.FLG_SPEED)
        with mock.patch.object(swe.swe, "calc_ut", return_value=fake):
            with self.assertRaises(EphemerisError):
                body_position(2461041.5, swe.MARS)


class FileBodyAndHousesTest(unittest.TestCase):
    PACKAGE_DIR = os.path.dirname(os.path.abspath(swe.__file__))

    def tearDown(self):
        swe.set_ephemeris_dir(self.PACKAGE_DIR)  # back to the import-time pin

    def test_missing_file_names_the_file(self):
        with tempfile.TemporaryDirectory() as empty:
            swe.set_ephemeris_dir(empty)
            with self.assertRaises(swe.EphemerisFileMissing) as cm:
                swe.file_body_position(2461041.5, swe.CHIRON)
            self.assertIn("seas_18.se1", str(cm.exception))

    def test_missing_asteroid_file(self):
        with tempfile.TemporaryDirectory() as empty:
            swe.set_ephemeris_dir(empty)
            with self.assertRaises(swe.EphemerisFileMissing) as cm:
                swe.file_body_source(2461041.5, swe.AST_OFFSET + 433)
            self.assertIn("se00433s.se1", str(cm.exception))

    @unittest.skipUnless(os.path.isfile(os.path.join(EPHE, "ast0", "se00433s.se1")),
                         "data/ephe/ast0/se00433s.se1 not present")
    def test_file_source_names_the_file_read_and_its_range(self):
        swe.set_ephemeris_dir(EPHE)
        found = swe.file_body_source(2440587.5, swe.AST_OFFSET + 433)
        self.assertEqual(os.path.normcase(os.path.normpath(found.path)),
                         os.path.normcase(os.path.join(EPHE, "ast0", "se00433s.se1")))
        self.assertLess(found.start, 2415020.5)     # before 1900
        self.assertGreater(found.end, 2488069.5)    # after 2100
        lon, speed = swe.file_body_position(2440587.5, swe.AST_OFFSET + 433)
        self.assertEqual((found.lon, found.speed), (lon, speed))
        with self.assertRaises(swe.EphemerisRangeError):
            swe.file_body_source(found.start - 1000, swe.AST_OFFSET + 433)
        with self.assertRaises(swe.EphemerisRangeError):
            swe.file_body_source(found.end + 1000, swe.AST_OFFSET + 433)

    @unittest.skipUnless(os.path.isfile(os.path.join(EPHE, "seas_18.se1")), "data/ephe not present")
    def test_file_source_for_seas_18(self):
        swe.set_ephemeris_dir(EPHE)
        found = swe.file_body_source(2440587.5, swe.CERES)
        self.assertEqual(os.path.basename(found.path), "seas_18.se1")

    def test_missing_fixed_star_catalogue(self):
        # pyswisseph says "could not find star name" both for a missing
        # catalogue and an unknown star; the missing file decides. A catalogue
        # read earlier stays in memory until the thread is released.
        swe.release_thread()
        try:
            with tempfile.TemporaryDirectory() as empty:
                swe.set_ephemeris_dir(empty)
                with self.assertRaises(swe.EphemerisFileMissing) as cm:
                    swe.fixed_star_position(2440587.5, ",alLeo")
                self.assertIn("could not find star name ,alLeo", str(cm.exception))
        finally:
            swe.release_thread()

    @unittest.skipUnless(os.path.isfile(os.path.join(EPHE, "sefstars.txt")),
                         "data/ephe/sefstars.txt not present")
    def test_unknown_fixed_star(self):
        swe.set_ephemeris_dir(EPHE)
        with self.assertRaises(swe.EphemerisError) as cm:
            swe.fixed_star_position(2440587.5, ",xxYyy")
        self.assertNotIsInstance(cm.exception, swe.EphemerisFileMissing)
        self.assertIn("could not find star name ,xxYyy", str(cm.exception))

    @unittest.skipUnless(os.path.isfile(os.path.join(EPHE, "sefstars.txt")),
                         "data/ephe/sefstars.txt not present")
    def test_fixed_star_by_designation(self):
        # Regulus at the reference moment, 1969-12-31 23:00 UTC: 149.4171°
        # (pyswisseph 2.10.3.2, the pinned catalogue).
        swe.set_ephemeris_dir(EPHE)
        self.assertAlmostEqual(swe.fixed_star_position(2440587.4583333335, ",alLeo"), 149.4171,
                               places=4)

    def test_fixed_star_must_be_the_one_asked_for(self):
        fake = ((69.4, -5.5, 1.0, 0.0, 0.0, 0.0), "Rohini,alTau", swisseph.FLG_MOSEPH)
        with mock.patch.object(swe.swe, "fixstar2_ut", return_value=fake):
            with self.assertRaises(EphemerisError) as cm:
                swe.fixed_star_position(2440587.5, ",alLeo")
        self.assertIn("Rohini,alTau", str(cm.exception))
        fake = ((149.4, 0.5, 1.0, 0.0, 0.0, 0.0), "Regulus,alLeo", swisseph.FLG_SWIEPH)
        with mock.patch.object(swe.swe, "fixstar2_ut", return_value=fake):
            with self.assertRaises(EphemerisError):
                swe.fixed_star_position(2440587.5, ",alLeo")

    def test_polar_circle(self):
        with self.assertRaises(swe.PolarCircleError):
            swe.houses(2461041.5, 67.85, 20.22, b"P")
        cusps, ascmc = swe.houses(2461041.5, 67.85, 20.22, b"O")
        self.assertEqual(len(cusps), 12)

    @unittest.skipUnless(os.path.isfile(os.path.join(EPHE, "seas_18.se1")), "data/ephe not present")
    def test_new_threads_use_the_pinned_path(self):
        # The path is thread-local in pyswisseph: a new thread starts with the
        # library default \sweph\ephe\ unless the wrapper pins it. Chiron's
        # file is only in the data folder, so the thread finds it only if
        # the path was pinned there.
        swe.set_ephemeris_dir(EPHE)
        in_thread = []

        def work():
            try:
                in_thread.append(swe.file_body_position(2461041.5, swe.CHIRON))
            except swe.EphemerisError as exc:
                in_thread.append(exc)

        t = threading.Thread(target=work)
        t.start()
        t.join()
        self.assertEqual(in_thread, [swe.file_body_position(2461041.5, swe.CHIRON)])

    @unittest.skipUnless(os.path.isfile(os.path.join(EPHE, "seas_18.se1")), "data/ephe not present")
    @unittest.skipUnless(sys.platform == "win32", "the handle count is read with a Windows API")
    def test_finished_threads_keep_no_files_open(self):
        # Swiss Ephemeris keeps open files per thread; without release_thread
        # every finished thread left one handle, and after about 500 the
        # ephemeris file could no longer be opened.
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p

        def handles():
            n = ctypes.c_ulong()
            kernel32.GetProcessHandleCount(ctypes.c_void_p(kernel32.GetCurrentProcess()), ctypes.byref(n))
            return n.value

        def work():
            try:
                swe.file_body_position(2461041.5, swe.CHIRON)
            finally:
                swe.release_thread()

        def run_threads(count):
            for _ in range(count):
                t = threading.Thread(target=work)
                t.start()
                t.join()

        swe.set_ephemeris_dir(EPHE)
        main_thread = swe.file_body_position(2461041.5, swe.CHIRON)
        run_threads(5)  # one-time allocations settle first
        before = handles()
        run_threads(60)
        self.assertLess(handles() - before, 10)
        self.assertEqual(swe.file_body_position(2461041.5, swe.CHIRON), main_thread)

    def test_lock_is_reentrant(self):
        with swe.LOCK:
            body_position(2461041.5, swe.SUN)


class EphemerisPathTest(unittest.TestCase):
    """Swiss Ephemeris reads swe_deltat.txt from its ephemeris path, and the
    SE_EPHE_PATH environment variable overrides any path set from code. A
    planted file must not change the program's results."""

    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    JD = 2461041.5  # 2026-01-01

    def moon_in_child(self, protected, ephe_dir):
        code = ("import swisseph as swe\n"
                + ("import astrocal.core.ephemeris\n" if protected else "")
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
