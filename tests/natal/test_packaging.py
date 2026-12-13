"""The files delivered next to the app (section 5.1)."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PACKAGING = os.path.join(ROOT, "packaging")


def read(name):
    # ASCII only: cmd.exe reads batch files in the console's code page.
    with open(os.path.join(PACKAGING, name), encoding="ascii") as fh:
        return fh.read()


class StartFileTest(unittest.TestCase):
    def test_runs_the_app_isolated_from_its_own_folder(self):
        text = read("Start.bat")
        self.assertIn('pushd "%~dp0"', text)  # also works on a network path
        self.assertIn(r'"python\python.exe" -I -B -m astrocal.natal_app --data data', text)
        self.assertIn("popd", text)
        self.assertNotIn("cd /d", text)

    def test_waits_only_when_the_start_failed(self):
        text = read("Start.bat")
        self.assertIn("if errorlevel 1 (", text)
        self.assertEqual(text.count("pause"), 1)


class ProjectStartFileTest(unittest.TestCase):
    """Start AstroNatal.bat in the project folder, not delivered."""

    def setUp(self):
        with open(os.path.join(ROOT, "Start AstroNatal.bat"), "rb") as fh:
            self.raw = fh.read()
        self.text = self.raw.decode("ascii")

    def test_windows_line_endings(self):
        self.assertEqual(self.raw.count(b"\n"), self.raw.count(b"\r\n"))

    def test_starts_the_built_app_or_the_source(self):
        self.assertIn('pushd "%~dp0"', self.text)
        self.assertIn(r'call "dist\AstroNatal\Start.bat"', self.text)
        self.assertIn(r'".venv\Scripts\python.exe" -E -s -B -m astrocal.natal_app --data data', self.text)

    def test_every_label_exists(self):
        lines = self.text.splitlines()
        targets = {line.split("goto ")[1] for line in lines if "goto " in line}
        self.assertEqual(targets, {line[1:] for line in lines if line.startswith(":")})


class ReadmeTest(unittest.TestCase):
    def test_plain_text_with_the_required_notices(self):
        text = read("README.txt")
        for needed in ("Start.bat", "AGPL", "GeoNames", "never uses the internet", "3.11.9"):
            self.assertIn(needed, text)


if __name__ == "__main__":
    unittest.main()
