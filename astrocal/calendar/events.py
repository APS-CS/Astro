"""Event detection: lunations, ingresses, stations, aspects and eclipses.

Every detector except the eclipses turns a quantity into a sampled Series and
lets the generic search in search.py find the exact times; eclipses come from
Swiss Ephemeris' own eclipse search. This module decides what to search for
and how to label the results.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, replace
from itertools import combinations
from typing import Dict, List, Optional, Sequence, Tuple

from ..core import ephemeris as swe  # constants and calls, all via the core
from ..core.angles import SIGNS, format_position
from ..core.aspects import ASPECTS
from ..core.ephemeris import BODY_NAMES, PLANETS, EphemerisError, body_position
from ..core.timeutil import jd_to_minute, year_start_jd
from .grid import Grid, search_window
from .search import find_crossings, find_turns

# Order used to sort events that fall on the same minute.
TYPE_ORDER = ("Eclipse", "Lunation", "Station", "Ingress", "Aspect")

# The calendar uses the major aspects, written as verbs ("Jupiter square Saturn").
ASPECT_NAMES = {a.angle: a.verb for a in ASPECTS if a.major}
ASPECT_BODIES = (swe.JUPITER, swe.SATURN, swe.URANUS, swe.NEPTUNE, swe.PLUTO)
# Targets for A minus B: each angle and its complement (90 and 270 for square).
_ASPECT_OFFSETS = sorted({a % 360 for a in ASPECT_NAMES} | {-a % 360 for a in ASPECT_NAMES})
# Exact hits of the same pair and aspect closer than this form one series.
SERIES_GAP = 400.0  # days
# How far before the window the aspect search may go to find a series start.
MAX_EXTENSION = 50 * 365.25  # days
# Longest carry-over period into the next year (upper limit of --lead-days).
# Aspect labels are made final up to its end, so they never depend on the
# lead days chosen. Must stay below the window margin.
MAX_LEAD_DAYS = 365


class SearchLimitError(RuntimeError):
    """An aspect series could not be traced back to its first pass."""


@dataclass(frozen=True)
class EclipseInfo:
    """What the Eclipses section shows besides type and maximum (times in JD, UT)."""
    solar: bool
    position: str                                       # Sun or Moon at maximum
    totality: Optional[Tuple[float, float]] = None      # total lunar: U2, U3
    central_line: Optional[Tuple[float, float]] = None  # total, annular, hybrid: tret[6], tret[7]
    non_central: bool = False                           # one of those without central line
    # Total lunar, with geodata: (ADM0_A3, text) per country seeing totality.
    visible_from: Optional[Tuple[Tuple[str, str], ...]] = None
    # Total and hybrid solar, with geodata: places along the central line.
    path: Optional[Tuple[str, ...]] = None
    path_countries: Optional[Tuple[Tuple[str, str], ...]] = None  # (ADM0_A3, text)
    path_seas: Optional[Tuple[str, ...]] = None
    maximum_near: Optional[str] = None  # non-central total: place of maximum


@dataclass(frozen=True)
class Event:
    jd: float
    kind: str                 # one of TYPE_ORDER
    text: str                 # e.g. "Mercury stations retrograde"
    position: str             # e.g. "4°08′ Gemini"
    bodies: Tuple[str, ...]   # body names, used for the iCalendar UID
    detail: str               # aspect name or target, used for the UID
    eclipse: Optional[EclipseInfo] = None  # set for eclipses only

    def sort_key(self):
        minute = jd_to_minute(self.jd)
        return (minute, TYPE_ORDER.index(self.kind), self.text)


def build_grid(year: int) -> Grid:
    start, end = search_window(year)
    return Grid(start, end)


# --- lunations --------------------------------------------------------------

def lunations(grid: Grid) -> List[Event]:
    """New and full moons: Moon minus Sun crosses 360k and 360k + 180."""
    s = grid.difference_series(swe.MOON, swe.SUN)
    events = []
    for c in find_crossings(s, 360.0, (0.0, 180.0), find_turns(s)):
        name = "New Moon" if round(c.target) % 360 == 0 else "Full Moon"
        moon_lon = body_position(c.t, swe.MOON)[0]
        events.append(Event(c.t, "Lunation", name, format_position(moon_lon),
                            ("Moon", "Sun"), name))
    return events


# --- ingresses and stations -------------------------------------------------

def ingresses_and_stations(grid: Grid) -> List[Event]:
    """Sign ingresses of the Sun and planets, and stations of the planets.

    Stations are the zeros of the speed, i.e. the turns that split the
    longitude into monotone intervals for the ingress search.
    """
    events = []
    for body in (swe.SUN,) + PLANETS:
        name = BODY_NAMES[body]
        s = grid.longitude_series(body)
        turns = find_turns(s)
        if body != swe.SUN:
            for turn in turns:
                station = "retrograde" if turn.direction < 0 else "direct"
                lon = body_position(turn.t, body)[0]
                events.append(Event(turn.t, "Station", f"{name} stations {station}",
                                    format_position(lon), (name,), station))
        # Ingresses: the unwrapped longitude crosses a multiple of 30°. The
        # direction of the latest crossing of each boundary (0..11) decides
        # between "enters" and "re-enters".
        last_direction: Dict[int, int] = {}
        for c in find_crossings(s, 30.0, (0.0,), turns):
            boundary = round(c.target / 30.0) % 12
            if c.direction > 0:
                sign = SIGNS[boundary]
                verb = "re-enters" if last_direction.get(boundary) == -1 else "enters"
                text = f"{name} {verb} {sign}"
            else:
                sign = SIGNS[boundary - 1]  # index -1 is Pisces, as wanted
                text = f"{name} re-enters {sign} (retrograde)"
            last_direction[boundary] = c.direction
            events.append(Event(c.t, "Ingress", text, sign, (name,), sign))
    return events


# --- aspects ----------------------------------------------------------------

def _series_end(times: Sequence[float], i: int, gap: float) -> int:
    """Index just past the series that starts at times[i]."""
    j = i + 1
    while j < len(times) and times[j] - times[j - 1] < gap:
        j += 1
    return j


def pass_labels(times: Sequence[float], start: float, end: float,
                gap: float = SERIES_GAP) -> List[Optional[str]]:
    """Pass labels for the sorted exact hits of one pair and aspect.

    Hits closer than gap form a series. A series within gap of a window edge
    may continue outside the window, so its total is unknown.
    """
    labels: List[Optional[str]] = []
    i = 0
    while i < len(times):
        j = _series_end(times, i, gap)
        count = j - i
        at_edge = times[i] - start < gap or end - times[j - 1] < gap
        for n in range(1, count + 1):
            if at_edge:
                labels.append(f"pass {n}")
            elif count > 1:
                labels.append(f"pass {n} of {count}")
            else:
                labels.append(None)
        i = j
    return labels


def _aspect_hits(grid: Grid, a: int, b: int) -> Dict[int, List[float]]:
    """Sorted exact hit times per aspect angle for one pair."""
    s = grid.difference_series(a, b)
    hits: Dict[int, List[float]] = {}
    for c in find_crossings(s, 360.0, _ASPECT_OFFSETS, find_turns(s)):
        r = round(c.target) % 360
        hits.setdefault(min(r, 360 - r), []).append(c.t)
    return hits


def _needs_earlier_start(hits: Dict[int, List[float]], search_start: float,
                         window_start: float) -> bool:
    """True if a series reaching into the window may have passes before the
    search start, which would make its pass numbers wrong."""
    for times in hits.values():
        first_end = _series_end(times, 0, SERIES_GAP)
        if (times[0] - search_start < SERIES_GAP
                and times[first_end - 1] >= window_start):
            return True
    return False


def aspects(grid: Grid, horizon: Optional[float] = None) -> List[Event]:
    """Exact aspects between the slow planets: A minus B crosses 360k ± angle.

    Pass numbers count from the first pass of a series, which may lie before
    the search window. The search for these bodies is therefore extended
    backwards until every series reaching into the window starts at least
    SERIES_GAP after the search start. If horizon is given, the search is also
    extended forwards so that the labels of hits up to horizon are final.
    Only hits inside the window are returned.
    """
    # Work on a private copy of the grid with only the five slow planets, so
    # that extending it leaves the caller's grid untouched.
    g = grid.subset(ASPECT_BODIES)
    if horizon is not None and horizon + SERIES_GAP > g.end:
        g.extend_forward(horizon + SERIES_GAP - g.end)
    events = []
    for a, b in combinations(ASPECT_BODIES, 2):
        name_a, name_b = BODY_NAMES[a], BODY_NAMES[b]
        # Extend backwards in 400-day steps until no series is cut at the start.
        hits = _aspect_hits(g, a, b)
        while _needs_earlier_start(hits, g.start, grid.start):
            if grid.start - g.start >= MAX_EXTENSION:
                raise SearchLimitError(
                    f"{name_a}-{name_b}: aspect series not traced back within "
                    f"{MAX_EXTENSION:.0f} days")
            g.extend_back(SERIES_GAP)
            hits = _aspect_hits(g, a, b)
        # Label every hit, then keep those inside the ordinary window.
        for angle, times in sorted(hits.items()):
            aspect = ASPECT_NAMES[angle]
            for t, label in zip(times, pass_labels(times, g.start, g.end)):
                if not grid.start <= t <= grid.end:
                    continue
                text = f"{name_a} {aspect} {name_b}"
                if label:
                    text += f" ({label})"
                position = (f"{name_a} {format_position(body_position(t, a)[0])}, "
                            f"{name_b} {format_position(body_position(t, b)[0])}")
                events.append(Event(t, "Aspect", text, position, (name_a, name_b), aspect))
    return events


# --- eclipses ---------------------------------------------------------------

# Type bits from the eclipse search, checked in this order (hybrid first).
_SOLAR_TYPES = ((swe.ECL_ANNULAR_TOTAL, "Hybrid"), (swe.ECL_TOTAL, "Total"),
                (swe.ECL_ANNULAR, "Annular"), (swe.ECL_PARTIAL, "Partial"))
_LUNAR_TYPES = ((swe.ECL_TOTAL, "Total"), (swe.ECL_PARTIAL, "Partial"),
                (swe.ECL_PENUMBRAL, "Penumbral"))


def _eclipse_event(solar: bool, flags: int, tret: Sequence[float]) -> Event:
    """One eclipse as an event. tret indices were verified in phase 0:
    0 maximum; lunar 4, 5 totality (U2, U3); solar 6, 7 central line."""
    types, noun, body = ((_SOLAR_TYPES, "Solar", swe.SUN) if solar
                         else (_LUNAR_TYPES, "Lunar", swe.MOON))
    label = next((name for bit, name in types if flags & bit), None)
    if label is None:
        raise EphemerisError(f"unknown {noun.lower()} eclipse type "
                             f"(flags {flags}) at JD {tret[0]}")
    text = f"{label} {noun} Eclipse"
    position = format_position(body_position(tret[0], body)[0])
    details = {}
    if label == "Total" and not solar:
        details["totality"] = (tret[4], tret[5])
    elif solar and label != "Partial":
        if tret[6] == 0.0 and tret[7] == 0.0:
            details["non_central"] = True  # the shadow axis never touches the Earth
        else:
            details["central_line"] = (tret[6], tret[7])
    return Event(tret[0], "Eclipse", text, f"{position}, see Eclipses",
                 ("Sun", "Moon"), text, EclipseInfo(solar, position, **details))


def eclipses(start: float, end: float) -> List[Event]:
    """Solar and lunar eclipses with maximum between start and end.

    Each search starts one day after the previous maximum.
    """
    events = []
    for solar, find in ((True, swe.next_solar_eclipse), (False, swe.next_lunar_eclipse)):
        jd = start
        while True:
            flags, tret = find(jd)
            if tret[0] > end:
                break
            events.append(_eclipse_event(solar, flags, tret))
            jd = tret[0] + 1.0
    return events


# --- all events -------------------------------------------------------------

def all_events(grid: Grid, year: int) -> List[Event]:
    """All events in the search window of the given year."""
    horizon = year_start_jd(year + 1) + MAX_LEAD_DAYS
    return (lunations(grid) + ingresses_and_stations(grid) + aspects(grid, horizon)
            + eclipses(grid.start, grid.end))


def carry_cutoff(year: int, lead_days: int) -> _dt.datetime:
    """End of the carry-over table: 1 January next year, 00:00 UTC, plus the
    lead days. Events before it can still be published within the year."""
    return _dt.datetime(year + 1, 1, 1, tzinfo=_dt.timezone.utc) + _dt.timedelta(days=lead_days)


def carry_over(events: List[Event], year: int) -> List[Event]:
    """Events of the next year up to the longest lead time, sorted, for the
    carry-over table. Eclipse rows lose their 'see Eclipses' pointer, since
    the Eclipses section only covers the year itself."""
    start, end = carry_cutoff(year, 0), carry_cutoff(year, MAX_LEAD_DAYS)
    rows = sorted((e for e in events if start <= jd_to_minute(e.jd) < end), key=Event.sort_key)
    return [replace(e, position=e.eclipse.position) if e.eclipse is not None else e
            for e in rows]


def within_lead(carry: List[Event], year: int, lead_days: int) -> List[Event]:
    """The part of the carry-over that applies for this lead time."""
    cutoff = carry_cutoff(year, lead_days)
    return [e for e in carry if jd_to_minute(e.jd) < cutoff]


def in_year(events: List[Event], year: int) -> List[Event]:
    """Events whose minute-rounded UTC time falls in the calendar year, sorted."""
    return sorted((e for e in events if jd_to_minute(e.jd).year == year),
                  key=Event.sort_key)
