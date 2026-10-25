"""Two runs with the same input give the same files (section 16): the
Markdown file differs only in its generation time, the iCalendar file not
at all."""
import contextlib
import datetime as dt
import io
import os
import re
import tempfile
import unittest
from unittest import mock

from astrocal import __main__ as cli

UTC = dt.timezone.utc


def run(directory, when):
    with mock.patch.object(cli, "_now", return_value=when), \
            contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main(["--year", "2026", "--no-geo", "--out", directory])
    files = {}
    for name in os.listdir(directory):
        with open(os.path.join(directory, name), "rb") as fh:
            files[os.path.splitext(name)[1]] = fh.read()
    return code, files


class DeterminismTest(unittest.TestCase):
    def test_same_input_same_output(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            code_a, first = run(a, dt.datetime(2026, 10, 25, 12, 0, tzinfo=UTC))
            code_b, second = run(b, dt.datetime(2027, 1, 2, 3, 4, tzinfo=UTC))
        self.assertEqual((code_a, code_b), (0, 0))
        self.assertEqual(sorted(first), [".ics", ".md"])
        self.assertEqual(first[".ics"], second[".ics"])
        generated = re.compile(rb"^- Generated: .*$", re.M)
        self.assertEqual(generated.sub(b"", first[".md"]), generated.sub(b"", second[".md"]))
        self.assertNotEqual(first[".md"], second[".md"])          # the time itself differs


if __name__ == "__main__":
    unittest.main()
