"""Checksum lists."""
import os
import tempfile
import unittest

from astrocal.core.datafiles import DataFileError, files_under, format_checksums, parse_checksums

A, B = "a" * 64, "0123456789abcdef" * 4


class ChecksumListTest(unittest.TestCase):
    def test_round_trip(self):
        entries = {"zoneinfo/Europe/Stockholm": A, "ephe/seas_18.se1": B}
        text = format_checksums(entries)
        self.assertEqual(text.splitlines()[0], f"{B}  ephe/seas_18.se1")  # sorted
        self.assertEqual(parse_checksums(text), entries)

    def test_comments_and_blank_lines(self):
        self.assertEqual(parse_checksums(f"# list\n\n{A}  x/y\n"), {"x/y": A})

    def test_rejects_malformed_lines(self):
        bad = [
            f"{A} x",                       # one space
            f"{A.upper()}  x",              # upper case
            f"{A[:63]}  x",                 # short digest
            f"{A}  /etc/passwd",            # absolute
            f"{A}  ../x",                   # climbs out
            f"{A}  a/../x",
            f"{A}  a//x",
            f"{A}  C:/x",                   # drive
            f"{A}  a\\x",                   # backslash
            f"{A}  ",                       # no path
            f"{A}  a\x00b",                 # NUL: open() would raise ValueError
            f"{A}  a\u202eb",               # invisible format character
        ]
        for line in bad:
            with self.assertRaises(DataFileError, msg=line):
                parse_checksums(line + "\n")

    def test_rejects_duplicates(self):
        with self.assertRaises(DataFileError):
            parse_checksums(f"{A}  x\n{B}  x\n")

    def test_files_under(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "ephe", "ast0"))
            for rel in ("ephe/seas_18.se1", "ephe/ast0/se00433s.se1", "other.txt"):
                open(os.path.join(d, *rel.split("/")), "w").close()
            self.assertEqual(files_under(d, "ephe"), ["ephe/seas_18.se1", "ephe/ast0/se00433s.se1"])

    def test_unlistable_folder_is_an_error_not_an_empty_list(self):
        # A check that skipped a folder it could not list would pass unseen.
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(DataFileError):
                files_under(d, "missing")


if __name__ == "__main__":
    unittest.main()
