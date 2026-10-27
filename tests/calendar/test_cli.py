"""Command line: input validation, exit codes and the no-overwrite rule."""
import contextlib
import datetime as dt
import hashlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

from astrocal.calendar import cli

FIXED = dt.datetime(2026, 10, 25, 12, 0, 0, tzinfo=dt.timezone.utc)
NO_GEO = ["--no-geo"]


def quiet(func, *args):
    """Run func with stdout and stderr captured; return its result or exit code."""
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        try:
            return func(*args)
        except SystemExit as exc:
            return exc.code


def write_geojson(directory, name, properties):
    """A one-square GeoJSON file; returns its path and SHA-256."""
    square = [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]]
    data = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": properties,
         "geometry": {"type": "Polygon", "coordinates": square}}]}
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    with open(path, "rb") as fh:
        return path, hashlib.sha256(fh.read()).hexdigest()


class ValidationTest(unittest.TestCase):
    def test_invalid_arguments_exit_with_1(self):
        cases = [
            ["--year", "1899"], ["--year", "2101"], ["--year", "abc"],
            ["--year", "2026", "--lead-days", "-1"],
            ["--year", "2026", "--lead-days", "366"],
        ]
        with tempfile.TemporaryDirectory() as d:
            for args in cases:
                self.assertEqual(quiet(cli.parse_args, args + NO_GEO + ["--out", d]), 1, args)
            self.assertEqual(quiet(cli.parse_args, NO_GEO + ["--out", d]), 1)  # --year missing

    def test_limits_are_accepted(self):
        for year, lead in (("1900", "0"), ("2100", "365")):
            args = cli.parse_args(["--year", year, "--lead-days", lead, "--out", "x"] + NO_GEO)
            self.assertEqual((args.year, args.lead_days), (int(year), int(lead)))

    def test_invalid_webpage_arguments_exit_with_1(self):
        cases = [
            ["--webpage", "--year", "2026"],
            ["--webpage", "--from-year", "2027", "--to-year", "2026"],
            ["--webpage", "--from-year", "1899"],
            ["--webpage", "--to-year", "2101"],
            ["--year", "2026", "--from-year", "2026"],
        ]
        with tempfile.TemporaryDirectory() as d:
            for args in cases:
                self.assertEqual(quiet(cli.parse_args, args + NO_GEO + ["--out", d]), 1, args)

    def test_webpage_defaults_to_all_years(self):
        args = cli.parse_args(["--webpage", "--out", "x"] + NO_GEO)
        self.assertEqual((args.from_year, args.to_year), (cli.MIN_YEAR, cli.MAX_YEAR))

    def test_invalid_geodata_arguments_exit_with_1(self):
        base = ["--year", "2026", "--out", "x"]
        cases = [
            [],                                                   # neither files nor --no-geo
            ["--countries", "c.geojson"],                         # marine missing
            ["--no-geo", "--countries", "c.geojson"],
            ["--no-geo", "--marine-sha256", "0" * 64],
            ["--countries", "c", "--marine", "m", "--countries-sha256", "abc"],
            ["--countries", "c", "--marine", "m", "--marine-sha256", "g" * 64],
        ]
        for extra in cases:
            self.assertEqual(quiet(cli.parse_args, base + extra), 1, extra)


class GeodataInputTest(unittest.TestCase):
    """Data files are checked before anything is computed (section 5)."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        d = self.dir.name
        self.countries, self.countries_sha = write_geojson(
            d, "countries.geojson",
            {"ADM0_A3": "TST", "ADMIN": "Testland", "SOVEREIGNT": "Testland", "TYPE": "Sovereign country"})
        self.marine, self.marine_sha = write_geojson(d, "marine.geojson", {"name": "Test Sea"})
        self.out = os.path.join(d, "out")

    def run_main(self, *extra):
        argv = ["--year", "2026", "--countries", self.countries, "--marine", self.marine,
                "--out", self.out, *extra]
        with mock.patch.object(cli, "_now", return_value=FIXED), \
                mock.patch.object(cli, "year_events", return_value=([], [])) as compute:
            return quiet(cli.main, argv), compute

    def test_matching_checksums_are_accepted_and_reported(self):
        code, compute = self.run_main("--countries-sha256", self.countries_sha.upper(),
                                      "--marine-sha256", self.marine_sha)
        self.assertEqual(code, 0)
        compute.assert_called_once()
        with open(os.path.join(self.out, "astro-calendar-2026_20261025T120000Z.md"),
                  encoding="utf-8") as fh:
            text = fh.read()
        size = os.path.getsize(self.countries)
        self.assertIn(f"- Countries data: countries.geojson, {size} bytes, SHA-256 "
                      f"{self.countries_sha}", text)
        self.assertIn("- Marine data: marine.geojson", text)

    def test_wrong_checksum_stops_before_computing(self):
        for option in ("--countries-sha256", "--marine-sha256"):
            code, compute = self.run_main(option, "0" * 64)
            self.assertEqual(code, 1, option)
            compute.assert_not_called()
            self.assertFalse(os.path.exists(self.out))

    def test_missing_file_exits_with_1(self):
        os.remove(self.marine)
        code, compute = self.run_main()
        self.assertEqual(code, 1)
        compute.assert_not_called()

    def test_no_geo_is_reported(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(cli, "_now", return_value=FIXED), \
                mock.patch.object(cli, "year_events", return_value=([], [])):
            self.assertEqual(quiet(cli.main, ["--year", "2026", "--out", d] + NO_GEO), 0)
            with open(os.path.join(d, "astro-calendar-2026_20261025T120000Z.md"),
                      encoding="utf-8") as fh:
                self.assertIn("- Countries data: not used (--no-geo)", fh.read())


class OutputTest(unittest.TestCase):
    BASE = "astro-calendar-2026_20261025T120000Z"

    def test_writes_markdown_and_icalendar_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(cli, "_now", return_value=FIXED):
            argv = ["--year", "2026", "--out", d] + NO_GEO
            self.assertEqual(quiet(cli.main, argv), 0)
            self.assertEqual(sorted(os.listdir(d)), [self.BASE + ".ics", self.BASE + ".md"])
            before = {}
            for name in os.listdir(d):
                with open(os.path.join(d, name), "rb") as fh:
                    before[name] = fh.read()
            self.assertIn(b"\r\nBEGIN:VEVENT\r\n", before[self.BASE + ".ics"])
            self.assertNotIn(b"\r", before[self.BASE + ".md"])
            self.assertEqual(quiet(cli.main, argv), 1)
            for name, content in before.items():
                with open(os.path.join(d, name), "rb") as fh:
                    self.assertEqual(fh.read(), content)
            self.assertEqual(len(os.listdir(d)), 2)

    def test_pair_is_written_whole_or_not_at_all(self):
        # If the iCalendar file cannot be written, the Markdown file written
        # just before it is removed again.
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(cli, "_now", return_value=FIXED), \
                mock.patch.object(cli, "year_events", return_value=([], [])):
            blocker = os.path.join(d, self.BASE + ".ics")
            with open(blocker, "w") as fh:
                fh.write("keep")
            self.assertEqual(quiet(cli.main, ["--year", "2026", "--out", d] + NO_GEO), 1)
            self.assertEqual(os.listdir(d), [self.BASE + ".ics"])
            with open(blocker) as fh:
                self.assertEqual(fh.read(), "keep")

    def test_webpage_written_once(self):
        # The page itself is tested in test_output_html; skip the computation here.
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(cli, "_now", return_value=FIXED), \
                mock.patch.object(cli, "year_events", return_value=([], [])):
            argv = ["--webpage", "--from-year", "2026", "--to-year", "2027", "--out", d] + NO_GEO
            self.assertEqual(quiet(cli.main, argv), 0)
            path = os.path.join(d, "astro-calendar-2026-2027_20261025T120000Z.html")
            with open(path, "rb") as fh:
                first = fh.read()
            self.assertTrue(first.startswith(b"<!doctype html>"))
            self.assertEqual(quiet(cli.main, argv), 1)
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), first)

    def test_out_naming_a_file_exits_with_1(self):
        with tempfile.TemporaryDirectory() as d:
            target = os.path.join(d, "not-a-directory")
            with open(target, "w") as fh:
                fh.write("keep")
            self.assertEqual(quiet(cli.main, ["--year", "2026", "--out", target] + NO_GEO), 1)
            with open(target) as fh:
                self.assertEqual(fh.read(), "keep")


class ExitCodeTest(unittest.TestCase):
    """2 for a failed self-check, 3 for ephemeris and internal errors; no files."""

    def run_failing(self, error):
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(cli, "year_events", side_effect=error), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
            out = os.path.join(d, "out")
            code = cli.main(["--year", "2026", "--out", out] + NO_GEO)
            self.assertFalse(os.path.exists(out), "no file or folder may be written")
        return code, stderr.getvalue()

    def test_self_check_failure(self):
        code, err = self.run_failing(cli.checks.SelfCheckError(["Mars: something impossible"]))
        self.assertEqual(code, 2)
        self.assertIn("self-check failed", err)
        self.assertIn("Mars: something impossible", err)

    def test_ephemeris_errors(self):
        for error in (cli.EphemerisError("Moshier ephemeris not used"),
                      cli.SwissEphError("swisseph failure"),
                      cli.ev.SearchLimitError("series not traced")):
            code, err = self.run_failing(error)
            self.assertEqual(code, 3, error)
            self.assertIn("ephemeris error", err)

    def test_unexpected_error_shows_traceback(self):
        code, err = self.run_failing(ZeroDivisionError("bug"))
        self.assertEqual(code, 3)
        self.assertIn("Traceback", err)
        self.assertIn("internal error, no files written", err)


if __name__ == "__main__":
    unittest.main()
