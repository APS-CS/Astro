"""Geography of eclipses: where the totality of a lunar eclipse can be seen.

Section 10: the Moon's position is sampled every five minutes from U2 to U3
(plus U3 itself). A boundary vertex sees the Moon at a sample when the
Moon's upper limb is above its horizon, refraction included. A country's
status follows from the vertices of its largest polygon.
"""
from __future__ import annotations

import math
from dataclasses import replace
from typing import List, Sequence, Tuple

from .ephemeris import moon_equatorial, sidereal_hours
from .events import Event
from .geo import Country, Polygon, direction, normalize_lon, unit_vector

EARTH_RADIUS_KM = 6378.14
AU_KM = 149_597_870.7
SAMPLE_STEP = 5.0 / 1440.0  # days

ALL, NONE = "all", "none"


def _sublunar(jd: float) -> Tuple[Tuple[float, float, float], float]:
    """Unit vector of the sublunar point, and sin(h0) for that moment.

    h0 = 0.7275 π − 0.5667° (Meeus, Astronomical Algorithms, chapter 15) is
    the altitude of the Moon's centre at rising, for its upper limb with
    refraction. A place sees the Moon when its geocentric altitude exceeds h0,
    i.e. when the dot product with the sublunar point exceeds sin(h0).
    """
    ra, dec, distance_au = moon_equatorial(jd)
    lon = normalize_lon(ra - sidereal_hours(jd) * 15.0)
    parallax = math.degrees(math.asin(EARTH_RADIUS_KM / (distance_au * AU_KM)))
    h0 = 0.7275 * parallax - 0.5667
    return unit_vector(lon, dec), math.sin(math.radians(h0))


def sample_times(u2: float, u3: float) -> List[float]:
    """Every five minutes from U2, plus U3 itself."""
    times = [u2 + k * SAMPLE_STEP for k in range(int((u3 - u2) / SAMPLE_STEP) + 1)]
    if times[-1] < u3:
        times.append(u3)
    return times


def visible_vertices(polygon: Polygon, samples) -> object:
    """ALL, NONE, or a bytearray flagging the outer vertices that see the Moon
    at one sample or more.

    A bounding cap around the polygon settles most polygons at once: if the
    whole cap lies within the visible region at some sample, every vertex is
    visible; if it lies outside at every sample, none is. Only polygons that
    straddle the horizon are checked vertex by vertex.
    """
    xs, ys, zs, (cx, cy, cz), radius = polygon.sphere()
    straddling = []
    for (ux, uy, uz), sin_h0 in samples:
        limit = math.acos(max(-1.0, min(1.0, sin_h0)))  # visible if angle < limit
        centre_angle = math.acos(max(-1.0, min(1.0, cx * ux + cy * uy + cz * uz)))
        if centre_angle + radius < limit:
            return ALL
        if centre_angle - radius < limit:
            straddling.append((ux, uy, uz, sin_h0))
    if not straddling:
        return NONE
    n = len(xs)
    seen = bytearray(n)
    count = 0
    for ux, uy, uz, sin_h0 in straddling:
        for i in range(n):
            if not seen[i] and xs[i] * ux + ys[i] * uy + zs[i] * uz > sin_h0:
                seen[i] = 1
                count += 1
        if count == n:
            return ALL
    return seen if count else NONE


def lunar_visibility(countries: Sequence[Country], u2: float, u3: float) -> List[Tuple[str, str]]:
    """(ADM0_A3, text) for every country from which totality can be seen,
    sorted by name: 'Spain', 'Russia — partly (eastern)', ...
    """
    samples = [_sublunar(t) for t in sample_times(u2, u3)]
    found = []
    for country in countries:
        main = visible_vertices(country.main, samples)
        if main is ALL:
            text = country.name
        elif main is not NONE:
            # Direction of the visible vertices within the largest polygon.
            points = [p for p, flag in zip(country.main.vertices(), main) if flag]
            where = direction(points, country.main)
            text = f"{country.name} — partly" + (f" ({where})" if where else "")
        elif any(visible_vertices(p, samples) is not NONE
                 for p in country.polygons if p is not country.main):
            text = f"{country.name} — partly (outside main landmass)"
        else:
            continue
        found.append((country.code, text))
    found.sort(key=lambda item: item[1].casefold())
    return found


def add_geography(events: List[Event], countries: Sequence[Country]) -> List[Event]:
    """Events with the countries filled in for every total lunar eclipse."""
    out = []
    for e in events:
        info = e.eclipse
        if info is not None and info.totality is not None:
            seen = lunar_visibility(countries, *info.totality)
            e = replace(e, eclipse=replace(info, visible_from=tuple(seen)))
        out.append(e)
    return out
