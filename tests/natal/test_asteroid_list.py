"""tools/asteroid_list.py: data/asteroids.csv from seasnam.txt and
astro-seek's list (natal specification steps 2-3, section 2.3)."""
import hashlib
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import asteroid_list  # noqa: E402

from astrocal.natal import asteroids  # noqa: E402

LIST = os.path.join(ROOT, "data", "asteroids.csv")
ASTROSEEK = os.path.join(ROOT, "tests", "natal", "fixtures", "astroseek_1970_asteroids.csv")
VENDOR_SEASNAM = os.path.join(ROOT, "vendor", "seasnam.txt")


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def fake_seasnam(extra=(), drop=()):
    """A seasnam.txt with exactly the numbers data/asteroids.csv uses, under
    the names seasnam.txt gives them, plus unrelated filler lines."""
    with open(LIST, "rb") as fh:
        entries = asteroids.parse(fh.read())
    names = {}
    exceptions = {k: v for k, v in asteroid_list.EXCEPTIONS.items()}
    for e in entries:
        if e.number is None:
            continue
        names[e.number] = exceptions[e.name][1] if e.name in exceptions else e.name
    names.update({999990 + i: f"Filler {i}" for i in range(3)})
    names.update(dict(extra))
    for number in drop:
        names.pop(number)
    return "".join(f"{n:06d}  {name}\n" for n, name in sorted(names.items())).encode("ascii")


class BuildTest(unittest.TestCase):
    def test_rebuilds_the_delivered_list(self):
        self.assertEqual(asteroid_list.build(fake_seasnam(), read(ASTROSEEK)), read(LIST).decode("utf-8"))

    @unittest.skipUnless(os.path.isfile(VENDOR_SEASNAM), "vendor/seasnam.txt not present")
    def test_with_the_real_seasnam(self):
        raw = read(VENDOR_SEASNAM)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), asteroid_list.SEASNAM_SHA256)
        self.assertEqual(asteroid_list.build(raw, read(ASTROSEEK)), read(LIST).decode("utf-8"))

    def refused(self, seasnam=None, astroseek=None):
        with self.assertRaises(asteroid_list.ListError):
            asteroid_list.build(seasnam if seasnam is not None else fake_seasnam(),
                                astroseek if astroseek is not None else read(ASTROSEEK))

    def test_name_with_two_numbers_is_refused(self):
        self.refused(fake_seasnam(extra=[(999998, "Varuna")]))

    def test_name_without_a_number_is_refused(self):
        self.refused(fake_seasnam(drop=[20000]))           # Varuna

    def test_exception_must_name_the_expected_object(self):
        self.refused(fake_seasnam(extra=[(4227, "Kali")]))  # 4227 must be Kaali

    def test_malformed_seasnam_line_is_refused(self):
        self.refused(fake_seasnam() + b"12345 Short\n")
        self.refused(fake_seasnam() + b"000123  Tab\tname\n")

    def test_group_boundaries_are_checked(self):
        rows = read(ASTROSEEK).split(b"\r\n")
        rows[8], rows[9] = rows[9], rows[8]                 # Alkeste before Adonis
        self.refused(astroseek=b"\r\n".join(rows))
        self.refused(astroseek=b"\r\n".join(rows[:-1]))     # one row short

    def test_seas_18_numbers_are_checked(self):
        self.refused(fake_seasnam(extra=[(5145, "Pholos")]))


class CommandLineTest(unittest.TestCase):
    def run_main(self, *args):
        with redirect_stderr(io.StringIO()):
            try:
                asteroid_list.main(list(args))
            except SystemExit as exc:
                return exc.code
        return 0

    def test_checks_the_sha256_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            seasnam = os.path.join(d, "seasnam.txt")
            with open(seasnam, "wb") as fh:
                fh.write(fake_seasnam())
            digest = hashlib.sha256(fake_seasnam()).hexdigest()
            out = os.path.join(d, "asteroids.csv.new")
            self.assertNotEqual(self.run_main("--seasnam", seasnam, "--sha256", "0" * 64,
                                              "--astroseek", ASTROSEEK, "--out", out), 0)
            self.assertFalse(os.path.exists(out))
            self.assertEqual(self.run_main("--seasnam", seasnam, "--sha256", digest,
                                           "--astroseek", ASTROSEEK, "--out", out), 0)
            self.assertEqual(read(out), read(LIST))
            self.assertNotEqual(self.run_main("--seasnam", seasnam, "--sha256", digest,
                                              "--astroseek", ASTROSEEK, "--out", out), 0)


if __name__ == "__main__":
    unittest.main()
