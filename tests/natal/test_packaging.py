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


class ReadmeTest(unittest.TestCase):
    def test_plain_text_with_the_required_notices(self):
        text = read("README.txt")
        for needed in ("Start.bat", "AGPL", "GeoNames", "never uses the internet", "3.11.9"):
            self.assertIn(needed, text)


if __name__ == "__main__":
    unittest.main()
