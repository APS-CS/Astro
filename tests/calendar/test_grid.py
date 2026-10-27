"""The sampled position grid and the search window."""
import datetime as dt
import unittest

from astrocal.calendar.grid import Grid, search_window
from astrocal.core import ephemeris as swe
from astrocal.core.timeutil import jd_to_minute

UTC = dt.timezone.utc


class GridTest(unittest.TestCase):
    def test_extend_back_matches_fresh_grid(self):
        bodies = (swe.JUPITER, swe.PLUTO)
        g = Grid(2461000.5, 2461010.5, bodies)
        g.extend_back(3.2)  # rounds up to 7 whole steps
        fresh = Grid(2460997.0, 2461010.5, bodies)
        self.assertEqual((g.start, g.n, g.end), (fresh.start, fresh.n, fresh.end))
        for b in bodies:
            self.assertEqual(list(g.lon[b]), list(fresh.lon[b]))
            self.assertEqual(list(g.speed[b]), list(fresh.speed[b]))

    def test_extend_forward_matches_fresh_grid(self):
        bodies = (swe.SATURN,)
        g = Grid(2461000.5, 2461010.5, bodies)
        g.extend_forward(3.2)  # rounds up to 7 whole steps
        fresh = Grid(2461000.5, 2461014.0, bodies)
        self.assertEqual((g.start, g.n, g.end), (fresh.start, fresh.n, fresh.end))
        self.assertEqual(list(g.lon[swe.SATURN]), list(fresh.lon[swe.SATURN]))
        self.assertEqual(list(g.speed[swe.SATURN]), list(fresh.speed[swe.SATURN]))

    def test_subset_is_independent(self):
        g = Grid(2461000.5, 2461002.5, (swe.SUN, swe.MARS))
        sub = g.subset((swe.MARS,))
        sub.extend_back(1.0)
        sub.extend_forward(1.0)
        self.assertEqual(g.n, 5)
        self.assertEqual(set(sub.lon), {swe.MARS})

    def test_window(self):
        start, end = search_window(2027)
        self.assertEqual(jd_to_minute(start + 400), dt.datetime(2027, 1, 1, tzinfo=UTC))
        self.assertEqual(jd_to_minute(end - 400), dt.datetime(2028, 1, 1, tzinfo=UTC))


if __name__ == "__main__":
    unittest.main()
