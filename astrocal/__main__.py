"""Command line entry point.

    python -m astrocal --year 2027 --out output/    one year as a Markdown file
    python -m astrocal --webpage --out output/      every year as one HTML page
"""
from __future__ import annotations

import argparse
import datetime as _dt
import sys
from pathlib import Path
from typing import List, Optional

from . import events as ev
from . import output_html, output_md
from .ephemeris import pyswisseph_version

EXIT_OK = 0
EXIT_INPUT = 1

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
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--lead-days", type=int, default=7)
    args = p.parse_args(argv)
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


def year_events(year: int) -> List[ev.Event]:
    """The calendar year's events, computed over the year's whole search window."""
    return ev.in_year(ev.all_events(ev.build_grid(year), year), year)


def _write_new(out: Path, name: str, text: str) -> int:
    """Write text to out/name, never over an existing file; return the exit code."""
    path = out / name
    try:
        out.mkdir(parents=True, exist_ok=True)
    except OSError as exc:  # includes --out naming an existing file
        print(f"astrocal: cannot create output directory: {exc}", file=sys.stderr)
        return EXIT_INPUT
    # Mode "x" fails atomically if the name exists: no check-then-write race.
    try:
        with open(path, "x", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    except FileExistsError:
        print(f"astrocal: refusing to overwrite {path}", file=sys.stderr)
        return EXIT_INPUT
    except OSError as exc:
        print(f"astrocal: cannot write output: {exc}", file=sys.stderr)
        return EXIT_INPUT
    print(path)
    return EXIT_OK


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    generated = _now()
    stamp = generated.strftime("%Y%m%dT%H%M%SZ")
    version = pyswisseph_version()

    if args.webpage:
        # Every year is computed exactly as for its own Markdown file, so the
        # page and the files always agree. Progress goes to standard error.
        first, last = args.from_year, args.to_year
        years = {}
        for n, year in enumerate(range(first, last + 1), 1):
            print(f"\rComputing {year} ({n}/{last - first + 1})", end="",
                  file=sys.stderr, flush=True)
            years[year] = year_events(year)
        print(file=sys.stderr)
        page = output_html.render_page(years, generated, version, args.lead_days,
                                       ev.MAX_LEAD_DAYS)
        return _write_new(args.out, f"astro-calendar-{first}-{last}_{stamp}.html", page)

    text = output_md.render(args.year, year_events(args.year), generated,
                            args.lead_days, version)
    return _write_new(args.out, f"astro-calendar-{args.year}_{stamp}.md", text)


if __name__ == "__main__":
    sys.exit(main())
