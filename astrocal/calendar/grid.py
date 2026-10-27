"""The calendar's sampling grid and search window (sections 7.3 and 7.4)."""
from __future__ import annotations

import math
from array import array
from typing import Dict, Iterable, Tuple

from ..core.ephemeris import ALL_BODIES, body_position
from ..core.timeutil import year_start_jd
from .search import Series, unwrap

GRID_STEP = 0.5        # days
WINDOW_MARGIN = 400.0  # days on each side of the calendar year


def search_window(year: int) -> Tuple[float, float]:
    """[1 January - margin, 1 January next year + margin] as Julian days."""
    return (year_start_jd(year) - WINDOW_MARGIN,
            year_start_jd(year + 1) + WINDOW_MARGIN)


class Grid:
    """Raw longitude and speed for every body on one uniform time grid.

    The ephemeris is sampled once per run and every search reuses the
    samples; only the final refinement of each event calls the ephemeris
    again. Sample i lies at start + i * step for all bodies.
    """

    def __init__(self, start: float, end: float,
                 bodies: Iterable[int] = ALL_BODIES, step: float = GRID_STEP):
        n = int(math.ceil((end - start) / step - 1e-9)) + 1
        self.start = start
        self.step = step
        self.n = n
        self.lon: Dict[int, array] = {}
        self.speed: Dict[int, array] = {}
        for body in bodies:
            self.lon[body], self.speed[body] = self._sample(body, start, n)

    def _sample(self, body: int, start: float, n: int) -> Tuple[array, array]:
        lons, speeds = array("d"), array("d")
        for i in range(n):
            lon, speed = body_position(start + i * self.step, body)
            lons.append(lon)
            speeds.append(speed)
        return lons, speeds

    @property
    def end(self) -> float:
        return self.start + (self.n - 1) * self.step

    # The aspect search grows its own copy of the grid in either direction.
    def subset(self, bodies: Iterable[int]) -> "Grid":
        """An independent copy holding only the given bodies."""
        g = Grid.__new__(Grid)
        g.start, g.step, g.n = self.start, self.step, self.n
        g.lon = {b: array("d", self.lon[b]) for b in bodies}
        g.speed = {b: array("d", self.speed[b]) for b in bodies}
        return g

    def extend_back(self, days: float) -> None:
        """Prepend samples so that the grid starts at least days earlier."""
        k = int(math.ceil(days / self.step))
        new_start = self.start - k * self.step
        for body in self.lon:
            lons, speeds = self._sample(body, new_start, k)
            self.lon[body] = lons + self.lon[body]
            self.speed[body] = speeds + self.speed[body]
        self.start = new_start
        self.n += k

    def extend_forward(self, days: float) -> None:
        """Append samples so that the grid ends at least days later."""
        k = int(math.ceil(days / self.step))
        first = self.end + self.step
        for body in self.lon:
            lons, speeds = self._sample(body, first, k)
            self.lon[body].extend(lons)
            self.speed[body].extend(speeds)
        self.n += k

    # Series for the search: grid samples plus exact evaluators for refinement.
    def longitude_series(self, body: int) -> Series:
        """Unwrapped longitude of one body; f' is its speed."""
        return Series(self.start, self.step, unwrap(self.lon[body]),
                      self.speed[body],
                      lambda t: body_position(t, body)[0],
                      lambda t: body_position(t, body)[1],
                      period=360.0)

    def difference_series(self, a: int, b: int) -> Series:
        """Unwrapped longitude of body a minus body b."""
        raw = [la - lb for la, lb in zip(self.lon[a], self.lon[b])]
        derivs = array("d", (va - vb for va, vb in zip(self.speed[a], self.speed[b])))

        def func(t: float) -> float:
            return body_position(t, a)[0] - body_position(t, b)[0]

        def deriv(t: float) -> float:
            return body_position(t, a)[1] - body_position(t, b)[1]

        return Series(self.start, self.step, unwrap(raw), derivs, func, deriv,
                      period=360.0)
