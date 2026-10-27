"""Geography of eclipses.

Lunar (section 10): the Moon's position is sampled every five minutes from
U2 to U3 (plus U3 itself). A boundary vertex sees the Moon at a sample when
the Moon's upper limb is above its horizon, refraction included. A country's
status follows from the vertices of its largest polygon.

Solar (section 11): the central line is sampled from tret[6] to tret[7] and
densified until neighbouring points are at most 5 km apart; every point is
classified as country, sea or open ocean, and runs of equal places become
the path.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Sequence, Tuple

from ..core import ephemeris as swe
from ..core.ephemeris import eclipse_central_point, moon_equatorial, sidereal_hours
from .events import Event
from .geo import (Country, GeoData, Place, Polygon, direction, distance_km,
                  normalize_lon, unit_vector)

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


# --- solar central line -----------------------------------------------------

COARSE_STEP = 60.0 / 86400.0  # days
MAX_GAP_KM = 5.0
MAX_HALVINGS = 20
# Open ocean shorter than this between two other places is a gap between the
# countries and marine data at a coast, not open sea (decided in phase 5).
COASTAL_GAP_KM = 25.0


@dataclass(frozen=True)
class LinePoint:
    jd: float
    total: bool      # flags contain both ECL_TOTAL and ECL_CENTRAL
    lon: float
    lat: float


def _line_point(jd: float) -> LinePoint:
    flags, lon, lat = eclipse_central_point(jd)
    # Both bits are needed: at exactly tret[6] and tret[7] the result is
    # flagged non-central and lies some 70 km off the line (phase 0), and in
    # hybrid eclipses the annular stretches lack ECL_TOTAL.
    total = bool(flags & swe.ECL_TOTAL) and bool(flags & swe.ECL_CENTRAL)
    return LinePoint(jd, total, normalize_lon(lon), lat)


def _refine(a: LinePoint, b: LinePoint, depth: int, out: List[LinePoint]) -> None:
    """Insert points between a and b (in time order) by halving the time step,
    until the gap is at most 5 km or 20 halvings are used. Where only one end
    is total, halving homes in on where totality starts or ends."""
    if depth >= MAX_HALVINGS:
        return
    if a.total and b.total:
        if distance_km(a.lon, a.lat, b.lon, b.lat) <= MAX_GAP_KM:
            return
    elif not (a.total or b.total):
        return
    mid = _line_point(0.5 * (a.jd + b.jd))
    _refine(a, mid, depth + 1, out)
    out.append(mid)
    _refine(mid, b, depth + 1, out)


def central_line(t6: float, t7: float) -> List[LinePoint]:
    """Total points of the central line, at most 5 km apart (bar the depth limit)."""
    n = int((t7 - t6) / COARSE_STEP)
    times = [t6 + k * COARSE_STEP for k in range(n + 1)]
    if times[-1] < t7:
        times.append(t7)
    coarse = [_line_point(t) for t in times]
    points = [coarse[0]]
    for a, b in zip(coarse, coarse[1:]):
        _refine(a, b, 0, points)
        points.append(b)
    return [p for p in points if p.total]


def place_runs(points: Sequence[LinePoint], places: Sequence[Place]) -> List[Tuple[Place, float]]:
    """Consecutive points with the same place merged into (place, length in km)."""
    runs: List[List] = []
    for i, (point, place) in enumerate(zip(points, places)):
        nxt = points[i + 1] if i + 1 < len(points) else point
        step = distance_km(point.lon, point.lat, nxt.lon, nxt.lat)
        if runs and runs[-1][0] == place:
            runs[-1][1] += step
        else:
            runs.append([place, step])
    return [(place, km) for place, km in runs]


def drop_coastal_gaps(runs: Sequence[Tuple[Place, float]]) -> List[Place]:
    """The places of the path, without short open-ocean gaps between two other
    places, and with neighbours that thereby become equal merged."""
    kept: List[Place] = []
    for i, (place, km) in enumerate(runs):
        if place.kind == "open ocean" and km < COASTAL_GAP_KM and 0 < i < len(runs) - 1:
            continue
        if not kept or kept[-1] != place:
            kept.append(place)
    return kept


def solar_path(geodata: GeoData, t6: float, t7: float):
    """Path, countries (code, text) and seas along the central line.

    Path entries and countries carry a direction label from the central-line
    points within the country's largest polygon (section 9.4).
    """
    points = central_line(t6, t7)
    places = [geodata.classify(p.lon, p.lat) for p in points]
    by_code = {c.code: c for c in geodata.countries}

    # Central-line points per country, for the direction label.
    inside: Dict[str, List[Tuple[float, float]]] = {}
    for p, place in zip(points, places):
        if place.kind == "country":
            inside.setdefault(place.code, []).append((p.lon, p.lat))
    labels: Dict[str, str] = {}
    for code, pts in inside.items():
        country = by_code[code]
        in_main = [pt for pt in pts if country.main.contains(*pt)]
        if not in_main:
            labels[code] = f"{country.name} (outside main landmass)"
        else:
            where = direction(in_main, country.main)
            labels[code] = country.name + (f" ({where})" if where else "")

    # Runs of the same place become one path entry; coastal gaps are dropped.
    path: List[str] = []
    countries: List[Tuple[str, str]] = []
    seas: List[str] = []
    for place in drop_coastal_gaps(place_runs(points, places)):
        text = labels[place.code] if place.kind == "country" else place.name
        path.append(text)
        if place.kind == "country" and all(code != place.code for code, _ in countries):
            countries.append((place.code, text))
        if place.kind == "sea" and place.name not in seas:
            seas.append(place.name)
    return tuple(path), tuple(countries), tuple(seas)


def maximum_place(geodata: GeoData, jd: float) -> str:
    """What lies under the point of maximum of a non-central eclipse."""
    _, lon, lat = eclipse_central_point(jd)
    return geodata.classify(lon, lat).name


# --- both -------------------------------------------------------------------

def add_geography(events: List[Event], geodata: GeoData) -> List[Event]:
    """Events with geography added: countries seeing totality for total lunar
    eclipses, the central-line path for total and hybrid solar eclipses, and
    the place of maximum for non-central total solar eclipses."""
    out = []
    for e in events:
        info = e.eclipse
        if info is not None and info.totality is not None:
            seen = lunar_visibility(geodata.countries, *info.totality)
            info = replace(info, visible_from=tuple(seen))
        elif info is not None and e.text in ("Total Solar Eclipse", "Hybrid Solar Eclipse"):
            if info.central_line is not None:
                path, countries, seas = solar_path(geodata, *info.central_line)
                info = replace(info, path=path, path_countries=countries, path_seas=seas)
            elif info.non_central:
                info = replace(info, maximum_near=maximum_place(geodata, e.jd))
        if info is not e.eclipse:
            e = replace(e, eclipse=info)
        out.append(e)
    return out
