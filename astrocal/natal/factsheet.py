"""The fact sheet (docs/natal-faktaark.md): fixed rules applied to a chart.

render() turns a computed Chart and its asteroid rows into one Markdown
document, every conclusion written out. It is a pure function: no files,
no network and no ephemeris; the stations it reports were computed with the
chart. Every table and limit comes from natal.rules, read when the function
runs, so the "Regler" section states exactly the rules that were applied.

The functions above render() apply one rule each, to plain longitudes keyed
by the fact sheet's names, so that each rule can be tested on its own.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from ..core.angles import difference, format_angle, normalize, truncate_dms
from . import aspects as natal_aspects
from . import rules
from .asteroids import OK as ASTEROID_OK
from .asteroids import Row as AsteroidRow
from .chart import PHASE_NAMES, PHASE_START, PORPHYRY, Chart, house_of, phase_index
from .stations import Station

# --- text helpers ------------------------------------------------------------------

_MD_SPECIAL = frozenset("\\`*_[]<>&|#!~")


def md(text: str) -> str:
    """Text from the user or a data file, made inert in Markdown: each
    character that could start markup, a link, an image or HTML gets a
    backslash (CommonMark escapes any ASCII punctuation this way)."""
    return "".join("\\" + ch if ch in _MD_SPECIAL else ch for ch in text)


def arc(value: float) -> str:
    """'1°46′', truncated."""
    d, m, _ = truncate_dms(abs(value))
    return f"{d}°{m:02d}′"


def arcmin_text(minutes: int) -> str:
    """A limit given in whole arcminutes: 90 -> '1°30′'."""
    return f"{minutes // 60}°{minutes % 60:02d}′"


def written_minutes(value: float) -> int:
    """The value as written, in whole arcminutes (for sorting)."""
    d, m, _ = truncate_dms(abs(value))
    return d * 60 + m


def sign_index(lon: float) -> int:
    return int(normalize(lon) // 30.0)


def position(lon: float) -> str:
    """'10°06′ Stenbocken', truncated."""
    sign, within = divmod(normalize(lon), 30.0)
    return f"{arc(within)} {rules.SIGNS[int(sign)]}"


def decimal_text(value: Fraction) -> str:
    """An exact decimal constant with a decimal comma: Fraction('1.383') -> '1,383'."""
    for places in range(12):
        scaled = value * 10 ** places
        if scaled.denominator == 1:
            whole, frac = divmod(int(scaled), 10 ** places)
            return f"{whole},{frac:0{places}d}" if places else str(whole)
    raise ValueError(f"{value} is not a short decimal")


def join(names: Sequence[str]) -> str:
    """'a', 'a och b', 'a, b och c'."""
    names = list(names)
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " och " + names[-1]


def names_text(names: Sequence[str]) -> str:
    """As join, with the whole run of planets written 'Solen–Pluto'."""
    names = list(names)
    n = len(rules.PLANETS)
    for i in range(len(names) - n + 1):
        if tuple(names[i:i + n]) == rules.PLANETS:
            names[i:i + n] = [f"{rules.PLANETS[0]}–{rules.PLANETS[-1]}"]
            break
    return join(names)


def order(name: str) -> int:
    return rules.POINT_ORDER.index(name)


def orb(lon_a: float, lon_b: float, angle: int) -> float:
    return abs(abs(difference(lon_a, lon_b)) - angle)


# --- R14 ----------------------------------------------------------------------------

def crosses_sign(lon_a: float, lon_b: float, angle: int) -> bool:
    """True when the distance in signs does not match the aspect; never for
    an aspect that is not a whole number of signs."""
    if angle not in rules.SIGN_DISTANCE:
        return False
    d = abs(sign_index(lon_a) - sign_index(lon_b)) % 12
    return min(d, 12 - d) != rules.SIGN_DISTANCE[angle]


# --- R1 figures ---------------------------------------------------------------------

@dataclass(frozen=True)
class Group:
    members: Tuple[str, ...]   # in point order

    @property
    def name(self) -> str:
        return "/".join(self.members)

    @property
    def key(self) -> Tuple[int, ...]:
        return tuple(order(m) for m in self.members)


@dataclass(frozen=True)
class Leg:
    a: Group
    b: Group
    angle: int
    orb: float
    pair: Tuple[str, str]      # the points the orb is measured between
    crosses: bool              # R14, for that pair


@dataclass(frozen=True)
class Figure:
    kind: str
    groups: Tuple[Group, ...]  # in point order
    legs: Tuple[Leg, ...]
    apex: Optional[Group] = None   # T-square, yod: the apex; kite: the opposition point

    @property
    def widest(self) -> float:
        return max(leg.orb for leg in self.legs)


def figure_groups(lons: Dict[str, float]) -> List[Group]:
    """Steps A and B: the R1 points joined into groups (chains of points
    within the limit), DSC and IC dropped unless grouped with another point."""
    names = [n for n in rules.POINT_ORDER if n in lons and n in rules.FIGURE_POINTS]
    parent = {n: n for n in names}

    def root(n):
        while parent[n] != n:
            n = parent[n]
        return n

    limit = rules.FIGURE_GROUP_ARCMIN / 60
    for a, b in itertools.combinations(names, 2):
        if abs(difference(lons[a], lons[b])) <= limit:
            parent[root(b)] = root(a)
    members: Dict[str, List[str]] = {}
    for n in names:
        members.setdefault(root(n), []).append(n)
    groups = [Group(tuple(sorted(m, key=order))) for m in members.values()]
    groups = [g for g in groups if not set(g.members) <= set(rules.FIGURE_GROUPED_ONLY)]
    return sorted(groups, key=lambda g: g.key)


def _no_leg(p: str, q: str) -> bool:
    return p in rules.FIGURE_NO_LEG_POINTS and q in rules.FIGURE_NO_LEG_POINTS


def leg(a: Group, b: Group, angle: int, lons: Dict[str, float]) -> Optional[Leg]:
    """The leg between two groups: the least orb between any of their points
    (step C pairs left out), or None beyond the limit."""
    best = None
    for p in a.members:
        for q in b.members:
            if _no_leg(p, q):
                continue
            o = orb(lons[p], lons[q], angle)
            if best is None or o < best[0]:
                best = (o, p, q)
    limit = rules.FIGURE_QUINCUNX_ARCMIN if angle == rules.QUINCUNX else rules.FIGURE_ORB_ARCMIN
    if best is None or best[0] > limit / 60:
        return None
    o, p, q = best
    return Leg(a, b, angle, o, (p, q), crosses_sign(lons[p], lons[q], angle))


def find_figures(lons: Dict[str, float]) -> List[Figure]:
    """Every figure the definitions allow, before steps D and E."""
    groups = figure_groups(lons)
    cache: Dict[Tuple[Group, Group, int], Optional[Leg]] = {}

    def L(x: Group, y: Group, angle: int) -> Optional[Leg]:
        if x.key > y.key:
            x, y = y, x
        if (x, y, angle) not in cache:
            cache[(x, y, angle)] = leg(x, y, angle, lons)
        return cache[(x, y, angle)]

    def sort(gs):
        return tuple(sorted(gs, key=lambda g: g.key))

    found: List[Figure] = []
    for trio in itertools.combinations(groups, 3):
        trines = [L(x, y, rules.TRINE) for x, y in itertools.combinations(trio, 2)]
        if all(trines):
            found.append(Figure(rules.GRAND_TRINE, sort(trio), tuple(trines)))
        for c in trio:
            a, b = (g for g in trio if g != c)
            opp, s1, s2 = L(a, b, rules.OPPOSITION), L(a, c, rules.SQUARE), L(b, c, rules.SQUARE)
            if opp and s1 and s2:
                found.append(Figure(rules.T_SQUARE, sort(trio), (opp, s1, s2), c))
            tri, x1, x2 = L(a, b, rules.TRINE), L(a, c, rules.SEXTILE), L(b, c, rules.SEXTILE)
            if tri and x1 and x2:
                found.append(Figure(rules.SMALL_GRAND_TRINE, sort(trio), (tri, x1, x2), c))
            sx, q1, q2 = L(a, b, rules.SEXTILE), L(a, c, rules.QUINCUNX), L(b, c, rules.QUINCUNX)
            if sx and q1 and q2:
                found.append(Figure(rules.YOD, sort(trio), (sx, q1, q2), c))
    for four in itertools.combinations(groups, 4):
        for (a, c), (b, d) in (((four[0], four[1]), (four[2], four[3])),
                               ((four[0], four[2]), (four[1], four[3])),
                               ((four[0], four[3]), (four[1], four[2]))):
            o1, o2 = L(a, c, rules.OPPOSITION), L(b, d, rules.OPPOSITION)
            if not (o1 and o2):
                continue
            sides = ((a, b), (b, c), (c, d), (d, a))
            squares = [L(x, y, rules.SQUARE) for x, y in sides]
            if all(squares):
                found.append(Figure(rules.GRAND_CROSS, sort(four), (o1, o2, *squares)))
            links = [L(x, y, rules.SEXTILE) or L(x, y, rules.TRINE) for x, y in sides]
            if all(links) and sorted(l.angle for l in links) == [60, 60, 120, 120]:
                found.append(Figure(rules.MYSTIC_RECTANGLE, sort(four), (o1, o2, *links)))
        for d in four:
            trio = [g for g in four if g != d]
            trines = [L(x, y, rules.TRINE) for x, y in itertools.combinations(trio, 2)]
            if not all(trines):
                continue
            for x in trio:
                y, z = (g for g in trio if g != x)
                opp, s1, s2 = L(d, x, rules.OPPOSITION), L(d, y, rules.SEXTILE), L(d, z, rules.SEXTILE)
                if opp and s1 and s2:
                    found.append(Figure(rules.KITE, sort(four), (*trines, opp, s1, s2), d))
    return found


def select(found: Iterable[Figure]) -> List[Figure]:
    """Steps D and E, in report order (rules.FIGURE_TYPES)."""
    kept: List[Figure] = []
    for kind in rules.FIGURE_TYPES:
        same = sorted((f for f in found if f.kind == kind),
                      key=lambda f: (f.widest, tuple(g.key for g in f.groups)))
        chosen: List[Figure] = []
        for f in same:
            if any(len(set(f.groups) & set(k.groups)) >= len(f.groups) - 1 for k in chosen):
                continue
            chosen.append(f)
        kept += chosen
    return [f for f in kept
            if not any(f.kind in rules.FIGURE_CONTAINS.get(big.kind, ())
                       and set(f.groups) <= set(big.groups) for big in kept)]


def figures(lons: Dict[str, float]) -> List[Figure]:
    """R1: the figures to report."""
    return select(find_figures(lons))


def empty_leg(point: str, lon: float, cusps: Sequence[float]) -> Tuple[str, int]:
    """(position, house) opposite the apex of a T-square. The degree is the apex's
    own, as position() writes it, so that adding 180° cannot change the arcminute."""
    sign = rules.SIGNS[(sign_index(lon) + 6) % 12]
    house = rules.EMPTY_LEG_AXIS_HOUSE.get(point) or house_of(normalize(lon + 180.0), tuple(cusps))
    return f"{arc(normalize(lon) % 30.0)} {sign}", house


def stelliums(signs: Dict[str, int], houses: Dict[str, int]):
    """([(sign, planets)], [(house, planets)]) with at least STELLIUM_MIN planets."""
    def collect(where: Dict[str, int], keys):
        out = []
        for key in keys:
            names = tuple(p for p in rules.PLANETS if where.get(p) == key)
            if len(names) >= rules.STELLIUM_MIN:
                out.append((key, names))
        return out
    return collect(signs, range(12)), collect(houses, range(1, 13))


# --- R2 asteroid contacts ------------------------------------------------------------

@dataclass(frozen=True)
class Contact:
    asteroid: str
    number: int
    target: str
    angle: int
    orb: float
    crosses: bool


def asteroid_inputs(rows: Iterable[AsteroidRow]) -> List[Tuple[str, int, float]]:
    """(name, MPC number, longitude) of each asteroid with a position, once;
    not the large asteroids, which are factors (R16)."""
    big = set(rules.BIG_ASTEROIDS.values())
    seen, out = set(), []
    for r in rows:
        key = r.entry.number if r.entry.number is not None else r.entry.name
        if r.status == ASTEROID_OK and key not in seen and r.entry.number not in big:
            seen.add(key)
            out.append((r.entry.name, r.entry.number, r.lon))
    return out


def _contact_key(c: Contact):
    return written_minutes(c.orb), order(c.target), c.asteroid, c.number


def asteroid_contacts(targets: Dict[str, float],
                      found: Iterable[Tuple[str, int, float]]) -> List[Contact]:
    """Every contact allowed by R2, sorted by written orb, point and name."""
    out = []
    for name, number, lon in found:
        for target in rules.POINT_ORDER:
            if target not in targets:
                continue
            for angle, allowed in rules.ASTEROID_TARGETS.items():
                if target not in allowed:
                    continue
                limit = (rules.ASTEROID_CONJUNCTION_ARCMIN if angle == rules.CONJUNCTION
                         else rules.ASTEROID_ASPECT_ARCMIN) / 60
                o = orb(lon, targets[target], angle)
                if o <= limit:
                    out.append(Contact(name, number, target, angle, o,
                                       crosses_sign(lon, targets[target], angle)))
    return sorted(out, key=_contact_key)


# --- R16 the large asteroids, R17 minor aspects ------------------------------------------

@dataclass(frozen=True)
class AspectHit:
    """An aspect in the fact sheet's names; label is the source of the line."""
    a: str
    b: str
    angle: int
    orb: float
    applying: bool
    label: str          # "beräknat", "R16" or "R17"


def applying(lon_a: float, speed_a: float, lon_b: float, speed_b: float, angle: int) -> bool:
    """True if the orb decreases with time, from the points' speeds; an orb
    that does not change counts as separating (as in natal.aspects)."""
    s = difference(lon_b, lon_a)
    separation_rate = ((s > 0) - (s < 0)) * (speed_b - speed_a)
    gap = abs(s) - angle
    return ((gap > 0) - (gap < 0)) * separation_rate < 0


def _aspects(lons: Dict[str, float], speeds: Dict[str, float], label: str,
             wanted, limits) -> List[AspectHit]:
    """Every pair of ASPECT_POINTS present that wanted(a, b) accepts, at the
    first aspect within limits(a, b) (angle -> arcminutes)."""
    names = [n for n in rules.ASPECT_POINTS if n in lons]
    out = []
    for a, b in itertools.combinations(names, 2):
        if a in rules.NO_ASPECT_POINTS and b in rules.NO_ASPECT_POINTS:
            continue
        if not wanted(a, b):
            continue
        for angle, minutes in limits(a, b).items():
            o = orb(lons[a], lons[b], angle)
            if o <= minutes / 60:
                out.append(AspectHit(a, b, angle, o,
                                     applying(lons[a], speeds[a], lons[b], speeds[b], angle), label))
                break
    return out


def asteroid_aspects(lons: Dict[str, float], speeds: Dict[str, float]) -> List[AspectHit]:
    """R16: the major aspects of every pair with a large asteroid in it."""
    def limits(a, b):
        luminary = a in rules.LUMINARIES or b in rules.LUMINARIES
        return {k: v[1] if luminary else v[0] for k, v in rules.MAJOR_ORB_ARCMIN.items()}
    return _aspects(lons, speeds, "R16",
                    lambda a, b: a in rules.BIG_ASTEROIDS or b in rules.BIG_ASTEROIDS, limits)


def minor_aspects(lons: Dict[str, float], speeds: Dict[str, float]) -> List[AspectHit]:
    """R17: the minor aspects of every pair."""
    limits = {k: rules.MINOR_ORB_ARCMIN for k in rules.MINOR_ASPECTS}
    return _aspects(lons, speeds, "R17", lambda a, b: True, lambda a, b: limits)


# --- R3 axes and cusps -----------------------------------------------------------------

@dataclass(frozen=True)
class Boundary:
    target: str      # "IC", "kusp 5"
    orb: float
    side: str        # "före", "efter" or "på"


def boundaries(name: str, lon: float, axes: Dict[str, float],
               cusps: Sequence[float]) -> List[Boundary]:
    targets = [(axis, axes[axis]) for axis in rules.AXES]
    targets += [(f"kusp {h}", cusps[h - 1]) for h in range(1, 13) if h not in rules.AXIS_CUSPS]
    exempt = rules.AXIS_EXEMPT.get(name, ())
    found = []
    for index, (target, where) in enumerate(targets):
        if target in exempt:
            continue
        d = difference(lon, where)
        if abs(d) <= rules.BOUNDARY_ARCMIN / 60:
            side = "före" if d < 0 else "efter" if d > 0 else "på"
            found.append((written_minutes(d), index, Boundary(target, abs(d), side)))
    return [b for _, _, b in sorted(found, key=lambda f: f[:2])]


def boundary_text(b: Boundary) -> str:
    return f"{arc(b.orb)} {b.side} {b.target}"


# --- R4 the Sun --------------------------------------------------------------------------

def sun_proximity(planet: str, lon: float, sun: float) -> Optional[str]:
    if planet not in rules.SUN_PROXIMITY_PLANETS:
        return None
    distance = abs(difference(lon, sun))
    for name, minutes in rules.SUN_PROXIMITY:
        if distance <= minutes / 60:
            return name
    return None


# --- R5 speed ---------------------------------------------------------------------------------

def speed_ratio(name: str, speed: float) -> Optional[Fraction]:
    """|speed| truncated to whole arcseconds, over the mean (exact), or None."""
    mean = rules.MEAN_SPEEDS.get(name)
    if mean is None:
        return None
    d, m, s = truncate_dms(abs(speed))
    return Fraction(d * 3600 + m * 60 + s, 3600) / mean


def speed_class(ratio: Optional[Fraction]) -> Optional[str]:
    if ratio is None:
        return None
    for name, below in rules.SPEED_CLASSES:
        if ratio < below:
            return name
    return None


def ratio_text(ratio: Fraction) -> str:
    """Truncated to two decimals: '0,41'."""
    hundredths = math.floor(ratio * 100)
    return f"{hundredths // 100},{hundredths % 100:02d}"


def station_text(s: Optional[Station]) -> str:
    if s is None:
        return f"ingen inom {rules.STATION_SEARCH_DAYS} dygn"
    when = "efter" if s.after else "före"
    turns = "retrograd" if s.turns_retrograde else "direkt"
    return f"{s.days} dygn {when} födelsen, där planeten blir {turns}"


# --- R6 dignity ---------------------------------------------------------------------------------

def dignities(planet: str, sign: int) -> List[str]:
    opposite = (sign + 6) % 12
    found = []
    if rules.RULERS[sign] == planet:
        found.append(rules.DOMICILE)
    if rules.RULERS[opposite] == planet:
        found.append(rules.DETRIMENT)
    if rules.EXALTATIONS.get(planet) == sign:
        found.append(rules.EXALTATION)
    if rules.EXALTATIONS.get(planet) == opposite:
        found.append(rules.FALL)
    return found


# --- R7 balance ---------------------------------------------------------------------------------

def element_of(sign: int) -> str:
    return rules.ELEMENTS[sign % 4]


def modality_of(sign: int) -> str:
    return rules.MODALITIES[sign % 3]


def polarity_of(sign: int) -> str:
    return rules.POLARITY[element_of(sign)]


@dataclass(frozen=True)
class Balance:
    elements: Dict[str, Tuple[str, ...]]
    modalities: Dict[str, Tuple[str, ...]]
    polarities: Dict[str, Tuple[str, ...]]


def balance(signs: Dict[str, int]) -> Balance:
    planets = [p for p in rules.PLANETS if p in signs]

    def by(names, of):
        return {n: tuple(p for p in planets if of(signs[p]) == n) for n in names}
    polarities = tuple(dict.fromkeys(rules.POLARITY.values()))
    return Balance(by(rules.ELEMENTS, element_of), by(rules.MODALITIES, modality_of),
                   by(polarities, polarity_of))


def hemispheres(houses: Dict[str, int]) -> List[Tuple[str, Tuple[str, ...]]]:
    return [(name, tuple(p for p in rules.PLANETS if houses.get(p) in hs))
            for name, hs in rules.HEMISPHERES]


# --- R8 rulers -----------------------------------------------------------------------------------

def chain(start: str, sign: int, planet_signs: Dict[str, int]):
    """(path, endpoint): the rulers from start until one returns. The
    endpoint is the loop it ends in, from its first planet in point order;
    one planet is a final dispositor (in its own sign)."""
    path = [start]
    while True:
        nxt = rules.RULERS[sign]
        if nxt in path:
            loop = path[path.index(nxt):]
            first = min(range(len(loop)), key=lambda i: order(loop[i]))
            if nxt != path[-1]:
                path.append(nxt)
            return tuple(path), tuple(loop[first:] + loop[:first])
        path.append(nxt)
        sign = planet_signs[nxt]


def endpoints(planet_signs: Dict[str, int]):
    """[(endpoint, planets whose chain ends there)], by the endpoint's first planet."""
    found: Dict[Tuple[str, ...], List[str]] = {}
    for p in rules.PLANETS:
        if p in planet_signs:
            found.setdefault(chain(p, planet_signs[p], planet_signs)[1], []).append(p)
    return sorted(((end, tuple(ps)) for end, ps in found.items()), key=lambda e: order(e[0][0]))


def endpoint_text(end: Tuple[str, ...]) -> str:
    if len(end) == 1:
        return f"slutdispositor {end[0]} (eget tecken)"
    return "sluten krets " + "–".join(end)


def mutual_receptions(planet_signs: Dict[str, int]) -> List[Tuple[str, str]]:
    planets = [p for p in rules.PLANETS if p in planet_signs]
    return [(a, b) for a, b in itertools.combinations(planets, 2)
            if rules.RULERS[planet_signs[a]] == b and rules.RULERS[planet_signs[b]] == a]


def intercepted(cusps: Sequence[float]) -> List[Tuple[int, int]]:
    """[(sign, house)] for each sign that holds no cusp."""
    taken = {sign_index(c) for c in cusps}
    return [(s, house_of(30.0 * s, tuple(cusps))) for s in range(12) if s not in taken]


def house_rulers(cusps: Sequence[float]) -> List[Tuple[int, int, str]]:
    return [(h, sign_index(c), rules.RULERS[sign_index(c)]) for h, c in enumerate(cusps, 1)]


def ruled_houses(planet: str, cusps: Sequence[float]):
    """(houses whose cusp sign the planet rules, intercepted signs it rules)."""
    houses = tuple(h for h, _, r in house_rulers(cusps) if r == planet)
    signs = tuple(s for s, _ in intercepted(cusps) if rules.RULERS[s] == planet)
    return houses, signs


# --- R9 midpoint ---------------------------------------------------------------------------------

def asc_mc_midpoint(asc: float, mc: float) -> float:
    return normalize(asc + difference(mc, asc) / 2)


def midpoint_contacts(mid: float, lons: Dict[str, float]):
    """[(factor, orb, R14 flag)] in conjunction with the midpoint."""
    found = []
    for name in rules.MIDPOINT_POINTS:
        if name not in lons:
            continue
        o = abs(difference(lons[name], mid))
        if o <= rules.MIDPOINT_ARCMIN / 60:
            found.append((name, o, crosses_sign(lons[name], mid, rules.CONJUNCTION)))
    return sorted(found, key=lambda f: (written_minutes(f[1]), order(f[0])))


# --- R11-R13 ---------------------------------------------------------------------------------------

def is_day(sun_house: int) -> bool:
    return sun_house in rules.DAY_HOUSES


def sect_of(planet: str, sun: float, mercury: float) -> Optional[str]:
    if planet in rules.DAY_PLANETS:
        return "dag"
    if planet in rules.NIGHT_PLANETS:
        return "natt"
    if planet == "Merkurius":
        return "dag" if normalize(sun - mercury) < rules.MERCURY_DAY_BELOW else "natt"
    return None


def in_joy(planet: str, house: int) -> bool:
    return rules.JOYS.get(planet) == house


def house_type(house: int) -> str:
    for name, houses in rules.HOUSE_TYPES:
        if house in houses:
            return name
    raise ValueError(house)


# --- R18 focal points ---------------------------------------------------------------------------------

@dataclass(frozen=True)
class Tight:
    hit: AspectHit                       # a before b in point order
    merged: Optional[Tuple[str, int]]    # (DSC or IC, the mirrored angle) written with it


def tight_aspects(hits: Iterable[AspectHit]) -> List[Tight]:
    """R18: the aspects with an exact orb of at most FOCUS_ORB_ARCMIN, each
    pair once, the first point in point order; X–DSC beside X–ASC (and X–IC
    beside X–MC) as an addition to that line. Sorted by written orb, then
    by the points in point order."""
    limit = rules.FOCUS_ORB_ARCMIN / 60
    pairs: Dict[frozenset, AspectHit] = {}
    for h in hits:
        if h.orb > limit:
            continue
        if order(h.a) > order(h.b):
            h = AspectHit(h.b, h.a, h.angle, h.orb, h.applying, h.label)
        pairs.setdefault(frozenset((h.a, h.b)), h)

    def merged_into(h: AspectHit) -> Optional[AspectHit]:
        """The X–ASC (X–MC) line that an X–DSC (X–IC) hit is written with."""
        for axis, main in rules.FOCUS_MERGED_AXES.items():
            if axis in (h.a, h.b):
                x = h.b if h.a == axis else h.a
                other = pairs.get(frozenset((x, main)))
                if other is not None and rules.SOUTH_NODE_MIRROR.get(other.angle) == h.angle:
                    return other
        return None

    additions = {}
    for h in pairs.values():
        main = merged_into(h)
        if main is not None:
            axis = h.a if h.a in rules.FOCUS_MERGED_AXES else h.b
            additions[frozenset((main.a, main.b))] = (axis, h.angle)
    out = [Tight(h, additions.get(k)) for k, h in pairs.items() if merged_into(h) is None]
    return sorted(out, key=lambda t: (written_minutes(t.hit.orb), order(t.hit.a), order(t.hit.b)))


def planet_aspect_counts(hits: Iterable[AspectHit]) -> List[Tuple[str, int]]:
    """R18: for each of PLANETS, its aspects from the aspect computation with
    another of PLANETS; by count (descending), then in point order."""
    counts = {p: 0 for p in rules.PLANETS}
    for h in hits:
        if h.label == "beräknat" and h.a in counts and h.b in counts:
            counts[h.a] += 1
            counts[h.b] += 1
    return sorted(counts.items(), key=lambda c: (-c[1], order(c[0])))


def missing_and_alone(signs: Dict[str, int]):
    """R18: ([elements, modalities, polarities without a planet],
    [(the one with a single planet, that planet)]), counted as in R7."""
    b = balance(signs)
    missing, alone = [], []
    for groups in (b.elements, b.modalities, b.polarities):
        for name, planets in groups.items():
            if not planets:
                missing.append(name)
            elif len(planets) == 1:
                alone.append((name, planets[0]))
    return missing, alone


# --- the "Regler" section -----------------------------------------------------------------------------

# --- R19 houses -----------------------------------------------------------------------------------

def house_sizes(cusps: Sequence[float]) -> List[float]:
    """The arc from each cusp to the next, across 0° where it lies between."""
    return [normalize(cusps[(i + 1) % 12] - cusps[i]) for i in range(12)]


def house_points(house: int, names: Iterable[str], houses: Dict[str, int]) -> List[str]:
    """The names in the house, in point order; a name without a house is left out."""
    return sorted((n for n in names if houses.get(n) == house), key=order)


def intercepted_in(house: int, cusps: Sequence[float]) -> List[int]:
    """The signs intercepted in the house, in the order the zodiac passes them from its cusp."""
    signs = [s for s, h in intercepted(cusps) if h == house]
    return sorted(signs, key=lambda s: normalize(30.0 * s - cusps[house - 1]))


def signs_on_cusps(cusps: Sequence[float]) -> List[Tuple[int, Tuple[int, ...]]]:
    """[(sign, houses)] for each sign on more than one cusp, in zodiac order."""
    found: Dict[int, List[int]] = {}
    for h, c in enumerate(cusps, 1):
        found.setdefault(sign_index(c), []).append(h)
    return [(s, tuple(hs)) for s, hs in sorted(found.items()) if len(hs) > 1]


def rulers_at_home(cusps: Sequence[float], houses: Dict[str, int]) -> List[Tuple[int, str]]:
    """[(house, ruler)] where the ruler of the cusp sign stands in that house."""
    return [(h, r) for h, _, r in house_rulers(cusps) if houses[r] == h]


def house_exchanges(cusps: Sequence[float], houses: Dict[str, int]) -> List[Tuple[int, int]]:
    """[(x, y)], x < y: the ruler of each cusp stands in the other house; each pair once."""
    where = {h: houses[r] for h, _, r in house_rulers(cusps)}
    return [(x, y) for x, y in itertools.combinations(range(1, 13), 2)
            if where[x] == y and where[y] == x]


def empty_houses(houses: Dict[str, int]) -> List[int]:
    """The houses without any of the planets."""
    taken = {houses[p] for p in rules.PLANETS}
    return [h for h in range(1, 13) if h not in taken]


# --- R20 moon phase ------------------------------------------------------------------------------

def moon_phase(sun: float, moon: float) -> Tuple[float, str]:
    """(angle Moon - Sun mod 360, phase in Swedish), the phase from natal.chart."""
    angle = normalize(moon - sun)
    return angle, rules.MOON_PHASE_NAMES[PHASE_NAMES[phase_index(angle)]]


# --- R21 morning or evening star ------------------------------------------------------------------

def star_text(lon: float, sun: float) -> str:
    """'aftonstjärna, 18°53′ öster om Solen': the elongation planet - Sun in (-180, 180]."""
    e = difference(lon, sun)
    if e == 0:
        return rules.WITH_THE_SUN
    if e < 0:
        return f"{rules.MORNING_STAR}, {arc(e)} väster om Solen"
    return f"{rules.EVENING_STAR}, {arc(e)} öster om Solen"


# --- R22 degree 0 or 29 ---------------------------------------------------------------------------

def edge_degree(lon: float) -> Optional[int]:
    """The degree within the sign, as position() writes it, if it is 0 or 29."""
    d = truncate_dms(normalize(lon) % 30.0)[0]
    return d if d in rules.EDGE_DEGREES else None


# --- R23 fixed stars ------------------------------------------------------------------------

@dataclass(frozen=True)
class StarContact:
    star: str
    target: str
    orb: float
    side: str        # "före", "efter" or "på": where the target stands, as in R3
    crosses: bool    # R14


def fixed_star_contacts(targets: Dict[str, float], stars: Dict[str, float]) -> List[StarContact]:
    """R23: every star within the limit of a target, in conjunction on longitude.
    Sorted by target in point order, then written orb, then rules.FIXED_STARS."""
    limit = rules.FIXED_STAR_ORB_ARCMIN / 60
    found = []
    for target in rules.FIXED_STAR_TARGETS:
        if target not in targets:
            continue
        for index, (star, _) in enumerate(rules.FIXED_STARS):
            if star not in stars:
                continue
            d = difference(targets[target], stars[star])
            if abs(d) <= limit:
                side = "före" if d < 0 else "efter" if d > 0 else "på"
                found.append(((order(target), written_minutes(d), index),
                              StarContact(star, target, abs(d), side,
                                          crosses_sign(targets[target], stars[star],
                                                       rules.CONJUNCTION))))
    return [c for _, c in sorted(found, key=lambda f: f[0])]


def fixed_star_text(c: StarContact) -> str:
    """'Regulus 0°34′ före', with R14 when the star stands in another sign."""
    return (f"{c.star} {arc(c.orb)} {c.side}"
            + (", över teckengräns (R14)" if c.crosses else ""))


def rules_lines() -> List[str]:
    """One line per rule, every value read from natal.rules."""
    planets = f"{rules.PLANETS[0]}–{rules.PLANETS[-1]}"
    a = rules.ASPECT_NAMES
    figure_points = [p for p in rules.FIGURE_POINTS if p not in rules.FIGURE_GROUPED_ONLY]
    definitions = "; ".join(f"{k}: {rules.FIGURE_DEFINITIONS[k]}" for k in rules.FIGURE_TYPES)
    contains = "; ".join(f"{join(small)} i {big}" for big, small in rules.FIGURE_CONTAINS.items())
    r1 = (f"R1 Figurer: punkterna {names_text(figure_points)}, samt "
          f"{join(rules.FIGURE_GROUPED_ONLY)} när de ingår i en grupp med en annan punkt. "
          f"Vinklar ur longituderna, varje ben högst {arcmin_text(rules.FIGURE_ORB_ARCMIN)}, "
          f"kvinkunxerna i en {rules.YOD} högst {arcmin_text(rules.FIGURE_QUINCUNX_ARCMIN)}. "
          f"A: punkter inom {arcmin_text(rules.FIGURE_GROUP_ARCMIN)} bildar en grupp (kedjevis); "
          f"ett ben mäts från den gruppunkt som ger minst orb. "
          f"B: {join(rules.FIGURE_GROUPED_ONLY)} tas sedan bort om de inte ingår i en grupp. "
          f"C: inga par av axlarna ({join(rules.FIGURE_NO_LEG_POINTS)} sinsemellan) räknas "
          f"när ett bens orb bestäms. "
          f"Definitioner: {definitions}. "
          f"D: av figurer av samma typ som delar alla punkter utom en behålls de med "
          f"snävast vidaste ben, i tur och ordning. "
          f"E: en figur inom en större redovisas inte separat ({contains}). "
          f"Stellium: minst {rules.STELLIUM_MIN} av {planets} i samma tecken eller samma hus.")
    groups: Dict[Tuple[str, ...], List[str]] = {}
    for angle, targets in rules.ASTEROID_TARGETS.items():
        groups.setdefault(targets, []).append(a[angle])
    parts = []
    for targets, names in groups.items():
        limit = (rules.ASTEROID_CONJUNCTION_ARCMIN if names == [a[rules.CONJUNCTION]]
                 else rules.ASTEROID_ASPECT_ARCMIN)
        parts.append(f"{join(names)} högst {arcmin_text(limit)} mot {names_text(targets)}")
    r2 = ("R2 Asteroidkontakter: " + "; ".join(parts) + ". Bara rader med position; "
          "en asteroid i flera grupper räknas en gång.")
    cusps = join([str(h) for h in rules.AXIS_CUSPS])
    exempt = "; ".join(f"{axis} inte mot {join(others)}" for axis, others in rules.AXIS_EXEMPT.items())
    r3 = (f"R3 Axel- och husgränser: faktor högst {arcmin_text(rules.BOUNDARY_ARCMIN)} från "
          f"{join(rules.AXES)} eller en huskusp, med avstånd och sida. Kusparna {cusps} "
          f"räknas som axlar och redovisas en gång. {exempt}.")
    r4 = (f"R4 Solnärhet för {join(rules.SUN_PROXIMITY_PLANETS)}, på longitud: "
          + ", ".join(f"{n} högst {arcmin_text(m)}" for n, m in rules.SUN_PROXIMITY)
          + "; bara den snävaste.")
    means = ", ".join(f"{p} {decimal_text(m)}" for p, m in rules.MEAN_SPEEDS.items())
    classes = ", ".join(f"{n} under {decimal_text(v)}×" for n, v in rules.SPEED_CLASSES)
    r5 = (f"R5 Hastighet: kvoten |fart| / medelvärde, med farten trunkerad till hela "
          f"bågsekunder; {classes}; bara en klass. Medelvärden i grader per dygn: {means}. "
          f"Närmaste station för {join(rules.STATION_BODIES)}: sökning inom "
          f"±{rules.STATION_SEARCH_DAYS} dygn med steg på ett dygn, förfinad till "
          f"{rules.STATION_PRECISION_HOURS} timme; antal hela dygn, före eller efter födelsen, "
          f"och om planeten blir retrograd eller direkt.")
    rulers = ", ".join(f"{s} {r}" for s, r in zip(rules.SIGNS, rules.RULERS))
    exalted = ", ".join(f"{p} {rules.SIGNS[s]}" for p, s in rules.EXALTATIONS.items())
    without = [p for p in rules.PLANETS if p not in rules.EXALTATIONS]
    r6 = (f"R6 Värdighet: {rules.DOMICILE} enligt moderna härskare ({rulers}), "
          f"{rules.DETRIMENT} i motsatt tecken; {rules.EXALTATION} enligt traditionen "
          f"({exalted}), {rules.FALL} i motsatt tecken; {join(without)} har ingen "
          f"{rules.EXALTATION}.")
    elements = "; ".join(f"{e}: {join([s for i, s in enumerate(rules.SIGNS) if element_of(i) == e])}"
                         for e in rules.ELEMENTS)
    modalities = "; ".join(f"{m}: {join([s for i, s in enumerate(rules.SIGNS) if modality_of(i) == m])}"
                           for m in rules.MODALITIES)
    polarity = "; ".join(f"{join([e for e in rules.ELEMENTS if rules.POLARITY[e] == p])} {p}"
                         for p in dict.fromkeys(rules.POLARITY.values()))
    halves = "; ".join(f"{n} hus {', '.join(map(str, hs))}" for n, hs in rules.HEMISPHERES)
    r7 = (f"R7 Element, modalitet och polaritet för {planets} utan viktning; ASC och MC "
          f"redovisas separat. Element ({elements}). Modalitet ({modalities}). "
          f"Polaritet: {polarity}. Hemisfärer efter hus: {halves}.")
    r8 = ("R8 Härskare enligt tabellen i R6: per hus efter kuspens tecken, och för varje "
          "inneslutet tecken (ett tecken utan kusp). Härskarkedjor fram till slutdispositor "
          "(planet i eget tecken) eller sluten krets; alla ändpunkter redovisas. Ömsesidig "
          "reception: två planeter i varandras tecken.")
    r9 = (f"R9 ASC/MC-mittpunkten (den kortare bågen): konjunktion högst "
          f"{arcmin_text(rules.MIDPOINT_ARCMIN)} med {names_text(rules.MIDPOINT_POINTS)}.")
    r10 = f"R10 Inte med i version {rules.RULES_VERSION}: {join(rules.NOT_INCLUDED)}."
    day = rules.DAY_HOUSES
    r11 = (f"R11 Sekt: dagfödd om Solen står i hus {day[0]}–{day[-1]}. Dag: "
           f"{join(rules.DAY_PLANETS)}; natt: {join(rules.NIGHT_PLANETS)}; Merkurius hör till "
           f"dagen om (Solen − Merkurius) mod 360 < {rules.MERCURY_DAY_BELOW}, annars till natten.")
    r12 = "R12 Glädje: " + ", ".join(f"{p} hus {h}" for p, h in rules.JOYS.items()) + "."
    r13 = "R13 Husens typ: " + "; ".join(f"{n} {', '.join(map(str, hs))}" for n, hs in rules.HOUSE_TYPES) + "."
    never = [a[k] for k in sorted(rules.MAJOR_ASPECTS + rules.MINOR_ASPECTS)
             if k not in rules.SIGN_DISTANCE]
    r14 = ("R14 Aspekt över teckengräns flaggas när teckenavståndet inte är "
           + ", ".join(f"{a[k]} {v}" for k, v in sorted(rules.SIGN_DISTANCE.items()))
           + f"; {join(never)} flaggas aldrig; gäller alla aspekter och kontakter i faktaarket.")
    pairs, seen = [], set()
    for v in rules.MAJOR_ASPECTS + rules.MINOR_ASPECTS:
        w = rules.SOUTH_NODE_MIRROR.get(v)
        if w is not None and v not in seen:
            seen.update((v, w))
            pairs.append(f"{a[v]} ↔ {a[w]}")
    unmirrored = [a[k] for k in sorted(rules.MAJOR_ASPECTS + rules.MINOR_ASPECTS)
                  if k not in rules.SOUTH_NODE_MIRROR]
    r15 = (f"R15 Sydnoden = Nordnoden + {rules.SOUTH_NODE_OFFSET}°; en aspekt med vinkeln v mot "
           f"Nordnoden gäller också Sydnoden med vinkeln 180° − v, med samma orb och riktning, "
           f"och skrivs med den: {', '.join(pairs)}. {join(unmirrored).capitalize()} speglas "
           f"inte. Gäller alla aspektlistor, i båda blocken; R14 prövas för det speglade paret.")
    big = join(list(rules.BIG_ASTEROIDS))
    numbers = join([str(n) for n in rules.BIG_ASTEROIDS.values()])
    lum = " eller ".join(rules.LUMINARIES)
    orbs = {}
    for k, limits in rules.MAJOR_ORB_ARCMIN.items():
        orbs.setdefault(limits, []).append(a[k])
    orb_text = ", ".join(f"{join(names)} högst {arcmin_text(plain)} ({arcmin_text(lum_)} om "
                         f"{lum} ingår)" for (plain, lum_), names in orbs.items())
    axes = join(rules.NO_ASPECT_POINTS)
    r16 = (f"R16 Stora asteroider: {big} (MPC {numbers} i asteroidlistan) räknas som faktorer "
           f"i aspektberäkningen, mot varandra, de andra faktorerna samt DSC och IC. Orb: "
           f"{orb_text}; gränsen inklusiv. Applicerande eller separerande ur farterna. De ingår inte i "
           f"figurerna (R1), asteroidkontakterna (R2) eller ASC/MC-mittpunkten (R9); "
           f"positionen står i asteroidtabellen i bilagan.")
    minor = join([f"{a[k]} {k}°" for k in rules.MINOR_ASPECTS])
    r17 = (f"R17 Mindre aspekter: {minor}, högst {arcmin_text(rules.MINOR_ORB_ARCMIN)} "
           f"({rules.MINOR_ORB_SOURCE}; samma om {lum} ingår), gränsen inklusiv. Mellan alla faktorer, {big} inräknade, "
           f"samt DSC och IC; "
           f"{axes} aspekterar inte varandra. Applicerande eller separerande ur farterna. "
           f"De ingår inte i figurerna (R1).")
    houses = dict(rules.HOUSE_TYPES)[rules.FOCUS_HOUSE_TYPE]
    merged = join([f"{axis} med {main}" for axis, main in rules.FOCUS_MERGED_AXES.items()])
    r18 = (f"R18 Tyngdpunkter: en sammanställning av det som redan beräknats, utan vikter eller "
           f"poäng. Solen, Månen och ASC. Horoskopets härskare (ASC-tecknets härskare enligt "
           f"R6) och MC:s härskare, med position, hus, rörelse, värdighet (R6), solnärhet (R4) "
           f"och ömsesidig reception (R8) om någon. Snäva aspekter mellan faktorerna med exakt "
           f"orb högst {arcmin_text(rules.FOCUS_ORB_ARCMIN)}, stora (beräknat och R16) och "
           f"mindre (R17) var för sig, utan asteroidkontakterna (R2); varje par en gång, med "
           f"den första punkten i punktordningen; {merged} skrivna som tillägg med speglingen "
           f"i R15. Antalet stora aspekter (beräknat) för var och en av {planets} mot de andra; "
           f"0 betyder utan stora aspekter mot andra planeter. Planeter i {rules.FOCUS_HOUSE_TYPE} "
           f"({', '.join(map(str, houses))}). Element, modaliteter och polariteter som saknas "
           f"eller har en enda planet, räknat som i R7.")
    others = names_text(list(rules.HOUSE_OTHER_POINTS))
    r19 = (f"R19 Hus, för varje hus i det hussystem horoskopet använder: kuspens position och "
           f"husets storlek (nästa kusp − kuspen, trunkerad); kuspens härskare enligt R6 med tecken "
           f"och hus, retrograd om den är det och dess värdighet (R6) om den har någon; "
           f"planeterna ({planets}) och övriga punkter ({others}) i huset, i punktordning, "
           f"{big} bara med position; inneslutna tecken (R8) med härskare och dess hus, i den "
           f"ordning zodiaken passerar dem från kuspen. Dessutom tecken på mer än en kusp, "
           f"härskare i eget hus (kuspens härskare står i huset), ömsesidigt husutbyte (två hus "
           f"vars kusphärskare står i varandras hus; varje par en gång, lägsta husnummer först) "
           f"och hus utan planeter.")
    phases = ", ".join(f"{rules.MOON_PHASE_NAMES[n]} från {(PHASE_START + 45 * i) % 360:g}°"
                       for i, n in enumerate(PHASE_NAMES))
    r20 = (f"R20 Månfas: vinkeln (Månen − Solen) mod 360, skriven trunkerad; åtta faser om "
           f"45°: {phases}. En gräns hör till fasen som börjar där. Redovisas i blocken för "
           f"{join(rules.MOON_PHASE_BLOCKS)}.")
    r21 = (f"R21 Morgon- eller aftonstjärna för {join(rules.STAR_PLANETS)}: elongationen "
           f"planeten − Solen på longitud, i −180…+180°. Negativ: {rules.MORNING_STAR} (står "
           f"väster om Solen och går upp före den); positiv: {rules.EVENING_STAR} (står öster om "
           f"Solen och går ner efter den); exakt 0: {rules.WITH_THE_SUN}. Avståndet skrivs "
           f"trunkerat. R21 säger ingenting om huruvida planeten syns.")
    degrees = " eller ".join(f"{d}°" for d in rules.EDGE_DEGREES)
    not_edge = [f for f in rules.FACTORS if f not in rules.EDGE_POINTS]
    r22 = (f"R22 Grad {degrees}: när den trunkerade graden i tecknet är "
           f"{' eller '.join(str(d) for d in rules.EDGE_DEGREES)}, för "
           f"{names_text(list(rules.EDGE_POINTS))}; Sydnoden i Nordnodens block. Inte för "
           f"{names_text(not_edge)}.")
    stars = join([f"{n} ({d.lstrip(',')})" for n, d in rules.FIXED_STARS])
    r23 = (f"R23 Fixstjärnor: {stars}, ur sefstars.txt efter beteckningen. Bara konjunktion och "
           f"bara longitud (ingen latitud, deklination, parallell eller paran), högst "
           f"{arcmin_text(rules.FIXED_STAR_ORB_ARCMIN)}, gränsen inklusiv, mot "
           f"{names_text(rules.FIXED_STAR_TARGETS)}. Orben skrivs trunkerad, med före, efter "
           f"eller på som i R3 (faktorn står före eller efter stjärnan); sorterat efter orb, "
           f"sedan i ordningen ovan. Egna rader för "
           + join([f"{join(v)} i blocket för {k}" for k, v in rules.COMPANIONS.items()])
           + ". En rad står bara när någon stjärna är inom gränsen.")
    return [r1, r2, r3, r4, r5, r6, r7, r8, r9, r10, r11, r12, r13, r14, r15, r16, r17, r18,
            r19, r20, r21, r22, r23]


# --- the document -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Header:
    alias: str
    local: str          # '1970-01-01 00:00 CET (UTC+1)'
    utc: str            # '1969-12-31 23:00 UTC'
    place: str
    coordinates: str
    timezone: str
    app: str            # 'AstroNatal 0.1.0'

    @classmethod
    def from_summary(cls, alias: str, summary: Dict[str, object], app: str) -> "Header":
        return cls(alias, f"{summary['local']} {summary['abbreviation']} ({summary['offset']})",
                   str(summary["utc"]), str(summary["place"]), str(summary["coordinates"]),
                   str(summary["timezone"]), app)


HOUSE_SYSTEM_NOTE = "Placidus är odefinierat på den här latituden"
# Points that follow the houses and turn about once a day: no speed is shown.
HOUSE_POINTS = (rules.FORTUNE, rules.VERTEX) + rules.AXES


@dataclass(frozen=True)
class _Sky:
    lons: Dict[str, float]
    speeds: Dict[str, float]
    houses: Dict[str, int]
    cusps: Tuple[float, ...]
    stations: Dict[str, Station]
    missing: Dict[str, str]          # a large asteroid without a position: why
    stars: Dict[str, float] = field(default_factory=dict)   # R23, by star name


def _sky(c: Chart, asteroid_rows: Sequence[AsteroidRow] = ()) -> _Sky:
    lons, speeds, houses = {}, {}, {}
    for p in list(c.rows) + list(c.angles.values()):
        name = rules.CHART_NAMES.get(p.name)
        if name is None:
            continue
        lons[name], speeds[name], houses[name] = p.lon, p.speed, p.house
    south = normalize(lons[rules.NORTH_NODE] + rules.SOUTH_NODE_OFFSET)
    lons[rules.SOUTH_NODE], speeds[rules.SOUTH_NODE] = south, speeds[rules.NORTH_NODE]
    houses[rules.SOUTH_NODE] = house_of(south, c.cusps)
    stations = {rules.CHART_NAMES[k]: v for k, v in c.stations.items()}
    missing = {}
    for name, number in rules.BIG_ASTEROIDS.items():
        row = next((r for r in asteroid_rows if r.entry.number == number), None)
        if row is None:
            missing[name] = "asteroidlistan saknas" if not asteroid_rows else "saknas i asteroidlistan"
        elif row.status != ASTEROID_OK:
            missing[name] = rules.STATUS_NAMES.get(row.status, row.status)
        else:
            lons[name], speeds[name], houses[name] = row.lon, row.speed, row.house
    return _Sky(lons, speeds, houses, tuple(c.cusps), stations, missing, dict(c.fixed_stars))


def _label(text: str, label: str) -> str:
    return f"{text} ({label})"


def _r14(crosses: bool) -> str:
    return "; över teckengräns (R14)" if crosses else ""


def _computed(rows) -> List[AspectHit]:
    """The aspect computation's rows, in the fact sheet's names."""
    return [AspectHit(rules.CHART_NAMES[r.a], rules.CHART_NAMES[r.b], r.aspect.angle, r.orb,
                      r.applying, "beräknat") for r in rows]


def _aspect_text(own: str, other: str, r: AspectHit, sky: _Sky) -> str:
    """'Solen sextil Nordnoden, orb …, applicerande (beräknat)', with R14 and R15."""
    angle = r.angle
    motion = rules.APPLYING if r.applying else rules.SEPARATING
    text = (f"{own} {rules.ASPECT_NAMES[angle]} {other}, orb {arc(r.orb)}, {motion} ({r.label})"
            + _r14(crosses_sign(sky.lons[own], sky.lons[other], angle)))
    if angle in rules.SOUTH_NODE_MIRROR and rules.NORTH_NODE in (own, other):
        first = rules.SOUTH_NODE if own == rules.NORTH_NODE else own
        second = rules.SOUTH_NODE if other == rules.NORTH_NODE else other
        mirror = rules.SOUTH_NODE_MIRROR[angle]
        text += (f"; alltså {first} {rules.ASPECT_NAMES[mirror]} {second} (R15)"
                 + _r14(crosses_sign(sky.lons[first], sky.lons[second], mirror)))
    return text


def _aspect_lines(hits: Iterable[AspectHit], own_names, sky: _Sky) -> List[str]:
    """The aspects of a block's points, sorted by written orb."""
    found = []
    for r in hits:
        a, b = r.a, r.b
        if a in own_names:
            own, other = a, b
        elif b in own_names:
            own, other = b, a
        else:
            continue
        found.append(((written_minutes(r.orb), order(other), order(own)),
                      _aspect_text(own, other, r, sky)))
    return [t for _, t in sorted(found, key=lambda f: f[0])]


def _contact_text(c: Contact, own_first: bool) -> str:
    asteroid = f"{md(c.asteroid)} (MPC {c.number})"
    left, right = (c.target, asteroid) if own_first else (asteroid, c.target)
    return (f"{left} {rules.ASPECT_NAMES[c.angle]} {right}, orb {arc(c.orb)} (R2)"
            + _r14(c.crosses))


def _list(title: str, items: List[str], label: str, none: str = "inga") -> List[str]:
    if not items:
        return [f"- {title}: {none} ({label})"]
    return [f"- {title} ({label}):"] + [f"  - {item}" for item in items]


def _tight_text(t: Tight, sky: _Sky) -> str:
    h = t.hit
    text = _aspect_text(h.a, h.b, h, sky)
    if t.merged is not None:
        axis, angle = t.merged
        x = h.b if h.a in rules.FOCUS_MERGED_AXES.values() else h.a
        text += (f"; alltså {x} {rules.ASPECT_NAMES[angle]} {axis} (R18)"
                 + _r14(crosses_sign(sky.lons[x], sky.lons[axis], angle)))
    return text


def _ruler_line(title: str, axis: str, sky: _Sky) -> str:
    sign = sign_index(sky.lons[axis])
    ruler = rules.RULERS[sign]
    lon = sky.lons[ruler]
    parts = [f"{ruler} ({axis} i {rules.SIGNS[sign]}), {position(lon)}, hus {sky.houses[ruler]}, "
             f"{'retrograd' if sky.speeds[ruler] < 0 else 'direkt'}",
             f"värdighet {join(dignities(ruler, sign_index(lon))) or 'ingen'}"]
    near = sun_proximity(ruler, lon, sky.lons["Solen"])
    if near:
        parts.append(near)
    planet_signs = {p: sign_index(sky.lons[p]) for p in rules.PLANETS}
    for a, b in mutual_receptions(planet_signs):
        if ruler in (a, b):
            parts.append(f"ömsesidig reception med {b if a == ruler else a}")
    return f"- {title}: {'; '.join(parts)} (R18)"


def _focus(sky: _Sky, majors: List[AspectHit], minors: List[AspectHit]) -> List[str]:
    out = ["### Tyngdpunkter", ""]
    sun, moon, asc = (sky.lons[n] for n in ("Solen", "Månen", rules.ASC))
    out.append(f"- Solen, Månen och ASC: Solen {position(sun)}, hus {sky.houses['Solen']}; "
               f"Månen {position(moon)}, hus {sky.houses['Månen']}; ASC {position(asc)} (R18)")
    out.append(_ruler_line("Horoskopets härskare", rules.ASC, sky))
    out.append(_ruler_line("MC:s härskare", rules.MC, sky))
    limit = arcmin_text(rules.FOCUS_ORB_ARCMIN)
    out += _list(f"Snäva stora aspekter, högst {limit}",
                 [_tight_text(t, sky) for t in tight_aspects(majors)], "R18")
    out += _list(f"Snäva mindre aspekter, högst {limit}",
                 [_tight_text(t, sky) for t in tight_aspects(minors)], "R18")
    counts = planet_aspect_counts(majors)
    out.append("- Stora aspekter mellan planeterna: "
               + ", ".join(f"{p} {n}" for p, n in counts) + " (R18)")
    out.append("- Utan stora aspekter mot andra planeter: "
               + (join([p for p, n in counts if n == 0]) or "inga") + " (R18)")
    houses = dict(rules.HOUSE_TYPES)[rules.FOCUS_HOUSE_TYPE]
    angular = [(h, [p for p in rules.PLANETS if sky.houses[p] == h]) for h in houses]
    out.append("- Planeter i hörnhus: "
               + ("; ".join(f"hus {h}: {join(ps)}" for h, ps in angular if ps) or "inga") + " (R18)")
    missing, alone = missing_and_alone({p: sign_index(sky.lons[p]) for p in rules.PLANETS})
    out.append(f"- Element, modalitet och polaritet: saknas: {join(missing) or 'inga'}; ensam: "
               + (join([f"{n} ({p})" for n, p in alone]) or "inga") + " (R18)")
    return out + [""]


def _conditions(ruler: str, sky: _Sky) -> str:
    """', retrograd' and ', <dignity>' (R6), each only when it applies."""
    found = dignities(ruler, sign_index(sky.lons[ruler]))
    return (", retrograd" if sky.speeds[ruler] < 0 else "") + (f", {join(found)}" if found else "")


def _house_ruler(ruler: str, sky: _Sky) -> str:
    """'Pluto, retrograd, i Jungfrun i hus 12'."""
    return (f"{ruler}{_conditions(ruler, sky)}, i {rules.SIGNS[sign_index(sky.lons[ruler])]} "
            f"i hus {sky.houses[ruler]}")


def _houses(sky: _Sky) -> List[str]:
    out = ["### Hus", ""]
    sizes = house_sizes(sky.cusps)
    for h, cusp in enumerate(sky.cusps, 1):
        ruler = rules.RULERS[sign_index(cusp)]
        planets = join(house_points(h, rules.PLANETS, sky.houses)) or "inga"
        others = join(house_points(h, rules.HOUSE_OTHER_POINTS, sky.houses)) or "inga"
        inside = "".join(f"; innesluter {rules.SIGNS[s]}, härskare "
                         f"{_house_ruler(rules.RULERS[s], sky)}"
                         for s in intercepted_in(h, sky.cusps))
        out.append(f"- Hus {h} (kusp {position(cusp)}, {arc(sizes[h - 1])}): härskare "
                   f"{_house_ruler(ruler, sky)}; planeter: {planets}; övriga: {others}{inside} (R19)")
    two = "; ".join(f"{rules.SIGNS[s]} (hus {join([str(h) for h in hs])})"
                    for s, hs in signs_on_cusps(sky.cusps))
    out.append(f"- Tecken på två kuspar: {two or 'inga'} (R19)")
    home = "; ".join(f"hus {h} ({r})" for h, r in rulers_at_home(sky.cusps, sky.houses))
    out.append(f"- Härskare i eget hus: {home or 'inga'} (R19)")
    swaps = "; ".join(f"hus {x} och hus {y}" for x, y in house_exchanges(sky.cusps, sky.houses))
    out.append(f"- Ömsesidigt husutbyte: {swaps or 'inga'} (R19)")
    empty = join([str(h) for h in empty_houses(sky.houses)])
    out.append(f"- Hus utan planeter: {empty or 'inga'} (R19)")
    return out


def _empty_leg_text(f: Figure, sky: _Sky) -> str:
    """'; tomt ben: 10°10′ Väduren, hus 7' for a T-square, otherwise nothing."""
    if f.kind != rules.T_SQUARE:
        return ""
    point = f.apex.members[0]
    where, house = empty_leg(point, sky.lons[point], sky.cusps)
    group = f" (mittemot {point})" if len(f.apex.members) > 1 else ""
    return f"; tomt ben: {where}, hus {house}{group}"


def _structure(sky: _Sky, day: bool, majors: List[AspectHit] = (),
               minors: List[AspectHit] = ()) -> List[str]:
    planet_signs = {p: sign_index(sky.lons[p]) for p in rules.PLANETS}
    planet_houses = {p: sky.houses[p] for p in rules.PLANETS}
    out = ["## 3. Horoskopets struktur", ""] + _focus(sky, list(majors), list(minors))
    out += ["### Figurer", ""]
    found = figures(sky.lons)
    if not found:
        out.append("- Figurer: inga (R1)")
    for f in found:
        legs = "; ".join(
            f"{l.a.name} {rules.ASPECT_NAMES[l.angle]} {l.b.name} {arc(l.orb)}"
            + (f" (mätt {l.pair[0]}–{l.pair[1]})" if len(l.a.members) + len(l.b.members) > 2 else "")
            + (" över teckengräns (R14)" if l.crosses else "")
            for l in f.legs)
        apex = ""
        if f.apex is not None:
            apex = f"; {'spets' if f.kind in rules.FIGURE_APEX else 'oppositionspunkt' if f.kind == rules.KITE else 'sextilpunkt'} {f.apex.name}"
        kind = f.kind[0].upper() + f.kind[1:]
        out.append(f"- {kind}: {', '.join(g.name for g in f.groups)}{apex}; ben: {legs}; "
                   f"vidaste ben {arc(f.widest)}{_empty_leg_text(f, sky)} (R1)")
    by_sign, by_house = stelliums(planet_signs, planet_houses)
    out += ["", "### Stellium", ""]
    out.append(f"- Stellium i tecken: "
               + ("; ".join(f"{rules.SIGNS[s]}: {join(ps)}" for s, ps in by_sign) or "inga") + " (R1)")
    out.append(f"- Stellium i hus: "
               + ("; ".join(f"hus {h}: {join(ps)}" for h, ps in by_house) or "inga") + " (R1)")
    out += ["", "### Härskare", ""]
    for end, reached in endpoints(planet_signs):
        out.append(f"- Ändpunkt: {endpoint_text(end)}; nås från {join(reached)} (R8)")
    mutual = mutual_receptions(planet_signs)
    out.append("- Ömsesidig reception: "
               + ("; ".join(f"{a} och {b}" for a, b in mutual) or "ingen") + " (R8)")
    inside = intercepted(sky.cusps)
    out.append("- Inneslutna tecken: "
               + ("; ".join(f"{rules.SIGNS[s]} i hus {h} (härskare {rules.RULERS[s]})"
                            for s, h in inside) or "inga") + " (R8)")
    out += [""] + _houses(sky)
    out += ["", "### Element, modalitet och polaritet", ""]
    b = balance(planet_signs)
    for title, groups in (("Element", b.elements), ("Modalitet", b.modalities),
                          ("Polaritet", b.polarities)):
        parts = [f"{k} {len(v)}" + (f" ({join(v)})" if v else "") for k, v in groups.items()]
        out.append(f"- {title}: {'; '.join(parts)} (R7)")
    for axis in (rules.ASC, rules.MC):
        s = sign_index(sky.lons[axis])
        out.append(f"- {axis} i {rules.SIGNS[s]}: {element_of(s)}, {modality_of(s)}, "
                   f"{polarity_of(s)} (R7)")
    out += ["", "### Hemisfärer", ""]
    for name, ps in hemispheres(planet_houses):
        hs = dict(rules.HEMISPHERES)[name]
        out.append(f"- {name.capitalize()} (hus {hs[0]}–{hs[-1]}): {len(ps)}"
                   + (f" ({join(ps)})" if ps else "") + " (R7)")
    out += ["", "### Sekt", ""]
    out.append(f"- {'Dagfödd' if day else 'Nattfödd'}: Solen i hus {sky.houses['Solen']} (R11)")
    out += ["", "### ASC/MC-mittpunkten", ""]
    mid = asc_mc_midpoint(sky.lons[rules.ASC], sky.lons[rules.MC])
    out.append(f"- Mittpunkt: {position(mid)} (R9)")
    contacts = [f"{n} konjunktion mittpunkten, orb {arc(o)} (R9)" + _r14(x)
                for n, o, x in midpoint_contacts(mid, sky.lons)]
    out += _list("Konjunktioner", contacts, "R9")
    return out


def _block(name: str, sky: _Sky, day: bool, majors: List[AspectHit], minors: List[AspectHit],
           contacts: List[Contact]) -> List[str]:
    out = [f"### {name}", ""]
    big = name in rules.BIG_ASTEROIDS
    if name in sky.missing:
        return out + [f"- Position: ingen, {sky.missing[name]} (R16)"]
    lon = sky.lons[name]
    planet = name in rules.PLANETS
    axis = name in (rules.ASC, rules.MC)
    if axis:
        out.append(f"- Position: {position(lon)} (beräknat)")
    else:
        out.append(f"- Position: {position(lon)}, hus {sky.houses[name]} (beräknat)")
    for companion in rules.COMPANIONS.get(name, ()):
        where = position(sky.lons[companion])
        if companion == rules.SOUTH_NODE:
            out.append(f"- {companion}: {where}, hus {sky.houses[companion]} (R15)")
        else:
            out.append(f"- {companion}: {where} (beräknat)")
    for point in (name,) + rules.COMPANIONS.get(name, ()):
        degree = edge_degree(sky.lons[point]) if point in rules.EDGE_POINTS else None
        if degree is not None:
            title = "Grad" if point == name else f"Grad, {point}"
            out.append(f"- {title}: {degree}° i tecknet (R22)")
    if planet or big or name in (rules.NORTH_NODE, rules.LILITH, rules.CHIRON):
        speed = sky.speeds[name]
        out.append(f"- Rörelse: {'retrograd' if speed < 0 else 'direkt'}, "
                   f"{format_angle(speed, seconds=True)} per dygn (beräknat)")
    ratio = speed_ratio(name, sky.speeds[name])
    if ratio is not None:
        cls = speed_class(ratio) or "ingen hastighetsklass"
        out.append(f"- Hastighet: {ratio_text(ratio)} × medel ({decimal_text(rules.MEAN_SPEEDS[name])}° "
                   f"per dygn), {cls} (R5)")
    if name in rules.STATION_BODIES:
        out.append(f"- Närmaste station: {station_text(sky.stations.get(name))} (R5)")
    sign = sign_index(lon)
    if planet:
        out.append(f"- Värdighet: {join(dignities(name, sign)) or 'ingen'} (R6)")
    if name in rules.CLASSICAL:
        sect = sect_of(name, sky.lons["Solen"], sky.lons["Merkurius"])
        chart_sect = "dag" if day else "natt"
        state = "i sekt" if sect == chart_sect else "inte i sekt"
        out.append(f"- Sekt: {sect}planet i ett {'dag' if day else 'natt'}fött horoskop, {state} (R11)")
        joy = rules.JOYS[name]
        if in_joy(name, sky.houses[name]):
            out.append(f"- Glädje: i sin glädje (hus {joy}) (R12)")
        else:
            out.append(f"- Glädje: inte i sin glädje (glädjehus {joy}) (R12)")
    if not axis:
        h = sky.houses[name]
        out.append(f"- Hus {h}: {house_type(h)} (R13)")
    axes = {a: sky.lons[a] for a in rules.AXES}
    found = boundaries(name, lon, axes, sky.cusps)
    out.append(f"- Axel- och husgräns: {'; '.join(boundary_text(b) for b in found) or 'ingen'} (R3)")
    if name in rules.SUN_PROXIMITY_PLANETS:
        near = sun_proximity(name, lon, sky.lons["Solen"])
        distance = arc(abs(difference(lon, sky.lons["Solen"])))
        out.append(f"- Solnärhet: {near or 'ingen'}, {distance} från Solen (R4)")
    if name in rules.STAR_PLANETS:
        out.append(f"- Morgon- eller aftonstjärna: {star_text(lon, sky.lons['Solen'])} (R21)")
    if name in rules.MOON_PHASE_BLOCKS:
        angle, phase = moon_phase(sky.lons["Solen"], sky.lons["Månen"])
        out.append(f"- Månfas: {arc(angle)}, {phase} (R20)")
    if planet:
        houses, signs = ruled_houses(name, sky.cusps)
        parts = [f"hus {h} (kusp i {rules.SIGNS[sign_index(sky.cusps[h - 1])]})" for h in houses]
        parts += [f"inneslutet {rules.SIGNS[s]} i hus {house_of(30.0 * s, sky.cusps)}" for s in signs]
        out.append(f"- Härskar över: {'; '.join(parts) or 'inga hus'} (R8)")
    ruler = rules.RULERS[sign]
    if ruler == name:
        out.append(f"- Härskare: {name} själv, i eget tecken (R8)")
    else:
        out.append(f"- Härskare: {ruler}, i {rules.SIGNS[sign_index(sky.lons[ruler])]} i hus "
                   f"{sky.houses[ruler]} (R8)")
    planet_signs = {p: sign_index(sky.lons[p]) for p in rules.PLANETS}
    path, end = chain(name, sign, planet_signs)
    out.append(f"- Härskarkedja: {' → '.join(path)}; ändpunkt {endpoint_text(end)} (R8)")
    own = (name,) + rules.COMPANIONS.get(name, ())
    out += _list("Aspekter", _aspect_lines(majors, own, sky), "R16" if big else "beräknat")
    out += _list("Mindre aspekter", _aspect_lines(minors, own, sky), "R17")
    if not big:
        mine = [c for c in contacts if c.target in own]
        out += _list(f"Asteroider kring {name}", [_contact_text(c, True) for c in mine
                                                   if c.angle == rules.CONJUNCTION], "R2")
        out += _star_lines(own, sky)
        out += _list("Asteroidaspekter", [_contact_text(c, True) for c in mine
                                           if c.angle != rules.CONJUNCTION], "R2")
    return out


def _star_lines(own: Sequence[str], sky: _Sky) -> List[str]:
    """R23: one line per point of the block with a star within the limit,
    'Fixstjärnor, DSC: …' for a companion; nothing when there is none."""
    targets = {n: sky.lons[n] for n in own if n in sky.lons}
    found = fixed_star_contacts(targets, sky.stars)
    out = []
    for point in own:
        mine = [fixed_star_text(c) for c in found if c.target == point]
        if mine:
            title = "Fixstjärnor" if point == own[0] else f"Fixstjärnor, {point}"
            out.append(f"- {title}: {'; '.join(mine)} (R23)")
    return out


def _appendix(sky: _Sky, asteroid_rows: Sequence[AsteroidRow]) -> List[str]:
    out = ["## 6. Bilaga", "", "### Positioner (beräknat)", "",
           "| Punkt | Position | Longitud | Hus | Fart per dygn |", "|---|---|---|---|---|"]
    for name in rules.POINT_ORDER:
        if name in rules.BIG_ASTEROIDS:
            continue          # in the asteroid table below
        house = "–" if name in rules.AXES else str(sky.houses[name])
        speed = ("–" if name in HOUSE_POINTS
                 else format_angle(sky.speeds[name], seconds=True))
        out.append(f"| {name} | {position(sky.lons[name])} | {arc(sky.lons[name])} | {house} | "
                   f"{speed} |")
    out += ["", "### Huskuspar (beräknat)", "", "| Hus | Position | Longitud |", "|---|---|---|"]
    for h, cusp in enumerate(sky.cusps, 1):
        out.append(f"| {h} | {position(cusp)} | {arc(cusp)} |")
    out += ["", f"### Asteroider, {len(asteroid_rows)} rader (beräknat)", "",
            "| Nr | Grupp | Namn | MPC | Position | Hus | R | Status |",
            "|---|---|---|---|---|---|---|---|"]
    for r in asteroid_rows:
        e = r.entry
        number = str(e.number) if e.number is not None else "–"
        if r.status == ASTEROID_OK:
            cells = (position(r.lon), str(r.house), "R" if r.retrograde else "")
        else:
            cells = ("–", "–", "")
        status = rules.STATUS_NAMES.get(r.status, r.status)
        out.append(f"| {e.order} | {md(e.group_name)} | {md(e.name)} | {number} | "
                   f"{' | '.join(cells)} | {status} |")
    return out


def render(c: Chart, asteroid_rows: Sequence[AsteroidRow], header: Header) -> str:
    """The whole fact sheet as Markdown (UTF-8 text, LF line ends)."""
    sky = _sky(c, asteroid_rows)
    day = is_day(sky.houses["Solen"])
    system = c.house_system + (f" ({HOUSE_SYSTEM_NOTE}; Porphyry används)"
                               if c.house_system == PORPHYRY else "")
    title = f"# Faktaark: {md(header.alias)}" if header.alias else "# Faktaark"
    out = [title, "", "## 1. Huvud", ""]
    out += [f"- Alias: {md(header.alias) or '–'}", f"- Lokal tid: {md(header.local)}",
            f"- UTC: {md(header.utc)}", f"- Ort: {md(header.place)}",
            f"- Koordinater: {md(header.coordinates)}", f"- Tidszon: {md(header.timezone)}",
            f"- Hussystem: {system}", f"- Regelversion: {rules.RULES_VERSION}",
            f"- App: {md(header.app)}", ""]
    out += ["## 2. Regler", ""] + [f"- {line}" for line in rules_lines()] + [""]
    found = natal_aspects.compute(c)
    majors = _computed(found.planet + found.other) + asteroid_aspects(sky.lons, sky.speeds)
    minors = minor_aspects(sky.lons, sky.speeds)
    out += _structure(sky, day, majors, minors) + [""]
    targets = {n: sky.lons[n] for n in rules.POINT_ORDER if n in sky.lons}
    contacts = asteroid_contacts(targets, asteroid_inputs(asteroid_rows))
    out += ["## 4. Faktorer", ""]
    for name in rules.FACTORS:
        out += _block(name, sky, day, majors, minors, contacts) + [""]
    out += ["## 5. Asteroidkontakter", ""]
    if not asteroid_rows:
        out += ["- Asteroidlistan saknas; inga kontakter prövade (R2)", ""]
    else:
        conj = [c_ for c_ in contacts if c_.angle == rules.CONJUNCTION]
        rest = [c_ for c_ in contacts if c_.angle != rules.CONJUNCTION]
        out += _list("Konjunktioner", [_contact_text(c_, False) for c_ in conj], "R2") + [""]
        out += _list("Övriga aspekter", [_contact_text(c_, False) for c_ in rest], "R2") + [""]
    out += _appendix(sky, asteroid_rows)
    return "\n".join(out) + "\n"
