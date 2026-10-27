"""Generic root finding on functions sampled on a uniform grid.

The search splits the time line at the zeros of f' so that f is strictly
monotone on every interval, then enumerates the target values strictly between
f at the interval ends. Each such target is crossed exactly once, so no
crossing can hide between samples; bisection then locates it.

Overview: find_turns() locates the zeros of f' (including pairs hidden inside
one grid step), and find_crossings() uses them to report every crossing.
"""
from __future__ import annotations

import math
from array import array
from dataclasses import dataclass
from typing import Callable, Iterable, Iterator, List, Optional, Sequence

TOL = 1e-6  # days
_INV_PHI = (math.sqrt(5.0) - 1.0) / 2.0


# --- angles -----------------------------------------------------------------

def unwrap(values: Iterable[float], period: float = 360.0) -> array:
    """Remove jumps larger than half a period between consecutive samples,
    so that e.g. 359° followed by 1° becomes 359°, 361°."""
    out = array("d")
    offset = 0.0
    prev: Optional[float] = None
    for v in values:
        if prev is not None:
            d = v - prev
            if d > period / 2:
                offset -= period
            elif d < -period / 2:
                offset += period
        out.append(v + offset)
        prev = v
    return out


def unwrap_near(raw: float, ref: float, period: float = 360.0) -> float:
    """Return raw shifted by whole periods to lie within half a period of ref."""
    return raw + period * round((ref - raw) / period)


# --- sampled function -------------------------------------------------------

class Series:
    """A function f(t) sampled on a uniform grid, with exact evaluators for f and f'.

    For angular functions (period not None) the grid values must already be
    unwrapped; exact evaluations are put on the branch of the grid sample at
    the start of the containing grid step.
    """

    def __init__(self, t0: float, step: float, values: Sequence[float],
                 derivs: Sequence[float], func: Callable[[float], float],
                 deriv: Callable[[float], float], period: Optional[float] = None):
        if len(values) != len(derivs) or len(values) < 2:
            raise ValueError("values and derivs must have equal length >= 2")
        self.t0 = t0
        self.step = step
        self.values = values
        self.derivs = derivs
        self.func = func
        self.deriv = deriv
        self.period = period

    def __len__(self) -> int:
        return len(self.values)

    def time(self, i: int) -> float:
        return self.t0 + i * self.step

    @property
    def t_end(self) -> float:
        return self.time(len(self) - 1)

    def index(self, t: float) -> int:
        """Index of the grid sample at the start of the step containing t."""
        return min(max(int((t - self.t0) / self.step), 0), len(self) - 1)

    def value(self, t: float) -> float:
        raw = self.func(t)
        if self.period is None:
            return raw
        return unwrap_near(raw, self.values[self.index(t)], self.period)


@dataclass(frozen=True)
class Turn:
    """A zero of f'. direction is +1 when f' goes from negative to positive
    (a minimum of f) and -1 when it goes from positive to negative."""
    t: float
    direction: int


@dataclass(frozen=True)
class Crossing:
    """f(t) == target; direction is +1 when f is rising, -1 when falling."""
    t: float
    target: float
    direction: int


# --- one-dimensional solvers ------------------------------------------------

def _positive(v: float) -> bool:
    # Zero counts as positive throughout, so sign tests are consistent.
    return v >= 0.0


def _bisect(g: Callable[[float], float], lo: float, hi: float, g_lo: float,
            tol: float) -> float:
    """Zero of g in [lo, hi], given that g(lo) and g(hi) differ in sign."""
    lo_pos = _positive(g_lo)
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if _positive(g(mid)) == lo_pos:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _golden_min(g: Callable[[float], float], a: float, b: float,
                tol: float) -> float:
    """Location of the minimum of a unimodal g on [a, b]."""
    c = b - _INV_PHI * (b - a)
    d = a + _INV_PHI * (b - a)
    gc, gd = g(c), g(d)
    while b - a > tol:
        if gc < gd:
            b, d, gd = d, c, gc
            c = b - _INV_PHI * (b - a)
            gc = g(c)
        else:
            a, c, gc = c, d, gd
            d = a + _INV_PHI * (b - a)
            gd = g(d)
    return 0.5 * (a + b)


# --- step 1 and 2: zeros of f' ----------------------------------------------

def _hidden_turns(s: Series, tol: float) -> List[Turn]:
    """Tangent guard: zeros of f' that come in a pair closer than one grid step.

    Such a pair leaves no sign change in the f' samples. It does leave a local
    extremum of f' on the grid; refining that extremum reveals whether f'
    actually crosses zero between the neighbouring samples. The first and last
    samples have no bracket and are not examined; callers keep reported events
    far from the window edges.
    """
    d = s.derivs
    found: List[Turn] = []
    for i in range(1, len(s) - 1):
        left, mid, right = d[i - 1], d[i], d[i + 1]
        # Only a minimum among non-negative samples can dip below zero, and
        # only a maximum among negative samples can rise above it.
        if mid - left < 0.0 <= right - mid and min(left, mid, right) >= 0.0:
            sign = 1.0
        elif mid - left > 0.0 >= right - mid and max(left, mid, right) < 0.0:
            sign = -1.0
        else:
            continue
        # Refine the extremum; if it has the opposite sign, f' has two zeros,
        # one on each side of it.
        a, b = s.time(i - 1), s.time(i + 1)
        t_ext = _golden_min(lambda t: sign * s.deriv(t), a, b, tol)
        d_ext = s.deriv(t_ext)
        if _positive(d_ext) == _positive(mid):
            continue
        first = 1 if _positive(d_ext) else -1
        found.append(Turn(_bisect(s.deriv, a, t_ext, left, tol), first))
        found.append(Turn(_bisect(s.deriv, t_ext, b, d_ext, tol), -first))
    return found


def find_turns(s: Series, tol: float = TOL) -> List[Turn]:
    """All zeros of f' in the series window, including hidden pairs."""
    d = s.derivs
    turns: List[Turn] = []
    # Step 1: sign changes between neighbouring samples, refined by bisection.
    for i in range(len(s) - 1):
        if _positive(d[i]) != _positive(d[i + 1]):
            t = _bisect(s.deriv, s.time(i), s.time(i + 1), d[i], tol)
            turns.append(Turn(t, 1 if _positive(d[i + 1]) else -1))
    # Step 2: pairs of zeros that leave no sign change on the grid.
    turns.extend(_hidden_turns(s, tol))
    turns.sort(key=lambda turn: turn.t)
    return turns


# --- steps 3 to 5: crossings of target values -------------------------------

def _targets(lo: float, hi: float, step: float,
             offsets: Sequence[float]) -> Iterator[float]:
    """Values step*k + r with lo < value < hi (strict), for r in offsets."""
    # A NaN or infinite bound would make the enumeration below never end.
    if not (math.isfinite(lo) and math.isfinite(hi)):
        raise ValueError(f"non-finite function values in search: {lo}, {hi}")
    for r in offsets:
        k = math.floor((lo - r) / step) + 1
        while True:
            m = step * k + r
            if m >= hi:
                break
            if m > lo:
                yield m
            k += 1


def _solve(s: Series, a: float, b: float, fa: float, m: float,
           tol: float) -> float:
    """Solve f(t) == m on [a, b], where f is monotone and m lies strictly
    between f(a) == fa and f(b)."""
    # The grid samples strictly inside (a, b) are monotone too: a binary
    # search over them narrows the bracket to one grid step, then bisect.
    lo_t, lo_v, hi_t = a, fa, b
    lo_side = _positive(fa - m)
    i, j = s.index(a) + 1, s.index(b)
    if s.time(j) >= b:
        j -= 1
    while i <= j:
        k = (i + j) // 2
        if _positive(s.values[k] - m) == lo_side:
            lo_t, lo_v, i = s.time(k), s.values[k], k + 1
        else:
            hi_t, j = s.time(k), k - 1
    return _bisect(lambda t: s.value(t) - m, lo_t, hi_t, lo_v - m, tol)


def find_crossings(s: Series, step: float, offsets: Iterable[float],
                   turns: Sequence[Turn], tol: float = TOL) -> List[Crossing]:
    """All t where f(t) == step*k + r for integer k and r in offsets.

    The turns split the window into intervals where f is strictly monotone.
    A target that equals f exactly at a turn (an extremum) is touched, not
    crossed, and is deliberately not reported: the inequalities are strict.
    Turns are located to within tol, so a target lying between f at the true
    extremum and f at the located turn is missed, as a pair of crossings less
    than tol apart (under 0.1 s at the default tolerance).
    """
    offsets = sorted(set(offsets))
    bounds = [s.t0] + [turn.t for turn in turns] + [s.t_end]
    crossings: List[Crossing] = []
    for a, b in zip(bounds, bounds[1:]):
        if b <= a:
            continue
        # Every target strictly between f(a) and f(b) is crossed exactly once.
        fa, fb = s.value(a), s.value(b)
        if fa == fb:
            continue
        direction = 1 if fb > fa else -1
        for m in _targets(min(fa, fb), max(fa, fb), step, offsets):
            crossings.append(Crossing(_solve(s, a, b, fa, m, tol), m, direction))
    crossings.sort(key=lambda c: c.t)
    return crossings
