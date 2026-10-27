"""Command line entry point.

    python -m astrocal --year 2027 --countries C --marine M --out output/
        one year as a Markdown file
    python -m astrocal --webpage --countries C --marine M --out output/
        every year as one HTML page
    (--no-geo instead of --countries and --marine skips all geodata)

Exit codes: 0 success; 1 input error (arguments, data files, output files);
2 a structural self-check failed; 3 ephemeris or internal error. With 2 and
3 no file is written and the reason goes to standard error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import re
import sys
import traceback
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from ..core.datafiles import DataFileError
from ..core.ephemeris import EphemerisError, SwissEphError, pyswisseph_version
from . import checks, eclipse_geo, geo, output_html, output_ics, output_md
from . import events as ev

EXIT_OK = 0
EXIT_INPUT = 1
EXIT_SELF_CHECK = 2
EXIT_INTERNAL = 3

# Years covered by the wide verification runs; widen only after re-running them.
MIN_YEAR, MAX_YEAR = 1900, 2100


class _Parser(argparse.ArgumentParser):
    """argparse exits with 2 on bad arguments; 2 is reserved for self-checks."""

    def error(self, message: str):
        self.print_usage(sys.stderr)
        self.exit(EXIT_INPUT, f"{self.prog}: error: {message}\n")


def parse_args(argv: Optional[List[str]]) -> argparse.Namespace:
    p = _Parser(prog="astrocal", description="Astrological event calendar")
    p.add_argument("--year", type=int, help="calendar year, written as Markdown")
    p.add_argument("--webpage", action="store_true",
                   help="write one self-contained HTML page with many years")
    p.add_argument("--from-year", type=int, help=f"first year on the page (default {MIN_YEAR})")
    p.add_argument("--to-year", type=int, help=f"last year on the page (default {MAX_YEAR})")
    p.add_argument("--countries", help="Natural Earth countries GeoJSON")
    p.add_argument("--marine", help="Natural Earth marine polygons GeoJSON")
    p.add_argument("--countries-sha256", help="expected SHA-256 of --countries")
    p.add_argument("--marine-sha256", help="expected SHA-256 of --marine")
    p.add_argument("--no-geo", action="store_true", help="skip all geodata")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--lead-days", type=int, default=7)
    args = p.parse_args(argv)
    geo_options = (args.countries, args.marine, args.countries_sha256, args.marine_sha256)
    if args.no_geo and any(v is not None for v in geo_options):
        p.error("--no-geo cannot be combined with --countries, --marine or checksums")
    if not args.no_geo and (args.countries is None or args.marine is None):
        p.error("give --countries and --marine, or --no-geo")
    for name, value in (("--countries-sha256", args.countries_sha256),
                        ("--marine-sha256", args.marine_sha256)):
        if value is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", value):
            p.error(f"{name} must be 64 hexadecimal characters")
    # Range checks: out-of-range values would crash deep inside datetime or
    # pyswisseph, and an unbounded lead time would also be a resource risk.
    if args.webpage == (args.year is not None):
        p.error("give either --year or --webpage")
    if args.webpage:
        args.from_year = MIN_YEAR if args.from_year is None else args.from_year
        args.to_year = MAX_YEAR if args.to_year is None else args.to_year
        if not MIN_YEAR <= args.from_year <= args.to_year <= MAX_YEAR:
            p.error(f"need {MIN_YEAR} <= --from-year <= --to-year <= {MAX_YEAR}")
    elif args.from_year is not None or args.to_year is not None:
        p.error("--from-year and --to-year only apply to --webpage")
    elif not MIN_YEAR <= args.year <= MAX_YEAR:
        p.error(f"--year must be between {MIN_YEAR} and {MAX_YEAR}")
    if not 0 <= args.lead_days <= ev.MAX_LEAD_DAYS:
        p.error(f"--lead-days must be between 0 and {ev.MAX_LEAD_DAYS}")
    return args


def _now() -> _dt.datetime:
    """Current UTC time to the second (separate so tests can fix it)."""
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0)


def year_events(year: int, geodata: Optional[geo.GeoData] = None
                ) -> Tuple[List[ev.Event], List[ev.Event]]:
    """The calendar year's events and the carry-over events of early next
    year, computed over the year's whole search window. With geodata, the
    year's eclipses get their countries, paths and seas.

    The self-checks run on the whole window: structural problems raise
    checks.SelfCheckError, implausible counts are printed as warnings.
    """
    grid = ev.build_grid(year)
    window = ev.all_events(grid, year)
    checks.structural(grid, window)
    for warning in checks.plausibility(year, window):
        print(f"astrocal: warning: {warning}", file=sys.stderr)
    events = ev.in_year(window, year)
    if geodata:
        events = eclipse_geo.add_geography(events, geodata)
    return events, ev.carry_over(window, year)


def _write_new(out: Path, files: Sequence[Tuple[str, str, str]]) -> int:
    """Write (name, text, newline) files into out, never over an existing file.

    Either all files are written or none: if one fails, the ones already
    written by this call are removed again. Returns the exit code.
    """
    try:
        out.mkdir(parents=True, exist_ok=True)
    except OSError as exc:  # includes --out naming an existing file
        print(f"astrocal: cannot create output directory: {exc}", file=sys.stderr)
        return EXIT_INPUT
    written: List[Path] = []
    for name, text, newline in files:
        path = out / name
        # Mode "x" fails atomically if the name exists: no check-then-write race.
        try:
            with open(path, "x", encoding="utf-8", newline=newline) as fh:
                written.append(path)
                fh.write(text)
        except OSError as exc:
            reason = "refusing to overwrite" if isinstance(exc, FileExistsError) else "cannot write"
            print(f"astrocal: {reason} {path}: {exc.strerror or exc}", file=sys.stderr)
            for done in written:
                done.unlink(missing_ok=True)
            return EXIT_INPUT
    for path in written:
        print(path)
    return EXIT_OK


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    generated = _now()
    stamp = generated.strftime("%Y%m%dT%H%M%SZ")
    version = pyswisseph_version()

    # Data files are read and their checksums checked before anything is computed.
    try:
        geodata = None if args.no_geo else geo.load(
            args.countries, args.marine, args.countries_sha256, args.marine_sha256)
    except DataFileError as exc:  # includes geo.GeoDataError
        print(f"astrocal: {exc}", file=sys.stderr)
        return EXIT_INPUT
    sources = geodata.source_lines() if geodata else geo.NO_GEO_LINES

    # Everything below computes first and writes last, so any failure here
    # leaves no file behind.
    try:
        return _run(args, geodata, sources, generated, stamp, version)
    except checks.SelfCheckError as exc:
        print("astrocal: self-check failed, no files written:", file=sys.stderr)
        for problem in exc.problems:
            print(f"  {problem}", file=sys.stderr)
        return EXIT_SELF_CHECK
    except (EphemerisError, ev.SearchLimitError, SwissEphError) as exc:
        print(f"astrocal: ephemeris error, no files written: {exc}", file=sys.stderr)
        return EXIT_INTERNAL
    except Exception:  # an unexpected bug: show where, for diagnosis
        traceback.print_exc()
        print("astrocal: internal error, no files written", file=sys.stderr)
        return EXIT_INTERNAL


def _run(args, geodata, sources, generated, stamp, version) -> int:
    if args.webpage:
        # Every year is computed exactly as for its own Markdown file, so the
        # page and the files always agree. Progress goes to standard error.
        first, last = args.from_year, args.to_year
        years = {}
        for n, year in enumerate(range(first, last + 1), 1):
            print(f"\rComputing {year} ({n}/{last - first + 1})", end="",
                  file=sys.stderr, flush=True)
            years[year] = year_events(year, geodata)
        print(file=sys.stderr)
        page = output_html.render_page(years, generated, version, args.lead_days,
                                       ev.MAX_LEAD_DAYS, sources, geodata is not None)
        return _write_new(args.out, [(f"astro-calendar-{first}-{last}_{stamp}.html", page, "\n")])

    # One year: the Markdown file and the iCalendar file, written as a pair.
    events, carry = year_events(args.year, geodata)
    text = output_md.render(args.year, events, generated, args.lead_days, version,
                            sources, carry, geodata is not None)
    calendar = output_ics.render(args.year, events + ev.within_lead(carry, args.year, args.lead_days),
                                 args.lead_days)
    base = f"astro-calendar-{args.year}_{stamp}"
    return _write_new(args.out, [(f"{base}.md", text, "\n"),
                                 (f"{base}.ics", calendar, "")])  # "" keeps the CRLFs


if __name__ == "__main__":
    sys.exit(main())
