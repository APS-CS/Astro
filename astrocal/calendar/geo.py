"""GeoJSON loading, spatial index, point-in-polygon, naming and direction.

The Natural Earth files are untrusted input. Each file is read once; the
SHA-256 is computed on exactly the bytes that are parsed, NaN and Infinity
are rejected, coordinates are range-checked, and every name is reduced to a
safe character set before it can reach Markdown, HTML or iCalendar output.
"""
from __future__ import annotations

import gc
import hashlib
import json
import math
import os
import unicodedata
from array import array
from dataclasses import dataclass
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

# TYPE values marked with a dagger (decided by the user in phase 4).
DISPUTED_TYPES = ("Disputed", "Indeterminate")
DAGGER = "†"
DIRECTION_THRESHOLD = 0.15  # fraction of the main polygon's extent per axis

# Characters allowed in names besides letters, combining marks and digits.
# Markup characters (< > | * _ ` [ ] \ # ;) are deliberately absent.
_NAME_PUNCTUATION = frozenset(" .,'‘’()-&/")


class GeoDataError(ValueError):
    """A data file is missing, altered or malformed (exit code 1)."""


@dataclass(frozen=True)
class DataFile:
    name: str
    size: int
    sha256: str

    def describe(self) -> str:
        return f"{self.name}, {self.size} bytes, SHA-256 {self.sha256}"


# --- reading and parsing ----------------------------------------------------

def read_file(path: str, expected_sha256: Optional[str] = None) -> Tuple[DataFile, bytes]:
    """Read a data file once and check its SHA-256 against the expected value."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        raise GeoDataError(f"cannot read {path}: {exc}") from None
    digest = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256.lower():
        raise GeoDataError(f"{path}: SHA-256 is {digest}, expected {expected_sha256.lower()}")
    return DataFile(os.path.basename(path), len(raw), digest), raw


def _reject_constant(token: str):
    raise GeoDataError(f"non-finite number {token} in GeoJSON")


def _features(raw: bytes, source: str) -> list:
    """The feature list, parsed with json only (data can never become code)."""
    try:
        data = json.loads(raw.decode("utf-8"), parse_constant=_reject_constant)
    except GeoDataError as exc:
        raise GeoDataError(f"{source}: {exc}") from None
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise GeoDataError(f"{source}: not valid GeoJSON ({exc})") from None
    features = data.get("features") if isinstance(data, dict) else None
    if not isinstance(features, list):
        raise GeoDataError(f"{source}: no feature list")
    return features


def safe_name(value) -> str:
    """A name reduced to letters, marks, digits, spaces and plain punctuation.

    Anything else, including markup and control characters, becomes "?".
    """
    if not isinstance(value, str):
        return ""
    out = []
    for ch in unicodedata.normalize("NFC", value):
        category = unicodedata.category(ch)
        if category[0] in "LMN" or ch in _NAME_PUNCTUATION:
            out.append(ch)
        elif category[0] == "Z":
            out.append(" ")
        else:
            out.append("?")
    return " ".join("".join(out).split())


# --- geometry ---------------------------------------------------------------

def normalize_lon(lon: float) -> float:
    """Longitude in [-180, 180)."""
    return (lon + 180.0) % 360.0 - 180.0


class Ring:
    """A closed ring with its bounding box and an index of edges per 1° of latitude.

    A ray at latitude y only needs the edges in band floor(y); without the
    index a single test against a large country takes tens of milliseconds.
    """
    __slots__ = ("xs", "ys", "bbox", "bands")

    def __init__(self, points, source: str):
        xs, ys = array("d"), array("d")
        if not isinstance(points, list):
            raise GeoDataError(f"{source}: ring is not a list")
        for p in points:
            if not (isinstance(p, list) and len(p) >= 2
                    and all(type(v) in (int, float) for v in p[:2])):
                raise GeoDataError(f"{source}: malformed coordinate {p!r}"[:200])
            x, y = float(p[0]), float(p[1])
            if not (-180.0 <= x <= 180.0 and -90.0 <= y <= 90.0):  # also catches 1e999
                raise GeoDataError(f"{source}: coordinate out of range ({x}, {y})")
            xs.append(x)
            ys.append(y)
        if len(xs) < 4:
            raise GeoDataError(f"{source}: ring with fewer than 4 points")
        if xs[0] != xs[-1] or ys[0] != ys[-1]:
            xs.append(xs[0])
            ys.append(ys[0])
        self.xs, self.ys = xs, ys
        self.bbox = (min(xs), min(ys), max(xs), max(ys))
        bands: Dict[int, array] = {}
        for i in range(len(xs) - 1):
            y1, y2 = ys[i], ys[i + 1]
            if y1 == y2:
                continue  # horizontal edges never cross an eastward ray
            for band in range(math.floor(min(y1, y2)), math.floor(max(y1, y2)) + 1):
                bands.setdefault(band, array("i")).append(i)
        self.bands = bands

    def contains(self, x: float, y: float) -> bool:
        """Ray casting with an eastward ray: odd number of crossings = inside."""
        xs, ys = self.xs, self.ys
        inside = False
        for i in self.bands.get(math.floor(y), ()):
            y1, y2 = ys[i], ys[i + 1]
            if (y1 > y) != (y2 > y):
                x1 = xs[i]
                if x < x1 + (y - y1) * (xs[i + 1] - x1) / (y2 - y1):
                    inside = not inside
        return inside


def ring_area(ring: Ring) -> float:
    """Area in steradians: the shoelace formula in the equal-area projection
    (longitude, sin latitude), so high latitudes are not inflated."""
    xs, ys = ring.xs, ring.ys
    total = 0.0
    for i in range(len(xs) - 1):
        total += (math.radians(xs[i + 1] - xs[i])
                  * (math.sin(math.radians(ys[i])) + math.sin(math.radians(ys[i + 1]))))
    return abs(total) / 2.0


class Polygon:
    """An outer ring and its holes."""
    __slots__ = ("rings", "bbox", "area", "_sphere")

    def __init__(self, rings: List[Ring]):
        self.rings = rings
        self.bbox = rings[0].bbox
        self.area = ring_area(rings[0])
        self._sphere = None

    def contains(self, x: float, y: float) -> bool:
        x0, y0, x1, y1 = self.bbox
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        return self.rings[0].contains(x, y) and not any(h.contains(x, y) for h in self.rings[1:])

    def vertices(self) -> Iterator[Tuple[float, float]]:
        """Outer ring vertices, without the repeated closing point."""
        ring = self.rings[0]
        return zip(ring.xs[:-1], ring.ys[:-1])

    def sphere(self):
        """Unit vectors of the outer vertices plus a bounding cap (center, radius
        in radians), computed once and kept."""
        if self._sphere is None:
            xs, ys, zs = array("d"), array("d"), array("d")
            for lon, lat in self.vertices():
                x, y, z = unit_vector(lon, lat)
                xs.append(x)
                ys.append(y)
                zs.append(z)
            sx, sy, sz = sum(xs), sum(ys), sum(zs)
            norm = math.sqrt(sx * sx + sy * sy + sz * sz)
            if norm < 1e-9:
                center, radius = (1.0, 0.0, 0.0), math.pi
            else:
                center = (sx / norm, sy / norm, sz / norm)
                lowest = min(x * center[0] + y * center[1] + z * center[2]
                             for x, y, z in zip(xs, ys, zs))
                radius = math.acos(max(-1.0, min(1.0, lowest))) + 1e-9
            self._sphere = (xs, ys, zs, center, radius)
        return self._sphere


def unit_vector(lon: float, lat: float) -> Tuple[float, float, float]:
    lam, phi = math.radians(lon), math.radians(lat)
    return math.cos(phi) * math.cos(lam), math.cos(phi) * math.sin(lam), math.sin(phi)


def _polygons(geometry, source: str) -> List[Polygon]:
    if not isinstance(geometry, dict):
        raise GeoDataError(f"{source}: feature without geometry")
    kind, coords = geometry.get("type"), geometry.get("coordinates")
    if kind == "Polygon":
        parts = [coords]
    elif kind == "MultiPolygon" and isinstance(coords, list):
        parts = coords
    else:
        raise GeoDataError(f"{source}: unsupported geometry type {kind!r}")
    polygons = []
    for part in parts:
        if not isinstance(part, list) or not part:
            raise GeoDataError(f"{source}: empty polygon")
        polygons.append(Polygon([Ring(ring, source) for ring in part]))
    return polygons


# --- countries --------------------------------------------------------------

def _bbox(polygons: Sequence[Polygon]) -> Tuple[float, float, float, float]:
    return (min(p.bbox[0] for p in polygons), min(p.bbox[1] for p in polygons),
            max(p.bbox[2] for p in polygons), max(p.bbox[3] for p in polygons))


def _in_bbox(bbox, lon: float, lat: float) -> bool:
    return bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]


@dataclass
class Country:
    code: str                 # ADM0_A3 (ISO_A3 is -99 for e.g. France and Norway)
    name: str                 # display name, e.g. "Greenland (Denmark)", "Kosovo†"
    polygons: List[Polygon]
    main: Polygon             # largest polygon by area

    def __post_init__(self):
        self.bbox = _bbox(self.polygons)

    def contains(self, lon: float, lat: float) -> bool:
        return _in_bbox(self.bbox, lon, lat) and any(p.contains(lon, lat) for p in self.polygons)


def display_name(admin, sovereign, kind) -> str:
    """'Spain', 'Greenland (Denmark)', with a dagger for disputed areas."""
    name, sov = safe_name(admin), safe_name(sovereign)
    if sov and sov != name:
        name += f" ({sov})"
    if kind in DISPUTED_TYPES:
        name += DAGGER
    return name


def load_countries(raw: bytes, source: str) -> List[Country]:
    features = _features(raw, source)
    countries = []
    for feature in features:
        props = feature.get("properties") if isinstance(feature, dict) else None
        if not isinstance(props, dict):
            raise GeoDataError(f"{source}: feature without properties")
        try:
            code, admin, sovereign, kind = (props[k] for k in ("ADM0_A3", "ADMIN", "SOVEREIGNT", "TYPE"))
        except KeyError as exc:
            raise GeoDataError(f"{source}: missing field {exc}") from None
        polygons = _polygons(feature.get("geometry"), source)
        countries.append(Country(safe_name(code), display_name(admin, sovereign, kind),
                                 polygons, max(polygons, key=lambda p: p.area)))
    # Drop the parsed JSON at once, so the memory peak is brief.
    del features
    gc.collect()
    return countries


def country_at(countries: Sequence[Country], lon: float, lat: float) -> Optional[Country]:
    lon = normalize_lon(lon)
    for country in countries:
        if country.contains(lon, lat):
            return country
    return None


# --- seas -------------------------------------------------------------------

EARTH_MEAN_RADIUS_KM = 6371.0
OPEN_OCEAN_NEAR_KM = 500.0  # "open ocean (near X)" when X is at most this far
NEAR_MARGIN_DEG = 5.0       # bounding-box margin for the nearest-sea search


@dataclass
class Sea:
    name: str
    polygons: List[Polygon]

    def __post_init__(self):
        self.bbox = _bbox(self.polygons)
        # Overlapping seas: the smallest wins, measured on the largest outer ring.
        self.area = max(p.area for p in self.polygons)

    def contains(self, lon: float, lat: float) -> bool:
        return _in_bbox(self.bbox, lon, lat) and any(p.contains(lon, lat) for p in self.polygons)


def sea_name(value) -> str:
    """Natural Earth's name, with all-capital names in title case (decided in
    phase 4): 'SOUTHERN OCEAN' becomes 'Southern Ocean'."""
    name = safe_name(value)
    return name.title() if name.isupper() else name


def load_seas(raw: bytes, source: str) -> List[Sea]:
    """Named marine polygons; the unnamed ones are skipped (decided in phase 4)."""
    features = _features(raw, source)
    seas = []
    for feature in features:
        props = feature.get("properties") if isinstance(feature, dict) else None
        if not isinstance(props, dict) or "name" not in props:
            raise GeoDataError(f"{source}: feature without a name field")
        name = sea_name(props["name"])
        if name:
            seas.append(Sea(name, _polygons(feature.get("geometry"), source)))
    del features
    gc.collect()
    return seas


def distance_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Great-circle distance (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2.0 * EARTH_MEAN_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def _lon_gap(lon: float, west: float, east: float) -> float:
    """Degrees of longitude from lon to the interval [west, east], across 180° if shorter."""
    if west <= lon <= east:
        return 0.0
    return min((west - lon) % 360.0, (lon - east) % 360.0)


def nearest_sea(seas: Sequence[Sea], lon: float, lat: float) -> Optional[Tuple[Sea, float]]:
    """The sea with the closest vertex, among seas whose bounding box widened
    by 5° contains the point, and that distance in km.

    The longitude margin grows with latitude (5° divided by the cosine), so
    that it still covers 500 km near the poles, where 5° of longitude is far
    less than 500 km.
    """
    lon = normalize_lon(lon)
    cos_lat = math.cos(math.radians(min(89.0, abs(lat) + NEAR_MARGIN_DEG)))
    lon_margin = min(180.0, NEAR_MARGIN_DEG / cos_lat)
    best: Optional[Tuple[Sea, float]] = None
    for sea in seas:
        west, south, east, north = sea.bbox
        if not (south - NEAR_MARGIN_DEG <= lat <= north + NEAR_MARGIN_DEG
                and _lon_gap(lon, west, east) <= lon_margin):
            continue
        for polygon in sea.polygons:
            for ring in polygon.rings:
                for x, y in zip(ring.xs, ring.ys):
                    d = distance_km(lon, lat, x, y)
                    if best is None or d < best[1]:
                        best = (sea, d)
    return best


@dataclass(frozen=True)
class Place:
    """What lies under a point: a country, a named sea or open ocean."""
    kind: str        # "country", "sea" or "open ocean"
    name: str        # display text
    code: str = ""   # ADM0_A3 for countries


def classify(countries: Sequence[Country], seas: Sequence[Sea], lon: float, lat: float) -> Place:
    """Section 11.5: land first, then the smallest containing sea, then open
    ocean, named after the nearest sea within 500 km."""
    lon = normalize_lon(lon)
    country = country_at(countries, lon, lat)
    if country is not None:
        return Place("country", country.name, country.code)
    hits = [sea for sea in seas if sea.contains(lon, lat)]
    if hits:
        return Place("sea", min(hits, key=lambda sea: sea.area).name)
    near = nearest_sea(seas, lon, lat)
    if near is not None and near[1] <= OPEN_OCEAN_NEAR_KM:
        return Place("open ocean", f"open ocean (near {near[0].name})")
    return Place("open ocean", "open ocean")


# --- direction --------------------------------------------------------------

def _wrap(delta: float) -> float:
    return (delta + 180.0) % 360.0 - 180.0


def _mean(points: Sequence[Tuple[float, float]]) -> Tuple[float, float]:
    """Circular mean longitude (via unit vectors) and plain mean latitude.

    An arithmetic mean of Russia's longitudes, which cross 180°, would land
    in the Atlantic.
    """
    s = sum(math.sin(math.radians(lon)) for lon, _ in points)
    c = sum(math.cos(math.radians(lon)) for lon, _ in points)
    return math.degrees(math.atan2(s, c)), sum(lat for _, lat in points) / len(points)


def _lon_span(lons: Sequence[float]) -> float:
    """Longitude extent, measured across the antimeridian when that is shorter."""
    ordered = sorted(normalize_lon(x) for x in lons)
    gaps = [b - a for a, b in zip(ordered, ordered[1:])] + [ordered[0] + 360.0 - ordered[-1]]
    return 360.0 - max(gaps)


def direction(points: Sequence[Tuple[float, float]], polygon: Polygon) -> Optional[str]:
    """Rough direction of points within a polygon: 'eastern', 'north-western',
    and so on, or None when they lie around its middle (section 9.4)."""
    vertices = list(polygon.vertices())
    lon_p, lat_p = _mean(vertices)
    lon_s, lat_s = _mean(points)
    span_lon = _lon_span([lon for lon, _ in vertices])
    span_lat = max(lat for _, lat in vertices) - min(lat for _, lat in vertices)
    dx = _wrap(lon_s - lon_p) / span_lon if span_lon > 0 else 0.0
    dy = (lat_s - lat_p) / span_lat if span_lat > 0 else 0.0
    ns = "north" if dy >= DIRECTION_THRESHOLD else "south" if dy <= -DIRECTION_THRESHOLD else ""
    ew = "east" if dx >= DIRECTION_THRESHOLD else "west" if dx <= -DIRECTION_THRESHOLD else ""
    if ns and ew:
        return f"{ns}-{ew}ern"
    return (ns or ew) + "ern" if (ns or ew) else None


# --- all geodata for a run --------------------------------------------------

@dataclass
class GeoData:
    countries: List[Country]
    seas: List[Sea]
    countries_file: DataFile
    marine_file: DataFile

    def classify(self, lon: float, lat: float) -> Place:
        return classify(self.countries, self.seas, lon, lat)

    def source_lines(self) -> List[str]:
        return [f"Countries data: {self.countries_file.describe()}",
                f"Marine data: {self.marine_file.describe()}"]


NO_GEO_LINES = ["Countries data: not used (--no-geo)", "Marine data: not used (--no-geo)"]


def load(countries_path: str, marine_path: str, countries_sha256: Optional[str] = None,
         marine_sha256: Optional[str] = None) -> GeoData:
    """Check both files' checksums first, then load countries and seas."""
    countries_file, countries_raw = read_file(countries_path, countries_sha256)
    marine_file, marine_raw = read_file(marine_path, marine_sha256)
    return GeoData(load_countries(countries_raw, countries_file.name),
                   load_seas(marine_raw, marine_file.name), countries_file, marine_file)
