"""Markdown output."""
from __future__ import annotations

import datetime as _dt
from collections import Counter
from typing import List

from .ephemeris import format_utc, jd_to_minute
from .events import TYPE_ORDER, Event


def publish_by(event: Event, lead_days: int) -> str:
    """The event's displayed UTC date minus the lead time, as YYYY-MM-DD."""
    day = jd_to_minute(event.jd).date() - _dt.timedelta(days=lead_days)
    return day.isoformat()


def render(year: int, events: List[Event], generated: _dt.datetime,
           lead_days: int, pyswisseph_version: str) -> str:
    """The whole Markdown document; events must already be sorted."""
    counts = Counter(e.kind for e in events)
    per_type = ", ".join(f"{kind} {counts[kind]}" for kind in TYPE_ORDER if counts[kind])
    summary = f"{len(events)} ({per_type})" if per_type else "0"
    lines = [
        f"# Astrological Event Calendar {year}",
        "",
        "## Metadata",
        f"- Generated: {format_utc(generated)}",
        f"- Ephemeris: Swiss Ephemeris (Moshier), pyswisseph {pyswisseph_version}",
        "- Zodiac: tropical · Positions: apparent geocentric · Times: UTC",
        f"- Events: {summary}",
        "",
        "## Events",
        "| UTC | Event | Position | Type | Publish by |",
        "|---|---|---|---|---|",
    ]
    for e in events:
        lines.append(f"| {format_utc(jd_to_minute(e.jd))} | {e.text} | {e.position} "
                     f"| {e.kind} | {publish_by(e, lead_days)} |")
    lines.append("")
    return "\n".join(lines)
