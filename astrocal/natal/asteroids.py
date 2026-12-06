"""Natal chart, step 3: asteroids (natal specification steps 2-3, section 2).

astro-seek's 196 asteroid rows in 14 groups, as listed in data/asteroids.csv
(written by tools/asteroid_list.py). Ceres, Pallas, Juno, Vesta and Pholus
come from seas_18.se1, every other asteroid from its own short file in
ephe/astN/. A row that cannot be computed stays in the list with its reason.
"""
from __future__ import annotations

import datetime as _dt
import os
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

from ..core import ephemeris as eph
from ..core.angles import sign_and_degree
from ..core.asteroid_files import EPHEMERIS_FOLDER, relative_path
from ..core.datafiles import DataFileError, read_file
from ..core.text import safe_name
from ..core.timeutil import datetime_to_jd
from .chart import house_of

LIST_FILE = "asteroids.csv"
HEADER = "group,group_name,order,astroseek_name,mpc_number,source,path"
ROWS, GROUPS = 196, 14
SEAS_18_PATH = f"{EPHEMERIS_FOLDER}/seas_18.se1"
SEAS_18, FILE, NONE = "seas_18", "file", "none"
# MPC number -> Swiss Ephemeris body, for the asteroids in seas_18.se1.
SEAS_18_BODIES = {1: eph.CERES, 2: eph.PALLAS, 3: eph.JUNO, 4: eph.VESTA, 5145: eph.PHOLUS}
SEAS_18_NUMBERS = {body: number for number, body in SEAS_18_BODIES.items()}

# Every file must cover the app's whole range of dates (api.FIRST_DATE to
# api.LAST_DATE): from 1900-01-01 to 2100-01-01, 00:00 UT.
_UTC = _dt.timezone.utc
FIRST_JD = datetime_to_jd(_dt.datetime(1900, 1, 1, tzinfo=_UTC))
END_JD = datetime_to_jd(_dt.datetime(2100, 1, 1, tzinfo=_UTC))

OK, MISSING, NOT_COMPUTED = "ok", "file missing", "not computed"
OUT_OF_RANGE, WRONG_FILE, ERROR = "out of range", "wrong file", "error"
STATUS_TEXT = {
    MISSING: "file missing",
    NOT_COMPUTED: "not computed",
    OUT_OF_RANGE: "file does not cover 1900–2099",
    WRONG_FILE: "wrong ephemeris file",
    ERROR: "could not be computed",
}
MINUTE = "’"  # astro-seek's minute mark in the text export


@dataclass(frozen=True)
class Entry:
    """One row of data/asteroids.csv."""
    group: int
    group_name: str
    order: int
    name: str
    number: Optional[int]   # MPC number; None when there is no candidate
    source: str             # SEAS_18, FILE or NONE
    path: str               # relative to the data folder; "" for NONE


@dataclass(frozen=True)
class Row:
    entry: Entry
    status: str
    lon: Optional[float] = None
    speed: Optional[float] = None
    house: Optional[int] = None

    @property
    def sign(self) -> Optional[str]:
        return sign_and_degree(self.lon)[0] if self.status == OK else None

    @property
    def degree(self) -> Optional[str]:
        """'21°06′', truncated."""
        return sign_and_degree(self.lon)[1] if self.status == OK else None

    @property
    def retrograde(self) -> Optional[bool]:
        return self.speed < 0 if self.status == OK else None

    @property
    def text(self) -> str:
        """Why the row has no position ('' when it has one)."""
        return STATUS_TEXT.get(self.status, "")

    def csv_line(self) -> str:
        """'Vesta,Leo,26°07’,R' in astro-seek's format, or 'Name,file missing'."""
        if self.status != OK:
            return f"{self.entry.name},{self.text}"
        sign, degree = sign_and_degree(self.lon, MINUTE)
        return f"{self.entry.name},{sign},{degree}" + (",R" if self.retrograde else "")


# --- the list ---------------------------------------------------------------

def _int(text: str, line: int) -> int:
    if not text.isascii() or not text.isdigit() or text.startswith("0"):
        raise DataFileError(f"{LIST_FILE}, line {line}: malformed number")
    return int(text)


def parse(raw: bytes) -> Tuple[Entry, ...]:
    """The entries of data/asteroids.csv, checked strictly: any deviation is
    an error, since the file is version-controlled and pinned."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise DataFileError(f"{LIST_FILE}: not UTF-8") from None
    if "\r" in text or not text.endswith("\n"):
        raise DataFileError(f"{LIST_FILE}: lines must end with LF")
    lines = text[:-1].split("\n")
    if lines[0] != HEADER:
        raise DataFileError(f"{LIST_FILE}: unexpected header")
    entries: List[Entry] = []
    group_names: Dict[int, str] = {}
    for number, line in enumerate(lines[1:], 2):
        fields = line.split(",")
        if len(fields) != 7:
            raise DataFileError(f"{LIST_FILE}, line {number}: expected 7 columns")
        group, group_name, order, name, mpc, source, path = fields
        group, order = _int(group, number), _int(order, number)
        mpc_number = _int(mpc, number) if mpc else None
        if order != len(entries) + 1:
            raise DataFileError(f"{LIST_FILE}, line {number}: order must run 1, 2, 3, ...")
        last_group = entries[-1].group if entries else 1
        if group not in (last_group, last_group + 1) or group > GROUPS:
            raise DataFileError(f"{LIST_FILE}, line {number}: groups must run 1 to {GROUPS} in order")
        if group_names.setdefault(group, group_name) != group_name:
            raise DataFileError(f"{LIST_FILE}, line {number}: a group has one name")
        if source == SEAS_18:
            ok = mpc_number in SEAS_18_BODIES and path == SEAS_18_PATH
        elif source == FILE:
            ok = mpc_number is not None and mpc_number not in SEAS_18_BODIES and path == relative_path(mpc_number)
        elif source == NONE:
            ok = mpc_number is None and path == ""
        else:
            ok = False
        if not ok or not safe_name(name) or not safe_name(group_name):
            raise DataFileError(f"{LIST_FILE}, line {number}: inconsistent row")
        entries.append(Entry(group, safe_name(group_name), order, safe_name(name), mpc_number, source, path))
    if len(entries) != ROWS or entries[-1].group != GROUPS:
        raise DataFileError(f"{LIST_FILE}: expected {ROWS} rows in {GROUPS} groups")
    return tuple(entries)


def load(data: str, checksums: Dict[str, str]) -> Tuple[Entry, ...]:
    """data/asteroids.csv, read once and parsed from exactly the checked bytes."""
    if LIST_FILE not in checksums:
        raise DataFileError(f"{LIST_FILE} is not in the checksum list")
    _, raw = read_file(os.path.join(data, LIST_FILE), checksums[LIST_FILE])
    return parse(raw)


# --- positions ----------------------------------------------------------------

def _expected_file(path: str) -> str:
    rel = path.split("/")[1:]  # without "ephe/"
    return os.path.normcase(os.path.normpath(os.path.join(eph.ephemeris_dir(), *rel)))


def _position(entry: Entry, jd: float, pinned: Iterable[str]) -> Tuple[str, Optional[eph.FilePosition]]:
    if entry.source == NONE:
        return NOT_COMPUTED, None
    if entry.path not in pinned:
        return MISSING, None  # an unchecked file is never opened
    body = SEAS_18_BODIES[entry.number] if entry.source == SEAS_18 else eph.AST_OFFSET + entry.number
    try:
        found = eph.file_body_source(jd, body)
    except eph.EphemerisFileMissing:
        return MISSING, None
    except eph.EphemerisRangeError:
        return OUT_OF_RANGE, None
    except (eph.EphemerisError, eph.SwissEphError):
        return ERROR, None
    if os.path.normcase(os.path.normpath(found.path)) != _expected_file(entry.path):
        return WRONG_FILE, None
    if found.start > FIRST_JD or found.end < END_JD:
        return OUT_OF_RANGE, None
    return OK, found


def compute(entries: Iterable[Entry], jd: float, cusps: Tuple[float, ...],
            pinned: Iterable[str]) -> List[Row]:
    """A row for every entry, in the list's order. pinned holds the relative
    paths in the checksum list; any other file is reported missing without
    being opened. An asteroid listed more than once is computed once."""
    pinned = frozenset(pinned)
    done: Dict[Tuple[str, Optional[int]], Tuple[str, Optional[eph.FilePosition]]] = {}
    rows = []
    with eph.LOCK:  # one consistent ephemeris state for the whole list
        for entry in entries:
            key = (entry.source, entry.number)
            if key not in done:
                done[key] = _position(entry, jd, pinned)
            status, found = done[key]
            if found is None:
                rows.append(Row(entry, status))
            else:
                rows.append(Row(entry, OK, found.lon, found.speed, house_of(found.lon, cusps)))
    return rows


def groups(rows: List[Row]) -> List[Tuple[int, str, List[Row]]]:
    """[(group, group name, rows)] in the list's order."""
    found: List[Tuple[int, str, List[Row]]] = []
    for row in rows:
        if not found or found[-1][0] != row.entry.group:
            found.append((row.entry.group, row.entry.group_name, []))
        found[-1][2].append(row)
    return found
