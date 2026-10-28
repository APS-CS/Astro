"""Start-up: failures end with a plain message and an exit code, never a traceback."""
import contextlib
import io
import unittest
from unittest import mock

from astrocal.natal import app, selftest

from .test_api import PLACES


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = app.main(argv)
    return code, out.getvalue()


class StartTest(unittest.TestCase):
    def test_failed_self_test_stops_start(self):
        report = selftest.Report(problems=["data file missing: ephe/seas_18.se1"])
        with mock.patch.object(app.selftest, "run", return_value=report):
            code, out = run(["--data", "data"])
        self.assertEqual(code, 1)
        self.assertIn("cannot start, because a self-test failed", out)
        self.assertIn("data file missing: ephe/seas_18.se1", out)

    def test_server_that_cannot_open_is_a_plain_message(self):
        with mock.patch.object(app.selftest, "run", return_value=selftest.Report()), \
                mock.patch.object(app.places, "load", return_value=PLACES), \
                mock.patch.object(app.server, "create", side_effect=OSError(10048, "Address in use")):
            code, out = run(["--data", "data"])
        self.assertEqual(code, 1)
        self.assertIn("the local server could not be opened (Address in use)", out)

    def test_address_is_shown_when_no_browser_opens(self):
        with mock.patch.object(app.selftest, "run", return_value=selftest.Report()), \
                mock.patch.object(app.places, "load", return_value=PLACES), \
                mock.patch.object(app.server.AppServer, "run", lambda srv: srv.server_close()), \
                mock.patch.object(app.webbrowser, "open", return_value=False):
            code, out = run(["--data", "data"])
        self.assertEqual(code, 0)
        self.assertRegex(out, r"Open this address in your browser: http://127\.0\.0\.1:\d+/[\w-]{43}/\n")

    def test_console_lines_cannot_carry_control_characters(self):
        # A file name in the data folder reaches the console in a self-test
        # message; escape sequences and line breaks in it are shown, not run.
        name = "unknown file in the ephemeris folder: ephe/x\x1b[2J\u202e\nfake"
        with mock.patch.object(app.selftest, "run", return_value=selftest.Report(problems=[name])):
            code, out = run(["--data", "data"])
        self.assertEqual(code, 1)
        self.assertIn("ephe/x\\x1b[2J\\u202e\\nfake", out)
        self.assertNotIn("\x1b", out)

    def test_ctrl_c_stops_quietly(self):
        # Ctrl+C in the console window is a normal way to stop: no traceback,
        # and exit code 0, so Start.bat does not report a failed start.
        for stage in ("run", "load"):
            with mock.patch.object(app.selftest, "run", return_value=selftest.Report()), \
                    mock.patch.object(app.places, "load",
                                      side_effect=KeyboardInterrupt if stage == "load" else None,
                                      return_value=PLACES), \
                    mock.patch.object(app.server.AppServer, "run", side_effect=KeyboardInterrupt), \
                    mock.patch.object(app.webbrowser, "open"):
                code, out = run(["--data", "data"])
            self.assertEqual(code, 0, stage)
            self.assertTrue(out.rstrip().endswith("AstroNatal has stopped."), stage)


if __name__ == "__main__":
    unittest.main()
