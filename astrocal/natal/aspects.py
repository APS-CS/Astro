"""Natal chart, step 2: aspects (natal specification steps 2-3, section 1).

The five major aspects between the planets and the points, with astro-seek's
orbs (core.aspects), whether they apply or separate, and astro-seek's order
and names, derived from its export of the reference chart.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from ..core.angles import difference, truncate_dms
from ..core.aspects import ASPECTS, Aspect, orb_limit
from .chart import Chart, Point

PLANETS = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus",
           "Neptune", "Pluto")
AXES = ("ASC", "DSC", "MC", "IC")
# The mean node and Lilith, as astro-seek by default; the true ones are not used.
POINTS = PLANETS + ("Node (M)", "Lilith (M)", "Chiron", "Fortune", "Vertex") + AXES
LUMINARIES = frozenset({"Sun", "Moon"})

# --- astro-seek's order (section 1.5) -----------------------------------------
# "Other aspects" come in blocks, one per head point, in this order.
HEAD_ORDER = ("ASC", "DSC", "MC", "IC", "Node (M)", "Lilith (M)", "Chiron", "Fortune", "Vertex")
# Within a block, lines follow the other point in this order. The axes come
# in a different order here (ASC, MC, IC, DSC: the Fortune block).
PARTNER_ORDER = PLANETS + ("Node (M)", "Lilith (M)", "Chiron", "Fortune", "Vertex",
                           "ASC", "MC", "IC", "DSC")
# Which point of a pair is the head: the one listed first here. Attested:
# Fortune before the axes and Chiron; the axes before Node, Lilith and
# Chiron; Node, Lilith, Chiron in that order.
# OPEN (specification 1.5, decision F4): the place of Fortune-Vertex, and
# Vertex's precedence over the axes and Node/Lilith/Chiron and the order of
# its block, are not attested in the 1970 file. They are derived from
# astro-seek's exports A and B (tests/natal/fixtures/astroseek_2000a_natal.txt
# and _2000b_) when delivered; until then Vertex follows Fortune, after it.
HEAD_PRECEDENCE = ("Fortune", "Vertex", "ASC", "DSC", "MC", "IC", "Node (M)", "Lilith (M)", "Chiron")

# Names as written in the lines: a point is named differently as the head
# ("North Node Sextile Sun") and as the other point ("MC Trine Node").
HEAD_NAMES = {"ASC": "Ascendant", "Node (M)": "North Node", "Lilith (M)": "Lilith"}
PARTNER_NAMES = {"ASC": "Ascendant", "Node (M)": "Node", "Lilith (M)": "Lilith"}

MINUTE = "’"  # astro-seek's minute mark (U+2019), as in the rest of the export


def match(lon_a: float, lon_b: float, luminary: bool) -> Optional[Tuple[Aspect, float]]:
    """The aspect between two longitudes and its exact orb, or None.

    At most one aspect can match: two limits add to at most 20°, and the
    nearest aspects are 30° apart.
    """
    separation = abs(difference(lon_a, lon_b))
    for aspect in ASPECTS:
        orb = abs(separation - aspect.angle)
        if orb <= orb_limit(aspect, luminary):
            return aspect, orb
    return None


def _sign(x: float) -> int:
    return (x > 0) - (x < 0)


def applying(a: Point, b: Point, aspect: Aspect) -> bool:
    """True if the orb decreases with time, from the points' own speeds
    (section 1.4). An orb that does not change counts as separating; that
    case is not attested at astro-seek (decision F5)."""
    s = difference(b.lon, a.lon)
    separation_rate = _sign(s) * (b.speed - a.speed)
    orb_rate = _sign(abs(s) - aspect.angle) * separation_rate
    return orb_rate < 0


@dataclass(frozen=True)
class AspectRow:
    a: str            # chart names ("Node (M)"), a is the head
    b: str
    aspect: Aspect
    orb: float        # exact, degrees
    applying: bool
    planets: bool     # in "Planet aspects" (both are planets)

    @property
    def a_name(self) -> str:
        return self.a if self.planets else HEAD_NAMES.get(self.a, self.a)

    @property
    def b_name(self) -> str:
        return self.b if self.planets else PARTNER_NAMES.get(self.b, self.b)

    @property
    def motion(self) -> str:
        return "Applying" if self.applying else "Separating"

    def orb_text(self, minute_mark: str = "′") -> str:
        """'0°03′', truncated."""
        d, m, _ = truncate_dms(self.orb)
        return f"{d}°{m:02d}{minute_mark}"

    def line(self) -> str:
        """'Sun Square Moon (Orb: 0°03’, Separating)', as astro-seek writes it."""
        return (f"{self.a_name} {self.aspect.noun} {self.b_name} "
                f"(Orb: {self.orb_text(MINUTE)}, {self.motion})")


@dataclass(frozen=True)
class Aspects:
    planet: Tuple[AspectRow, ...]   # "Planet aspects:"
    other: Tuple[AspectRow, ...]    # "Other aspects:"


def head_and_partner(x: str, y: str) -> Tuple[str, str]:
    """(head, other point) for a pair that is not two planets."""
    if x in PLANETS:
        return y, x
    if y in PLANETS:
        return x, y
    return (x, y) if HEAD_PRECEDENCE.index(x) < HEAD_PRECEDENCE.index(y) else (y, x)


def _points(c: Chart) -> Dict[str, Point]:
    found = {p.name: p for p in c.rows if p.name in POINTS}
    found.update((k, v) for k, v in c.angles.items() if k in POINTS)
    return found


def compute(c: Chart) -> Aspects:
    """Every aspect of the chart, in astro-seek's order."""
    points = _points(c)
    names = [n for n in POINTS if n in points]
    planet, other = [], []
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            if x in AXES and y in AXES:
                continue  # the axes do not aspect each other
            both = x in PLANETS and y in PLANETS
            a, b = (x, y) if both else head_and_partner(x, y)
            found = match(points[a].lon, points[b].lon, bool({a, b} & LUMINARIES))
            if found is None:
                continue
            aspect, orb = found
            row = AspectRow(a, b, aspect, orb, applying(points[a], points[b], aspect), both)
            (planet if both else other).append(row)
    planet.sort(key=lambda r: (PLANETS.index(r.a), PLANETS.index(r.b)))
    other.sort(key=lambda r: (HEAD_ORDER.index(r.a), PARTNER_ORDER.index(r.b)))
    return Aspects(tuple(planet), tuple(other))
