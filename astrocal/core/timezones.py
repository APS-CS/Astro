"""Local time to UTC with the program's own time zone catalogue.

Python's zoneinfo looks in its search path first and then falls back to the
PyPI package tzdata, which lacks Sweden's, Norway's and Denmark's history
before 1970 (they are aliases of Europe/Berlin there since tzdata 2022b).
use_catalogue() replaces the search path with one trusted folder before any
zone is loaded; the caller also checks that tzdata cannot be imported.

Given the catalogue's checksums, every zone is instead read from exactly
the bytes that were checked, at the moment it is first used, and only the
listed zone names exist.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import io
import os
import threading
import zoneinfo
from dataclasses import dataclass
from typing import Dict, List, Optional


class TimeZoneError(ValueError):
    """The zone is unknown or the local time cannot be converted."""


class NonexistentTime(TimeZoneError):
    """The local time falls in a gap, as when clocks go forward."""


_catalogue: Optional[str] = None
_checksums: Optional[Dict[str, str]] = None   # zone name -> SHA-256
_verified: Dict[str, zoneinfo.ZoneInfo] = {}
_lock = threading.Lock()


def use_catalogue(path: str, checksums: Optional[Dict[str, str]] = None) -> None:
    """Use only this folder as the time zone source.

    With checksums ({'Europe/Stockholm': sha256, ...}) each zone file is
    checked when it is read, and names not listed are unknown.
    """
    global _catalogue, _checksums
    path = os.path.abspath(path)
    if not os.path.isdir(path):
        raise TimeZoneError(f"time zone catalogue not found: {path}")
    with _lock:
        zoneinfo.reset_tzpath([path])
        zoneinfo.ZoneInfo.clear_cache()
        _catalogue, _checksums = path, (dict(checksums) if checksums is not None else None)
        _verified.clear()


def get_zone(name: str) -> zoneinfo.ZoneInfo:
    if _checksums is None:
        try:
            return zoneinfo.ZoneInfo(name)
        except (zoneinfo.ZoneInfoNotFoundError, ValueError):
            raise TimeZoneError(f"unknown time zone {name!r}") from None
    with _lock:
        zone = _verified.get(name)
        if zone is None:
            expected = _checksums.get(name)
            if expected is None:  # only listed names exist, so no path tricks
                raise TimeZoneError(f"unknown time zone {name!r}")
            try:
                with open(os.path.join(_catalogue, *name.split("/")), "rb") as fh:
                    raw = fh.read()
            except OSError:
                raise TimeZoneError(f"time zone file missing: {name}") from None
            if hashlib.sha256(raw).hexdigest() != expected:
                raise TimeZoneError(f"time zone file changed (checksum differs): {name}")
            zone = zoneinfo.ZoneInfo.from_file(io.BytesIO(raw), key=name)
            _verified[name] = zone
        return zone


@dataclass(frozen=True)
class Resolution:
    """One reading of a local time: the aware local time and its UTC."""
    local: _dt.datetime   # aware, with fold set
    utc: _dt.datetime

    @property
    def abbreviation(self) -> str:
        return self.local.tzname() or ""

    @property
    def offset(self) -> _dt.timedelta:
        return self.local.utcoffset()

    @property
    def dst(self) -> bool:
        return bool(self.local.dst())


def format_offset(offset: _dt.timedelta) -> str:
    """'UTC+2', 'UTC-3:30', 'UTC+0:20:08' (old local mean times have seconds)."""
    seconds = int(offset.total_seconds())
    sign = "-" if seconds < 0 else "+"
    hours, rest = divmod(abs(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    text = f"UTC{sign}{hours}"
    if minutes or secs:
        text += f":{minutes:02d}"
    if secs:
        text += f":{secs:02d}"
    return text


def resolve(naive: _dt.datetime, zone_name: str) -> List[Resolution]:
    """Every UTC reading of a naive local time in a zone.

    One reading normally, two when the time occurs twice (clocks going back:
    the earlier reading first). A time that does not exist (clocks going
    forward) raises NonexistentTime: no reading survives the round trip
    local -> UTC -> local.
    """
    if naive.tzinfo is not None:
        raise TimeZoneError("expected a naive local time")
    zone = get_zone(zone_name)
    readings = []
    for fold in (0, 1):
        local = naive.replace(tzinfo=zone, fold=fold)
        utc = local.astimezone(_dt.timezone.utc)
        back = utc.astimezone(zone)
        if back.replace(tzinfo=None) != naive:
            continue
        if all(r.utc != utc for r in readings):
            readings.append(Resolution(back, utc))
    if not readings:
        raise NonexistentTime(f"{naive:%Y-%m-%d %H:%M} does not exist in {zone_name}")
    return sorted(readings, key=lambda r: r.utc)
