"""Time conversion between Julian days (UT) and calendar time (UTC).

Conversion goes through datetime with the epoch JD 2440587.5 = 1970-01-01
00:00 UTC, not through swe.revjul, which avoids rounding errors. UT and UTC
differ by less than a second, negligible at minute resolution.
"""
from __future__ import annotations

import datetime as _dt

JD_UNIX_EPOCH = 2440587.5  # 1970-01-01T00:00:00Z
_UNIX_EPOCH = _dt.datetime(1970, 1, 1, tzinfo=_dt.timezone.utc)


def datetime_to_jd(t: _dt.datetime) -> float:
    return JD_UNIX_EPOCH + (t - _UNIX_EPOCH).total_seconds() / 86400.0


def jd_to_minute(jd: float) -> _dt.datetime:
    """Round a UT Julian day to the nearest whole minute; half a minute rounds up.

    The value is first rounded to whole milliseconds, so float noise (about
    40 microseconds at current dates) cannot flip an exact :30 tie.
    """
    ms = round((jd - JD_UNIX_EPOCH) * 86_400_000)
    minutes = (ms + 30_000) // 60_000
    return _UNIX_EPOCH + _dt.timedelta(minutes=minutes)


def format_utc(t: _dt.datetime) -> str:
    return t.strftime("%Y-%m-%d %H:%M UTC")


def year_start_jd(year: int) -> float:
    return datetime_to_jd(_dt.datetime(year, 1, 1, tzinfo=_dt.timezone.utc))
