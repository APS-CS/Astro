"""Downloads (natal specification, section 14), rendered here in Python.

The page only wraps the finished text in a Blob; the server writes nothing.
"""
from __future__ import annotations

import datetime as _dt
import html
import unicodedata
from typing import Dict

from ..core.angles import format_angle, sign_and_degree
from . import APP_NAME
from .chart import Chart

# --- file names (section 14.3) ----------------------------------------------

MAX_NAME_ALIAS = 40
# Swedish letters first, then the same extra letters as the place search
# (section 8.2), here keeping upper and lower case.
_NAME_FOLD = str.maketrans({
    "å": "a", "ä": "a", "ö": "o", "Å": "A", "Ä": "A", "Ö": "O",
    "ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "ß": "ss",
    "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "þ": "th", "Þ": "TH",
})
_NAME_KEEP = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")


def name_part(alias: str) -> str:
    """The alias as it appears in a file name: 'Anna & Örjan' -> 'Anna__Orjan'."""
    text = unicodedata.normalize("NFKD", alias.translate(_NAME_FOLD))
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).translate(_NAME_FOLD)
    text = text.replace(" ", "_")
    return "".join(ch for ch in text if ch in _NAME_KEEP)[:MAX_NAME_ALIAS]


def filename(alias: str, day: _dt.date, extension: str) -> str:
    """natal_<alias>_<YYYYMMDD>.<extension>, or natal_<YYYYMMDD>.<extension>."""
    part = name_part(alias)
    return f"natal_{part + '_' if part else ''}{day:%Y%m%d}.{extension}"


# --- text in astro-seek's format (section 14.2) ------------------------------

ASTROSEEK_NAMES = {"Node (M)": "North Node", "Node (T)": "North Node (True)",
                   "Lilith (M)": "Lilith", "Lilith (T)": "Lilith (True)"}
NO_SPEED_LINE = frozenset({"Fortune", "Vertex"})  # astro-seek lists no speed for them
MINUTE, SECOND = "’", "’’"   # astro-seek's marks (U+2019)
NEWLINE = "\r\n"             # as in astro-seek's export, so files compare directly


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def render_text(c: Chart, alias: str) -> str:
    lines = [f"Alias: {alias}"] if alias else []
    lines.append("Planet positions:")
    for p in c.rows:
        sign, degree = sign_and_degree(p.lon, MINUTE)
        retro = ", Retrograde" if p.retrograde else ""
        lines.append(f"{ASTROSEEK_NAMES.get(p.name, p.name)} in {sign} {degree}{retro}, "
                     f"in {ordinal(p.house)} House")
    for name in ("ASC", "MC"):
        sign, degree = sign_and_degree(c.angles[name].lon, MINUTE)
        lines.append(f"{name} in {sign} {degree}")
    lines += ["", "House positions:"]
    for number, cusp in enumerate(c.cusps, 1):
        sign, degree = sign_and_degree(cusp, MINUTE)
        lines.append(f"{ordinal(number)} House in {sign} {degree}")
    lines += ["", "Planet speed:"]
    for p in c.rows:
        if p.name not in NO_SPEED_LINE:
            speed = format_angle(p.speed, seconds=True, minute_mark=MINUTE,
                                 second_mark=SECOND, minus="-")
            lines.append(f"{ASTROSEEK_NAMES.get(p.name, p.name)}: {speed}")
    if c.note:
        lines += ["", c.note]
    return NEWLINE.join(lines) + NEWLINE


# --- stand-alone HTML (section 14.1) ------------------------------------------

STYLE = """
body { font: 15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; color: #1d1d1f;
       background: #fff; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; }
h1 { font-size: 1.6rem; margin-bottom: .2rem; }
h2 { font-size: 1.15rem; margin-top: 2rem; border-bottom: 1px solid #ddd; padding-bottom: .2rem; }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; padding: .25rem .6rem .25rem 0; border-bottom: 1px solid #eee; }
th { font-weight: 600; }
td.num { font-variant-numeric: tabular-nums; }
.muted { color: #666; font-size: .9rem; }
code { font-size: .8rem; word-break: break-all; }
"""


def _e(value) -> str:
    return html.escape(str(value), quote=True)


def _table(head, rows) -> str:
    out = ["<table><thead><tr>", "".join(f"<th>{_e(h)}</th>" for h in head), "</tr></thead><tbody>"]
    for row in rows:
        out.append("<tr>" + "".join(f"<td>{_e(cell)}</td>" for cell in row) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)


# The file is opened from disk, where no server sends headers. Its own policy
# allows only the inline style: even if escaping ever failed, no script,
# image or form in it could run, load or send anything.
EXPORT_CSP = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"


def render_html(result: Dict[str, object], provenance) -> str:
    """The result as one HTML file: inline CSS, no script, every value escaped."""
    s = result["summary"]
    alias = result["alias"]
    title = f"Natal chart – {alias}" if alias else "Natal chart"
    summary_rows = [
        ("Alias", alias or "–"),
        ("Local time", f"{s['local']} {s['abbreviation']} ({s['offset']})"),
        ("Summer time", "yes" if s["dst"] else "no"),
        ("UTC", s["utc"]),
        ("Place", s["place"]),
        ("Time zone", s["timezone"]),
        ("Coordinates", s["coordinates"]),
        ("House system", s["house_system"]),
    ]
    positions = [(r["body"], r["sign"], r["degree"], r["longitude"], r["house"],
                  "R" if r["retrograde"] else "", r["speed"]) for r in result["positions"]]
    houses = [(r["house"], r["sign"], r["degree"], r["angle"]) for r in result["houses"]]
    phase = result["moon_phase"]
    sums = [(rel, digest) for rel, digest in sorted(provenance.checksums.items())
            if not rel.startswith("zoneinfo/")]
    zones = sum(rel.startswith("zoneinfo/") for rel in provenance.checksums)
    parts = [
        "<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
        f'<meta http-equiv="Content-Security-Policy" content="{EXPORT_CSP}">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{_e(title)}</title>", f"<style>{STYLE}</style>", "</head>", "<body>",
        f"<h1>{_e(title)}</h1>",
        f'<p class="muted">Generated by {_e(APP_NAME)} {_e(provenance.app_version)}.</p>',
        "<h2>Input and summary</h2>", _table(("", ""), summary_rows),
        "<h2>Positions</h2>",
        _table(("Body", "Sign", "Degree", "Longitude", "House", "R", "Speed per day"), positions),
        f"<p>Moon phase: {_e(phase['angle'])} ({_e(phase['name'])})</p>",
        "<h2>Houses</h2>", _table(("House", "Sign", "Degree", "Angle"), houses),
        "<h2>Notes</h2>", "<ul>" + "".join(f"<li>{_e(n)}</li>" for n in result["notes"]) + "</ul>",
        "<h2>Provenance</h2>",
        _table(("", ""), [
            ("App", f"{APP_NAME} {provenance.app_version}"),
            ("Ephemeris", f"Swiss Ephemeris via pyswisseph {provenance.pyswisseph_version} "
                          "(Moshier for planets, nodes and Lilith; seas_18.se1 for Chiron), "
                          "AGPL-3.0"),
            ("Places", "GeoNames, CC BY 4.0"),
            ("Time zones", f"own catalogue with pre-1970 history, {zones} files"),
            ("Checksum list", f"SHA-256 {provenance.checksum_list_sha256}"),
        ]),
        '<p class="muted">Data files (SHA-256):</p>',
        "<ul>" + "".join(f"<li>{_e(rel)}: <code>{_e(d)}</code></li>" for rel, d in sums) + "</ul>",
        "</body>", "</html>", "",
    ]
    return "\n".join(parts)
