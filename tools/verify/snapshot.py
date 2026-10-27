"""Byte-for-byte snapshot of the calendar's output with a fixed clock.

Run before and after a change that must not alter the output, then compare
the two folders (diff -r, or fc /b per file):

    python tools/verify/snapshot.py OUT COUNTRIES.geojson MARINE.geojson
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the project root
import contextlib, datetime as dt, io, os, sys
from unittest import mock
from astrocal.calendar import cli
out, countries, marine = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)
fixed = dt.datetime(2026, 10, 25, 12, 0, 0, tzinfo=dt.timezone.utc)
geo = ["--countries", countries, "--marine", marine]
def run(argv):
    with mock.patch.object(cli, "_now", return_value=fixed), contextlib.redirect_stdout(io.StringIO()):
        assert cli.main(argv) == 0, argv
for year in (1900, 1987, 2020, 2025, 2026, 2027, 2100):
    d = os.path.join(out, f"nogeo-{year}"); run(["--year", str(year), "--no-geo", "--out", d])
    events, carry = cli.year_events(year)
    with open(os.path.join(out, f"events-{year}.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(map(repr, events + carry)) + "\n")
for year in (2025, 2026, 2027):
    run(["--year", str(year), "--out", os.path.join(out, f"geo-{year}")] + geo)
run(["--webpage", "--from-year", "2026", "--to-year", "2027", "--out", os.path.join(out, "page")] + geo)
print("snapshot written:", sum(len(f) for _, _, f in os.walk(out)), "files")
