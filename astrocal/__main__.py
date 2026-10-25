"""Command line entry point: python -m astrocal --year 2027 --out output/"""
from __future__ import annotations

import argparse
import datetime as _dt
import sys
from pathlib import Path
from typing import List, Optional

from . import events as ev
from . import output_md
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
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--lead-days", type=int, default=7)
    args = p.parse_args(argv)
    # Range checks: out-of-range values would crash deep inside datetime or
    # pyswisseph, and an unbounded lead time would also be a resource risk.
    if not MIN_YEAR <= args.year <= MAX_YEAR:
        p.error(f"--year must be between {MIN_YEAR} and {MAX_YEAR}")
    if not 0 <= args.lead_days <= ev.MAX_LEAD_DAYS:
        p.error(f"--lead-days must be between 0 and {ev.MAX_LEAD_DAYS}")
    return args


def _now() -> _dt.datetime:
    """Current UTC time to the second (separate so tests can fix it)."""
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    generated = _now()

    # Compute everything in the search window, then keep the calendar year.
    grid = ev.build_grid(args.year)
    year_events = ev.in_year(ev.all_events(grid, args.year), args.year)
    text = output_md.render(args.year, year_events, generated, args.lead_days,
                            pyswisseph_version())

    # Write only into --out, and never over an existing file: mode "x" fails
    # atomically if the name exists, so there is no check-then-write race.
    stamp = generated.strftime("%Y%m%dT%H%M%SZ")
    path = args.out / f"astro-calendar-{args.year}_{stamp}.md"
    try:
        args.out.mkdir(parents=True, exist_ok=True)
    except OSError as exc:  # includes --out naming an existing file
        print(f"astrocal: cannot create output directory: {exc}", file=sys.stderr)
        return EXIT_INPUT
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


if __name__ == "__main__":
    sys.exit(main())
