"""Synthetic tests of the monotone split and the tangent guard."""
import math
import unittest

from astrocal.calendar.search import Series, find_crossings, find_turns, unwrap

TOL = 1e-6


def sample(func, deriv, t0, t1, step=0.5, period=None):
    n = int(round((t1 - t0) / step)) + 1
    times = [t0 + i * step for i in range(n)]
    values = [func(t) for t in times]
    if period is not None:
        values = unwrap(values, period)
    return Series(t0, step, values, [deriv(t) for t in times], func, deriv, period)


def search(series, step, offsets):
    turns = find_turns(series)
    return turns, find_crossings(series, step, offsets, turns)


class MonotoneSplitTest(unittest.TestCase):
    def test_three_crossings_of_one_target(self):
        # f = t^3 - 3t crosses 0 at -sqrt(3), 0, sqrt(3); f' = 0 exactly on grid points.
        s = sample(lambda t: t ** 3 - 3 * t, lambda t: 3 * t * t - 3, -3.0, 3.0)
        turns, crossings = search(s, 1000.0, (0.0,))
        self.assertEqual([t.direction for t in turns], [-1, 1])
        self.assertAlmostEqual(turns[0].t, -1.0, delta=TOL)
        self.assertAlmostEqual(turns[1].t, 1.0, delta=TOL)
        expected = [-math.sqrt(3), 0.0, math.sqrt(3)]
        self.assertEqual(len(crossings), 3)
        for c, t in zip(crossings, expected):
            self.assertAlmostEqual(c.t, t, delta=TOL)
        self.assertEqual([c.direction for c in crossings], [1, -1, 1])

    def test_extremum_exactly_at_target_is_not_a_crossing(self):
        for c in (0.0, 0.3):  # extremum on a grid point and between grid points
            s = sample(lambda t: -(t - c) ** 2, lambda t: -2 * (t - c), -2.0, 2.5)
            turns, crossings = search(s, 1000.0, (0.0,))
            self.assertEqual(len(turns), 1)
            self.assertEqual(crossings, [])

    def test_wrap_from_359_to_1(self):
        s = sample(lambda t: (358.5 + 0.8 * t) % 360.0, lambda t: 0.8, 0.0, 5.0,
                   period=360.0)
        _, crossings = search(s, 30.0, (0.0,))
        self.assertEqual(len(crossings), 1)
        self.assertEqual(crossings[0].target, 360.0)
        self.assertAlmostEqual(crossings[0].t, 1.875, delta=TOL)
        self.assertEqual(crossings[0].direction, 1)

    def test_wrap_from_1_to_359(self):
        s = sample(lambda t: (1.5 - 0.8 * t) % 360.0, lambda t: -0.8, 0.0, 5.0,
                   period=360.0)
        _, crossings = search(s, 30.0, (0.0,))
        self.assertEqual(len(crossings), 1)
        self.assertEqual(crossings[0].target % 360.0, 0.0)
        self.assertAlmostEqual(crossings[0].t, 1.875, delta=TOL)
        self.assertEqual(crossings[0].direction, -1)

    def test_several_offsets(self):
        # Aspect-style targets {90, 270} + 360k on a steadily rising function.
        s = sample(lambda t: 10.0 * t, lambda t: 10.0, 0.0, 80.0)
        _, crossings = search(s, 360.0, (90.0, 270.0))
        self.assertEqual([c.target for c in crossings], [90.0, 270.0, 450.0, 630.0])
        for c in crossings:
            self.assertAlmostEqual(c.t, c.target / 10.0, delta=TOL)


class TangentGuardTest(unittest.TestCase):
    def check_hidden_pair(self, c, h=0.15):
        # f' = (t-c)^2 - h^2 has zeros c-h and c+h, 0.3 days apart, inside one
        # grid step, with f' positive at every grid sample.
        func = lambda t: (t - c) ** 3 / 3 - h * h * (t - c)
        deriv = lambda t: (t - c) ** 2 - h * h
        s = sample(func, deriv, -2.0, 2.0)
        self.assertTrue(all(d > 0 for d in s.derivs))
        turns, crossings = search(s, 1000.0, (0.0,))
        self.assertEqual(len(turns), 2)
        self.assertAlmostEqual(turns[0].t, c - h, delta=TOL)
        self.assertAlmostEqual(turns[1].t, c + h, delta=TOL)
        self.assertEqual([t.direction for t in turns], [-1, 1])
        # The hidden passage trio of f = 0.
        r = math.sqrt(3) * h
        self.assertEqual(len(crossings), 3)
        for cr, t in zip(crossings, (c - r, c, c + r)):
            self.assertAlmostEqual(cr.t, t, delta=TOL)

    def test_hidden_pair_between_grid_points(self):
        self.check_hidden_pair(0.3)

    def test_hidden_pair_with_tied_samples(self):
        # c = 0.25 makes f' equal at the grid points 0 and 0.5.
        self.check_hidden_pair(0.25)

    def test_hidden_pair_for_negative_derivative(self):
        func = lambda t: -((t - 0.3) ** 3 / 3 - 0.0225 * (t - 0.3))
        deriv = lambda t: -((t - 0.3) ** 2 - 0.0225)
        s = sample(func, deriv, -2.0, 2.0)
        turns = find_turns(s)
        self.assertEqual(len(turns), 2)
        self.assertEqual([t.direction for t in turns], [1, -1])

    def test_no_false_alarm(self):
        # A dip in f' that stays positive must not produce turns.
        s = sample(lambda t: t + math.sin(t) * 0.5, lambda t: 1 + 0.5 * math.cos(t),
                   0.0, 20.0)
        self.assertEqual(find_turns(s), [])


class UnwrapTest(unittest.TestCase):
    def test_unwrap(self):
        self.assertEqual(list(unwrap([350.0, 355.0, 2.0, 8.0, 1.0, 359.0])),
                         [350.0, 355.0, 362.0, 368.0, 361.0, 359.0])


if __name__ == "__main__":
    unittest.main()
