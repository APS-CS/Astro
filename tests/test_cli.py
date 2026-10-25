"""Command line: input validation, exit codes and the no-overwrite rule."""
import contextlib
import datetime as dt
import io
import os
import tempfile
import unittest
from unittest import mock

from astrocal import __main__ as cli

FIXED = dt.datetime(2026, 10, 25, 12, 0, 0, tzinfo=dt.timezone.utc)


def quiet(func, *args):
    """Run func with stdout and stderr captured; return its result or exit code."""
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        try:
            return func(*args)
        except SystemExit as exc:
            return exc.code


class ValidationTest(unittest.TestCase):
    def test_invalid_arguments_exit_with_1(self):
        cases = [
            ["--year", "1899"], ["--year", "2101"], ["--year", "abc"],
            ["--year", "2026", "--lead-days", "-1"],
            ["--year", "2026", "--lead-days", "366"],
        ]
        with tempfile.TemporaryDirectory() as d:
            for args in cases:
                self.assertEqual(quiet(cli.parse_args, args + ["--out", d]), 1, args)
            self.assertEqual(quiet(cli.parse_args, ["--out", d]), 1)  # --year missing

    def test_limits_are_accepted(self):
        for year, lead in (("1900", "0"), ("2100", "365")):
            args = cli.parse_args(["--year", year, "--lead-days", lead, "--out", "x"])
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
                self.assertEqual(quiet(cli.parse_args, args + ["--out", d]), 1, args)

    def test_webpage_defaults_to_all_years(self):
        args = cli.parse_args(["--webpage", "--out", "x"])
        self.assertEqual((args.from_year, args.to_year), (cli.MIN_YEAR, cli.MAX_YEAR))


class OutputTest(unittest.TestCase):
    def test_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(cli, "_now", return_value=FIXED):
            argv = ["--year", "2026", "--out", d]
            self.assertEqual(quiet(cli.main, argv), 0)
            path = os.path.join(d, "astro-calendar-2026_20261025T120000Z.md")
            with open(path, "rb") as fh:
                first = fh.read()
            self.assertEqual(quiet(cli.main, argv), 1)
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), first)
            self.assertEqual(os.listdir(d), [os.path.basename(path)])

    def test_webpage_written_once(self):
        # The page itself is tested in test_output_html; skip the computation here.
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(cli, "_now", return_value=FIXED), \
                mock.patch.object(cli, "year_events", return_value=[]):
            argv = ["--webpage", "--from-year", "2026", "--to-year", "2027", "--out", d]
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
            self.assertEqual(quiet(cli.main, ["--year", "2026", "--out", target]), 1)
            with open(target) as fh:
                self.assertEqual(fh.read(), "keep")


if __name__ == "__main__":
    unittest.main()
