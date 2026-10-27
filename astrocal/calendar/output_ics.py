"""iCalendar output (RFC 5545): one event per table row, with a reminder.

The file is byte-for-byte deterministic: UIDs are derived from the event,
and DTSTAMP is fixed to 1 January of the calendar year.
"""
from __future__ import annotations

import hashlib
from typing import Iterable, List

from ..core.timeutil import jd_to_minute
from .events import Event
from .output_md import eclipse_details

CRLF = "\r\n"
MAX_OCTETS = 75  # per physical line, excluding CRLF


def escape_text(value: str) -> str:
    """A TEXT value: backslash, semicolon, comma and newline escaped; other
    control characters (CR, tabs and the like) dropped."""
    value = "".join(ch for ch in value if ch == "\n" or ord(ch) >= 32 and ord(ch) != 127)
    return (value.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def fold(line: str) -> str:
    """Fold a content line into physical lines of at most 75 octets. Each
    continuation starts with a space, and a UTF-8 character is never split."""
    data = line.encode("utf-8")
    parts = []
    limit = MAX_OCTETS
    while len(data) > limit:
        cut = limit
        while (data[cut] & 0xC0) == 0x80:  # continuation byte: step back
            cut -= 1
        parts.append(data[:cut])
        data = data[cut:]
        limit = MAX_OCTETS - 1             # the leading space takes one octet
    parts.append(data)
    return (CRLF + " ").join(p.decode("utf-8") for p in parts)


def uid(e: Event) -> str:
    """Stable identifier: a new run updates an imported event instead of
    duplicating it. Built from type, bodies, aspect or target and minute,
    not from the display text, so a changed pass label keeps the UID."""
    minute = jd_to_minute(e.jd).strftime("%Y-%m-%dT%H:%MZ")
    key = f"{e.kind}|{','.join(e.bodies)}|{e.detail}|{minute}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + "@astro-calendar.local"


def description(e: Event) -> str:
    """Position, and for eclipses also times, countries and seas."""
    if e.eclipse is not None:
        return "\n".join(eclipse_details(e))
    return e.position


def render(year: int, events: Iterable[Event], lead_days: int) -> str:
    events = list(events)
    uids = [uid(e) for e in events]
    if len(set(uids)) != len(uids):
        raise ValueError("duplicate iCalendar UIDs")
    lines: List[str] = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//astro-calendar//{year}//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    for e, event_uid in zip(events, uids):
        summary = escape_text(e.text)
        lines += [
            "BEGIN:VEVENT",
            f"UID:{event_uid}",
            f"DTSTAMP:{year}0101T000000Z",
            f"DTSTART:{jd_to_minute(e.jd).strftime('%Y%m%dT%H%M00Z')}",
            f"SUMMARY:{summary}",
            f"DESCRIPTION:{escape_text(description(e))}",
            f"CATEGORIES:{escape_text(e.kind)}",
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            f"TRIGGER:-P{lead_days}D",
            f"DESCRIPTION:Publish: {summary}",
            "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "".join(fold(line) + CRLF for line in lines)
