"""What the server's endpoints compute, without any HTTP (section 12.4, 12.6).

Every input is validated here; InputError carries a message in plain
English that the page can show as it is.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from ..core import timezones
from ..core.angles import format_angle, sign_and_degree, truncate_dms
from . import APP_NAME, aspects, asteroids, chart, export, factsheet, rules
from .places import Places

FIRST_DATE, LAST_DATE = _dt.date(1900, 1, 1), _dt.date(2099, 12, 31)
MAX_ALIAS = 60
# re.ASCII: without it \d also matches other scripts' digits, such as "١٩٧٠".
_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})", re.ASCII)
_TIME = re.compile(r"(\d{2}):(\d{2})", re.ASCII)
RESOLVE_FIELDS = frozenset({"date", "time", "geonameid", "fold"})
CHART_FIELDS = RESOLVE_FIELDS | {"alias"}

UT_NOTE = ("Times are converted to UTC. The ephemeris uses UT, which differs from "
           "UTC by less than a second; this does not matter at minute resolution.")
PLACE_NOTE = "Place data: GeoNames (geonames.org), licensed under CC BY 4.0."


class InputError(ValueError):
    """Invalid input; the message is meant for the user."""


@dataclass(frozen=True)
class Provenance:
    """What every result and export states about its sources."""
    app_version: str
    pyswisseph_version: str
    checksums: Dict[str, str]   # relative path -> SHA-256, from checksums.sha256
    checksum_list_sha256: str


def parse_json(raw: bytes) -> dict:
    """A JSON object from a request body; NaN, Infinity and duplicate keys rejected."""
    def no_constants(token):
        raise InputError("The request could not be read.")

    def no_duplicates(pairs):
        keys = [k for k, _ in pairs]
        if len(keys) != len(set(keys)):
            raise InputError("The request could not be read.")
        return dict(pairs)

    try:
        value = json.loads(raw.decode("utf-8"), parse_constant=no_constants,
                           object_pairs_hook=no_duplicates)
    except InputError:
        raise
    except (ValueError, RecursionError):  # RecursionError: about 1 000 nested arrays fit in 4 kB
        raise InputError("The request could not be read.") from None
    if not isinstance(value, dict):
        raise InputError("The request could not be read.")
    return value


def _date(value) -> _dt.date:
    m = _DATE.fullmatch(value) if isinstance(value, str) else None
    try:
        day = _dt.date(*map(int, m.groups())) if m else None
    except ValueError:
        day = None
    if day is None:
        raise InputError("Please enter a valid date.")
    if not FIRST_DATE <= day <= LAST_DATE:
        raise InputError("The date must be between 1900-01-01 and 2099-12-31.")
    return day


def _time(value) -> _dt.time:
    m = _TIME.fullmatch(value) if isinstance(value, str) else None
    try:
        if m:
            return _dt.time(*map(int, m.groups()))
    except ValueError:
        pass
    raise InputError("Please enter the time of birth as hours and minutes.")


def _alias(value) -> str:
    if value is None or value == "":
        return ""
    if not isinstance(value, str) or len(value) > MAX_ALIAS:
        raise InputError(f"The alias can be at most {MAX_ALIAS} characters.")
    # Every "other" character: control, format, surrogate, private use and
    # unassigned (the noncharacters U+FFFE and U+FFFF among them). Also the
    # line and paragraph separators (U+2028, U+2029), which would break
    # lines in the text export.
    if any(unicodedata.category(ch)[0] == "C" or unicodedata.category(ch) in ("Zl", "Zp")
           for ch in value):
        raise InputError("The alias contains characters that are not allowed.")
    return value


def _place(value, places: Places):
    place = places.place(value) if isinstance(value, int) and not isinstance(value, bool) else None
    if place is None:
        raise InputError("Please choose a place from the suggestions.")
    return place


def _check_fields(body: dict, allowed) -> None:
    if not set(body) <= allowed:
        raise InputError("The request could not be read.")


COORDINATE_MARGIN = 1e-9  # degrees


def coordinates(lat: float, lon: float) -> str:
    """'59°19′46″ N, 18°04′07″ E' (truncated).

    COORDINATE_MARGIN is added before truncating, so that an exact input
    such as 18 + 4/60, stored as 18.0666…66 in binary, shows as 18°04′00″
    rather than 18°03′59″. It is far below an arcsecond (2.8e-4°), so it
    never rounds a real value."""
    def part(value, positive, negative):
        d, m, s = truncate_dms(abs(value) + COORDINATE_MARGIN)
        return f"{d}°{m:02d}′{s:02d}″ {positive if value >= 0 else negative}"
    return f"{part(lat, 'N', 'S')}, {part(lon, 'E', 'W')}"


def _option_label(r: timezones.Resolution, before: bool) -> str:
    """'02:30 CEST (UTC+2), before the change'."""
    return (f"{r.local:%H:%M} {r.abbreviation} ({timezones.format_offset(r.offset)}), "
            f"{'before' if before else 'after'} the change")


def _reading(body: dict, places: Places):
    """The place and the one UTC reading the input stands for, or the
    alternatives when the local time occurred twice."""
    day, time, place = _date(body.get("date")), _time(body.get("time")), _place(body.get("geonameid"), places)
    try:
        readings = timezones.resolve(_dt.datetime.combine(day, time), place.timezone)
    except timezones.NonexistentTime:
        raise InputError(f"{time:%H:%M} did not exist on {day} in {place.timezone}: the clocks "
                         "were moved forward. Please check the time of birth.") from None
    except timezones.TimeZoneError:  # missing, unknown or changed zone file
        raise InputError(f"The time zone data for {place.timezone} could not be used. Please "
                         "restart AstroNatal; if this happens again, unpack the original "
                         "folder again.") from None
    fold = body.get("fold")
    # Exactly the integers 0 or 1: JSON 1.0 and true compare equal to 1 in Python.
    if fold is not None and (type(fold) is not int or fold not in (0, 1) or len(readings) == 1):
        raise InputError("The request could not be read.")
    if len(readings) == 2 and fold is None:
        return place, None, [{"fold": i, "label": _option_label(r, i == 0)} for i, r in enumerate(readings)]
    return place, readings[fold or 0], None


def summary(place, reading: timezones.Resolution, system: str) -> Dict[str, object]:
    return {
        "local": f"{reading.local:%Y-%m-%d %H:%M}",
        "abbreviation": reading.abbreviation,
        "offset": timezones.format_offset(reading.offset),
        "dst": reading.dst,
        "utc": f"{reading.utc:%Y-%m-%d %H:%M} UTC",
        "place": place.label,
        "timezone": place.timezone,
        "coordinates": coordinates(place.lat, place.lon),
        "house_system": system,
    }


def local_label(utc: _dt.datetime, zone: _dt.tzinfo) -> str:
    """'23.45 CET': a moment as local time in a zone, with that moment's own
    abbreviation (so a change to or from summer time is written right)."""
    local = utc.astimezone(zone)
    return f"{local:%H.%M} {local.tzname() or ''}".rstrip()


def shifted_charts(utc: _dt.datetime, lat: float, lon: float,
                   zone: _dt.tzinfo) -> List[factsheet.Shifted]:
    """The fact sheet's R19: the chart for the same place at UTC − and + the
    shift, computed as the chart itself."""
    out = []
    for minutes in (-rules.TIME_SHIFT_MINUTES, rules.TIME_SHIFT_MINUTES):
        moment = utc + _dt.timedelta(minutes=minutes)
        out.append(factsheet.Shifted(minutes, local_label(moment, zone),
                                     chart.compute(moment, lat, lon)))
    return out


def resolve(body: dict, places: Places) -> Dict[str, object]:
    """POST api/resolve: the summary to confirm, or the two readings to choose from."""
    _check_fields(body, RESOLVE_FIELDS)
    place, reading, options = _reading(body, places)
    if options:
        return {"status": "ambiguous", "options": options}
    return {"status": "ok",
            "summary": summary(place, reading, chart.house_system(reading.utc, place.lat, place.lon))}


def compute(body: dict, places: Places, provenance: Provenance,
            today: Optional[_dt.date] = None,
            asteroid_list: Sequence[asteroids.Entry] = ()) -> Dict[str, object]:
    """POST api/chart: the whole result, including both exports ready to download.

    asteroid_list is data/asteroids.csv as checked at start; only files in
    the checksum list are opened."""
    _check_fields(body, CHART_FIELDS)
    alias = _alias(body.get("alias"))
    place, reading, options = _reading(body, places)
    if options:
        return {"status": "ambiguous", "options": options}
    c = chart.compute(reading.utc, place.lat, place.lon)
    asteroid_rows = asteroids.compute(asteroid_list, c.jd, c.cusps, provenance.checksums)
    result = {
        "status": "ok",
        "alias": alias,
        "summary": summary(place, reading, c.house_system),
        "positions": [position_row(p) for p in c.rows],
        "houses": house_rows(c),
        "moon_phase": {"angle": format_angle(c.moon_phase), "name": c.phase_name},
        "aspects": aspect_rows(aspects.compute(c)),
        "asteroids": asteroid_groups(asteroid_rows),
        "notes": notes(c),
        "provenance": {"app_version": provenance.app_version,
                       "pyswisseph_version": provenance.pyswisseph_version},
    }
    today = today or _dt.date.today()
    header = factsheet.Header.from_summary(alias, result["summary"],
                                           f"{APP_NAME} {provenance.app_version}")
    result["export"] = {
        "html": export.render_html(result, provenance),
        "text": export.render_text(c, alias, asteroid_rows if asteroid_list else None),
        "html_name": export.filename(alias, today, "html"),
        "text_name": export.filename(alias, today, "txt"),
        # The fact sheet (docs/natal-faktaark.md): shown in its tab and downloaded as is.
        "markdown": factsheet.render(c, asteroid_rows, header,
                                     shifted_charts(reading.utc, place.lat, place.lon,
                                                    reading.local.tzinfo)),
        "markdown_name": export.filename(alias, today, "md"),
    }
    return result


def position_row(p: chart.Point) -> Dict[str, object]:
    return {"body": p.name, "sign": p.sign, "degree": p.degree, "longitude": f"{p.lon:.4f}",
            "house": p.house, "retrograde": p.retrograde, "speed": p.speed_text}


def aspect_rows(found: aspects.Aspects) -> Dict[str, List[Dict[str, object]]]:
    def row(r: aspects.AspectRow):
        return {"a": r.a_name, "aspect": r.aspect.noun, "b": r.b_name, "orb": r.orb_text(),
                "applying": r.applying}
    return {"planet": [row(r) for r in found.planet], "other": [row(r) for r in found.other]}


def asteroid_groups(rows: List[asteroids.Row]) -> List[Dict[str, object]]:
    return [{"group": number, "name": name,
             "rows": [{"name": r.entry.name, "sign": r.sign, "degree": r.degree,
                       "retrograde": r.retrograde, "house": r.house, "status": r.status,
                       "status_text": r.text} for r in group_rows]}
            for number, name, group_rows in asteroids.groups(rows)]


ANGLE_OF_HOUSE = {1: "ASC", 4: "IC", 7: "DSC", 10: "MC"}


def house_rows(c: chart.Chart) -> List[Dict[str, object]]:
    rows = []
    for number, cusp in enumerate(c.cusps, 1):
        sign, degree = sign_and_degree(cusp)
        rows.append({"house": number, "sign": sign, "degree": degree,
                     "angle": ANGLE_OF_HOUSE.get(number, "")})
    return rows


def notes(c: chart.Chart) -> List[str]:
    found = [c.note] if c.note else []
    return found + [UT_NOTE, PLACE_NOTE]
