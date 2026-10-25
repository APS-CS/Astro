"""Markdown output."""
from __future__ import annotations

import datetime as _dt
from collections import Counter
from typing import List, Sequence

from .ephemeris import format_utc, jd_to_minute
from .events import TYPE_ORDER, Event

COLUMNS = ("UTC", "Event", "Position", "Type", "Publish by")


def publish_by(event: Event, lead_days: int) -> str:
    """The event's displayed UTC date minus the lead time, as YYYY-MM-DD."""
    day = jd_to_minute(event.jd).date() - _dt.timedelta(days=lead_days)
    return day.isoformat()


def table_row(cells: Sequence[str]) -> str:
    return "| " + " | ".join(cells) + " |"


NOTES_GEO = [
    "† Names and boundaries follow Natural Earth, which draws de facto boundaries "
    "as a stated policy. Inclusion does not imply a position on sovereignty.",
    "Lunar eclipse visibility ignores the difference between geodetic and geocentric "
    "latitude (at most about 0.2°).",
    "Country boundaries are accurate to about 1 km.",
]


def header_lines(year: int, events: List[Event], generated: _dt.datetime,
                 pyswisseph_version: str, sources: Sequence[str] = ()) -> List[str]:
    """Title, metadata and table header: everything independent of the lead time.

    sources are the data-file lines, e.g. "Countries data: …". The HTML page
    embeds these lines, so its copied text matches this file.
    """
    counts = Counter(e.kind for e in events)
    per_type = ", ".join(f"{kind} {counts[kind]}" for kind in TYPE_ORDER if counts[kind])
    summary = f"{len(events)} ({per_type})" if per_type else "0"
    return [
        f"# Astrological Event Calendar {year}",
        "",
        "## Metadata",
        f"- Generated: {format_utc(generated)}",
        f"- Ephemeris: Swiss Ephemeris (Moshier), pyswisseph {pyswisseph_version}",
        "- Zodiac: tropical · Positions: apparent geocentric · Times: UTC",
        *(f"- {line}" for line in sources),
        f"- Events: {summary}",
        "",
        "## Events",
        table_row(COLUMNS),
        "|" + "---|" * len(COLUMNS),
    ]


def _clock(jd: float) -> str:
    return jd_to_minute(jd).strftime("%H:%M")


def eclipse_lines(events: List[Event]) -> List[str]:
    """The Eclipses section after the table (independent of the lead time).

    The HTML page embeds these lines, so its copied text matches this file.
    """
    found = [e for e in events if e.eclipse is not None]
    if not found:
        return []
    lines = ["", "## Eclipses"]
    for e in found:
        info = e.eclipse
        lines += ["", f"### {e.text} — {format_utc(jd_to_minute(e.jd))}",
                  f"- Position: {info.position} ({'Sun' if info.solar else 'Moon'})"]
        if info.totality:
            start, end = info.totality
            minutes = int((end - start) * 1440.0 + 0.5)  # duration to the nearest minute
            lines.append(f"- Totality: {_clock(start)}–{_clock(end)} UTC ({minutes} min)")
        if info.central_line:
            start, end = info.central_line
            lines.append(f"- Central line: {_clock(start)}–{_clock(end)} UTC")
        if info.non_central:
            kind = e.text.split()[0].lower()  # "total", "annular" or "hybrid"
            lines.append(f"- Non-central {kind} eclipse: the central line misses the Earth")
        if info.visible_from is not None:
            names = ", ".join(text for _, text in info.visible_from) or "no country"
            lines.append(f"- Totality visible from: {names}")
    return lines


def footer_lines(events: List[Event]) -> List[str]:
    """Everything after the table: the Eclipses section and, when countries
    are listed, the notes that explain them."""
    lines = eclipse_lines(events)
    if any(e.eclipse is not None and e.eclipse.visible_from is not None for e in events):
        lines += ["", "## Notes", *(f"- {note}" for note in NOTES_GEO)]
    return lines


def render(year: int, events: List[Event], generated: _dt.datetime,
           lead_days: int, pyswisseph_version: str, sources: Sequence[str] = ()) -> str:
    """The whole Markdown document; events must already be sorted."""
    lines = header_lines(year, events, generated, pyswisseph_version, sources)
    for e in events:
        lines.append(table_row((format_utc(jd_to_minute(e.jd)), e.text, e.position,
                                e.kind, publish_by(e, lead_days))))
    lines += footer_lines(events)
    return "\n".join(lines) + "\n"
