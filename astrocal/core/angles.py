"""Zodiac signs and position formats. Values are always truncated, never
rounded, so that 29°60′ can never appear."""
from __future__ import annotations

from typing import Tuple

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
         "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")


def format_position(lon: float) -> str:
    """Format a longitude as '23°41′ Virgo', truncating (never rounding)."""
    lon = lon % 360.0
    if lon >= 360.0:  # -1e-17 % 360 == 360.0
        lon = 0.0
    sign, within = divmod(lon, 30.0)
    deg = int(within)
    # (within - deg) * 60 can round up to exactly 60.0 in floating point.
    minute = min(int((within - deg) * 60.0), 59)
    return f"{deg}°{minute:02d}′ {SIGNS[int(sign)]}"


def truncate_dms(value: float) -> Tuple[int, int, int]:
    """Whole degrees, arcminutes and arcseconds of a non-negative angle,
    each truncated (29.99999 gives 29, 59, 59, never 30, 0, 0)."""
    deg = int(value)
    seconds = min(int((value - deg) * 3600.0), 3599)  # float rounding can reach 3600
    return deg, seconds // 60, seconds % 60


def normalize(lon: float) -> float:
    """A longitude in [0, 360)."""
    lon %= 360.0
    return 0.0 if lon >= 360.0 else lon  # -1e-17 % 360 == 360.0


def sign_and_degree(lon: float, minute_mark: str = "′") -> Tuple[str, str]:
    """('Capricorn', '10°06′') for an ecliptic longitude, truncated."""
    sign, within = divmod(normalize(lon), 30.0)
    deg, minute, _ = truncate_dms(within)
    return SIGNS[int(sign)], f"{deg}°{minute:02d}{minute_mark}"


def format_angle(value: float, seconds: bool = False, minute_mark: str = "′",
                 second_mark: str = "″", minus: str = "−") -> str:
    """'270°03′', or with seconds '1°01′09″'. Every negative value gets the
    minus sign, also one that truncates to zero, so the sign always agrees
    with the retrograde flag."""
    deg, minute, second = truncate_dms(abs(value))
    text = f"{deg}°{minute:02d}{minute_mark}"
    if seconds:
        text += f"{second:02d}{second_mark}"
    return (minus if value < 0 else "") + text


def difference(a: float, b: float) -> float:
    """a - b reduced to (-180, 180]: the short way round."""
    d = (a - b) % 360.0
    return d - 360.0 if d > 180.0 else d
