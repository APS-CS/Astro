"""Markdown output.

Layout (section 12): metadata, the Events table, Eclipses, the carry-over
table "Early {year+1}", and Notes. The HTML page embeds the same pieces, so
its copied text matches this file.
"""
from __future__ import annotations

import datetime as _dt
from collections import Counter
from typing import List, Sequence

from ..core.timeutil import format_utc, jd_to_minute
from .events import TYPE_ORDER, Event, within_lead

COLUMNS = ("UTC", "Event", "Position", "Type", "Publish by")
NO_CARRY_OVER = "No events."

# Notes, each printed once, in the order of the specification. The first,
# second and the last two only apply when geodata is used.
NOTE_DAGGER = ("† Names and boundaries follow Natural Earth, which draws de facto "
               "boundaries as a stated policy. Inclusion does not imply a position on "
               "sovereignty.")
NOTE_CENTRAL_LINE = ("Countries are determined from the central line only. The path of "
                     "totality is typically 100–300 km wide, so countries reached only by "
                     "the edge of the path are not listed, and territories narrower than "
                     "about 5 km along the line may be missed.")
NOTE_UT = ("Times are Universal Time rounded to the minute; UT and UTC differ by less "
           "than one second, which is negligible at that resolution.")
NOTE_MOSHIER = ("Positions come from the Moshier ephemeris built into Swiss Ephemeris, "
                "accurate to about one arcsecond for modern dates.")
NOTE_STATIONS = ("Station times are exact for this ephemeris, but different ephemerides "
                 "can differ by minutes for the stations of the outer planets.")
NOTE_LATITUDE = ("Lunar eclipse visibility ignores the difference between geodetic and "
                 "geocentric latitude (at most about 0.2°).")
NOTE_BOUNDARIES = "Country boundaries are accurate to about 1 km."


def publish_by(event: Event, lead_days: int) -> str:
    """The event's displayed UTC date minus the lead time, as YYYY-MM-DD."""
    day = jd_to_minute(event.jd).date() - _dt.timedelta(days=lead_days)
    return day.isoformat()


def table_row(cells: Sequence[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def event_row(e: Event, lead_days: int) -> str:
    return table_row((format_utc(jd_to_minute(e.jd)), e.text, e.position, e.kind,
                      publish_by(e, lead_days)))


def table_header() -> List[str]:
    return [table_row(COLUMNS), "|" + "---|" * len(COLUMNS)]


def header_lines(year: int, events: List[Event], generated: _dt.datetime,
                 pyswisseph_version: str, sources: Sequence[str] = ()) -> List[str]:
    """Title, metadata and table header: everything independent of the lead time.

    sources are the data-file lines, e.g. "Countries data: …".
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
        *table_header(),
    ]


def _clock(jd: float) -> str:
    return jd_to_minute(jd).strftime("%H:%M")


def eclipse_details(e: Event) -> List[str]:
    """'Key: value' lines describing one eclipse (also the iCalendar description)."""
    info = e.eclipse
    lines = [f"Position: {info.position} ({'Sun' if info.solar else 'Moon'})"]
    if info.totality:
        start, end = info.totality
        minutes = int((end - start) * 1440.0 + 0.5)  # duration to the nearest minute
        lines.append(f"Totality: {_clock(start)}–{_clock(end)} UTC ({minutes} min)")
    if info.central_line:
        start, end = info.central_line
        lines.append(f"Central line: {_clock(start)}–{_clock(end)} UTC")
    if info.non_central and info.maximum_near is not None:
        lines.append(f"Non-central total eclipse; maximum near {info.maximum_near}")
    elif info.non_central:
        kind = e.text.split()[0].lower()  # "total", "annular" or "hybrid"
        lines.append(f"Non-central {kind} eclipse: the central line misses the Earth")
    if info.path is not None:
        lines.append(f"Path: {' → '.join(info.path) or 'none'}")
        lines.append(f"Countries: {', '.join(t for _, t in info.path_countries) or 'none'}")
        lines.append(f"Seas: {', '.join(info.path_seas) or 'none'}")
    if info.visible_from is not None:
        names = ", ".join(text for _, text in info.visible_from) or "no country"
        lines.append(f"Totality visible from: {names}")
    return lines


def eclipse_lines(events: List[Event]) -> List[str]:
    """The Eclipses section after the table (independent of the lead time)."""
    found = [e for e in events if e.eclipse is not None]
    if not found:
        return []
    lines = ["", "## Eclipses"]
    for e in found:
        lines += ["", f"### {e.text} — {format_utc(jd_to_minute(e.jd))}",
                  *(f"- {line}" for line in eclipse_details(e))]
    return lines


def carry_heading(year: int) -> List[str]:
    return ["", f"## Early {year + 1} (publish within {year})"]


def carry_lines(year: int, carry: Sequence[Event], lead_days: int) -> List[str]:
    """Events early next year whose publish-by date falls within this year:
    those before 1 January next year, 00:00 UTC, plus the lead days."""
    rows = [event_row(e, lead_days) for e in within_lead(list(carry), year, lead_days)]
    if not rows:
        return carry_heading(year) + ["", NO_CARRY_OVER]
    return carry_heading(year) + table_header() + rows


def notes_lines(geo_used: bool) -> List[str]:
    """All notes that apply, each once."""
    notes = [NOTE_UT, NOTE_MOSHIER, NOTE_STATIONS]
    if geo_used:
        notes = [NOTE_DAGGER, NOTE_CENTRAL_LINE, *notes, NOTE_LATITUDE, NOTE_BOUNDARIES]
    return ["", "## Notes", *(f"- {note}" for note in notes)]


def render(year: int, events: List[Event], generated: _dt.datetime,
           lead_days: int, pyswisseph_version: str, sources: Sequence[str] = (),
           carry: Sequence[Event] = (), geo_used: bool = False) -> str:
    """The whole Markdown document; events and carry must already be sorted."""
    lines = header_lines(year, events, generated, pyswisseph_version, sources)
    lines += [event_row(e, lead_days) for e in events]
    lines += eclipse_lines(events)
    lines += carry_lines(year, carry, lead_days)
    lines += notes_lines(geo_used)
    return "\n".join(lines) + "\n"
