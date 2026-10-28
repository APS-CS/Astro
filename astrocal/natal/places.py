"""Place search over GeoNames (natal specification, section 8).

cities1000.txt is read straight from the zip file, from the same bytes whose
checksum was verified. Each place keeps only what the app needs; numeric
fields live in arrays. Names, ASCII names and the alternate names written in
Latin letters are normalized into one sorted index searched with bisect.
"""
from __future__ import annotations

import heapq
import io
import unicodedata
import zipfile
import zlib
from array import array
from bisect import bisect_left
from dataclasses import dataclass
from typing import Dict, List, Optional

from ..core.datafiles import DataFileError, read_file
from ..core.text import safe_name

CITIES_MEMBER = "cities1000.txt"
FIELDS = 19
MIN_QUERY = 2
MAX_QUERY = 100    # characters; longer input is cut before normalizing
MAX_SUGGESTIONS = 10

# Letters that NFKD does not split into a base letter and a mark.
_FOLD = str.maketrans({"ø": "o", "æ": "ae", "œ": "oe", "ß": "ss", "ł": "l", "đ": "d", "þ": "th"})


def normalize(text: str) -> str:
    """Lower case, accents removed, extra letters folded, spaces collapsed.

    'Malmö' and 'Malmo' both give 'malmo'; 'Tromsø' gives 'tromso'.
    """
    text = text.lower()
    if not text.isascii():
        text = unicodedata.normalize("NFKD", text)
        text = "".join(ch for ch in text if not unicodedata.combining(ch)).translate(_FOLD)
    return " ".join(text.split())


_latin_cache: Dict[str, bool] = {}


def is_latin(text: str) -> bool:
    """True if every letter in text is a Latin letter."""
    if text.isascii():
        return True
    for ch in text:
        ok = _latin_cache.get(ch)
        if ok is None:
            ok = not ch.isalpha() or unicodedata.name(ch, "").startswith("LATIN")
            _latin_cache[ch] = ok
        if not ok:
            return False
    return True


@dataclass(frozen=True)
class Place:
    geonameid: int
    name: str
    region: str
    country: str
    lat: float
    lon: float
    timezone: str

    @property
    def label(self) -> str:
        """'Lund, Skåne, Sweden' (parts that are missing are left out)."""
        return ", ".join(p for p in (self.name, self.region, self.country) if p)


@dataclass(frozen=True)
class Suggestion:
    geonameid: int
    label: str


class Places:
    """All places, the name index and the lookup tables."""

    def __init__(self, cities: bytes, admin1: bytes, country_info: bytes):
        self.countries = _parse_countries(country_info)
        self.regions = _parse_admin1(admin1)
        self._country_keys = {code: normalize(name) for code, name in self.countries.items()}
        self.ids = array("q")
        self.lat = array("d")
        self.lon = array("d")
        self.population = array("q")
        self.names: List[str] = []
        self.country: List[str] = []
        self.admin1: List[str] = []
        self.timezone: List[str] = []
        self.by_id: Dict[int, int] = {}
        self.skipped_without_zone = 0
        keys: List[str] = []
        owners = array("l")
        shared: Dict[str, str] = {}  # one string object per country, region code and zone

        try:
            archive = zipfile.ZipFile(io.BytesIO(cities))
            fh = io.TextIOWrapper(archive.open(CITIES_MEMBER), encoding="utf-8", newline="\n")
        except (zipfile.BadZipFile, KeyError) as exc:
            raise DataFileError(f"{CITIES_MEMBER}: cannot open ({exc})") from None
        # Errors in the archive or the text appear while reading, not on opening.
        try:
            with archive, fh:
                for number, line in enumerate(fh, 1):
                    f = line.rstrip("\n").split("\t")
                    try:
                        if len(f) != FIELDS:
                            raise ValueError(f"{len(f)} fields")
                        gid, lat, lon = int(f[0]), float(f[4]), float(f[5])
                        population = int(f[14] or 0)
                        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0) or gid in self.by_id:
                            raise ValueError("bad coordinates or duplicate id")
                    except ValueError as exc:
                        raise DataFileError(f"{CITIES_MEMBER}, line {number}: {exc}") from None
                    if not f[17]:  # local time cannot be converted without a zone
                        self.skipped_without_zone += 1
                        continue
                    index = len(self.names)
                    self.by_id[gid] = index
                    self.ids.append(gid)
                    self.lat.append(lat)
                    self.lon.append(lon)
                    self.population.append(population)
                    self.names.append(f[1])
                    self.country.append(shared.setdefault(f[8], f[8]))
                    self.admin1.append(shared.setdefault(f[10], f[10]))
                    self.timezone.append(shared.setdefault(f[17], f[17]))
                    own = {normalize(f[1]), normalize(f[2])}
                    own.update(normalize(a) for a in f[3].split(",") if a and is_latin(a))
                    own.discard("")
                    for key in own:
                        keys.append(key)
                        owners.append(index)
        except (UnicodeDecodeError, zipfile.BadZipFile, zlib.error, EOFError) as exc:
            raise DataFileError(f"{CITIES_MEMBER}: cannot be read ({exc})") from None
        order = sorted(range(len(keys)), key=keys.__getitem__)
        self.keys = [keys[i] for i in order]
        self.key_owner = array("l", (owners[i] for i in order))

    def __len__(self) -> int:
        return len(self.names)

    def place(self, geonameid: int) -> Optional[Place]:
        index = self.by_id.get(geonameid)
        if index is None:
            return None
        code = self.country[index]
        return Place(geonameid, safe_name(self.names[index]),
                     safe_name(self.regions.get(f"{code}.{self.admin1[index]}", "")),
                     safe_name(self.countries.get(code, code)),
                     self.lat[index], self.lon[index], self.timezone[index])

    def search(self, query: str, limit: int = MAX_SUGGESTIONS) -> List[Suggestion]:
        """Up to limit places whose names start with the query, largest first.

        Text after a comma filters on the start of the country's English
        name: 'Lund, Swe' gives places in Sweden only. Each place appears once
        and shows its main name, not the alternate name that matched.
        """
        name_part, _, country_part = query[:MAX_QUERY].partition(",")
        prefix, country_prefix = normalize(name_part), normalize(country_part)
        if len(prefix) < MIN_QUERY:
            return []
        allowed = None
        if country_prefix:
            allowed = {c for c, key in self._country_keys.items() if key.startswith(country_prefix)}
            if not allowed:
                return []
        found = set()
        i = bisect_left(self.keys, prefix)
        while i < len(self.keys) and self.keys[i].startswith(prefix):
            owner = self.key_owner[i]
            if allowed is None or self.country[owner] in allowed:
                found.add(owner)
            i += 1
        best = heapq.nlargest(limit, found, key=lambda p: (self.population[p], -self.ids[p]))
        return [Suggestion(self.ids[p], self.place(self.ids[p]).label) for p in best]


def _lines(raw: bytes, name: str) -> List[List[str]]:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DataFileError(f"{name}: not UTF-8 ({exc})") from None
    return [line.split("\t") for line in text.splitlines() if line and not line.startswith("#")]


def _parse_countries(raw: bytes) -> Dict[str, str]:
    """{ISO code: English name} from countryInfo.txt (name in column 5)."""
    rows = _lines(raw, "countryInfo.txt")
    if not rows or any(len(r) < 5 or len(r[0]) != 2 for r in rows):
        raise DataFileError("countryInfo.txt: unexpected format")
    return {r[0]: r[4] for r in rows}


def _parse_admin1(raw: bytes) -> Dict[str, str]:
    """{'SE.27': 'Skåne'} from admin1CodesASCII.txt."""
    rows = _lines(raw, "admin1CodesASCII.txt")
    if not rows or any(len(r) != 4 or "." not in r[0] for r in rows):
        raise DataFileError("admin1CodesASCII.txt: unexpected format")
    return {r[0]: r[1] for r in rows}


def load(folder: str, checksums: Dict[str, str]) -> Places:
    """Read the three GeoNames files from folder, each checked against its
    entry in checksums ({'geonames/cities1000.zip': sha256, ...})."""
    def get(name):
        rel = f"geonames/{name}"
        if rel not in checksums:
            raise DataFileError(f"{rel} is not in the checksum list")
        return read_file(f"{folder}/{name}", checksums[rel])[1]
    return Places(get("cities1000.zip"), get("admin1CodesASCII.txt"), get("countryInfo.txt"))
