"""Stations (fact sheet R5): the search on its own and for the reference chart."""
import os
import unittest

from astrocal.core import ephemeris as eph
from astrocal.natal import chart, rules, selftest, stations

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EPHE = os.path.join(ROOT, "data", "ephe")
PACKAGE_DIR = os.path.dirname(os.path.abspath(eph.__file__))
JD = 2440587.5


class SearchTest(unittest.TestCase):
    def test_station_after_birth_turning_retrograde(self):
        # Direct until JD + 10.3, retrograde after.
        s = stations.find(lambda t: 1.0 if t < JD + 10.3 else -1.0, JD)
        self.assertEqual((s.days, s.after, s.turns_retrograde), (10, True, True))
        self.assertLessEqual(abs(s.jd - (JD + 10.3)), 1 / 48)

    def test_station_before_birth_turning_direct(self):
        # Retrograde until JD - 3.7, direct after: at the station it turned direct.
        s = stations.find(lambda t: -1.0 if t < JD - 3.7 else 1.0, JD)
        self.assertEqual((s.days, s.after, s.turns_retrograde), (3, False, False))

    def test_the_nearest_station_is_chosen(self):
        def speed(t):  # stations at -5.9 and +5.2 days
            return -1.0 if t < JD - 5.9 or t > JD + 5.2 else 1.0
        s = stations.find(speed, JD)
        self.assertEqual((s.days, s.after), (5, True))

    def test_same_step_on_both_sides_compares_refined_times(self):
        def speed(t):  # stations at -5.2 and +5.9: both in step 6
            return -1.0 if t < JD - 5.2 or t > JD + 5.9 else 1.0
        s = stations.find(speed, JD)
        self.assertEqual((s.days, s.after), (5, False))

    def test_equal_distance_takes_the_one_before(self):
        def speed(t):
            return -1.0 if t < JD - 5.5 or t > JD + 5.5 else 1.0
        self.assertFalse(stations.find(speed, JD).after)

    def test_whole_days_are_truncated(self):
        s = stations.find(lambda t: 1.0 if t < JD + 0.9 else -1.0, JD)
        self.assertEqual(s.days, 0)

    def test_none_within_the_search(self):
        self.assertIsNone(stations.find(lambda t: 1.0, JD))
        far = JD + rules.STATION_SEARCH_DAYS + 0.5
        self.assertIsNone(stations.find(lambda t: 1.0 if t < far else -1.0, JD))

    def test_last_day_of_the_search_is_found(self):
        at = JD + rules.STATION_SEARCH_DAYS - 0.5
        self.assertEqual(stations.find(lambda t: 1.0 if t < at else -1.0, JD).days,
                         rules.STATION_SEARCH_DAYS - 1)

    def test_zero_speed_counts_as_direct(self):
        s = stations.find(lambda t: 0.0 if t < JD + 2.5 else -1.0, JD)
        self.assertEqual((s.days, s.turns_retrograde), (2, True))

    def test_bodies_match_the_rules(self):
        self.assertEqual(tuple(rules.CHART_NAMES[n] for n in stations.BODIES),
                         rules.STATION_BODIES)


class ReferenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.isfile(os.path.join(EPHE, "seas_18.se1")):
            raise unittest.SkipTest("data/ephe/seas_18.se1 not present")
        eph.set_ephemeris_dir(EPHE)
        cls.addClassCleanup(eph.set_ephemeris_dir, PACKAGE_DIR)
        cls.chart = chart.compute(selftest.REFERENCE_UTC, selftest.REFERENCE_LAT,
                                  selftest.REFERENCE_LON)

    def independent(self, body):
        """Step outward a day at a time, then bisect to a minute (own code)."""
        def speed(t):
            if body == eph.CHIRON:
                return eph.file_body_position(t, body)[1]
            return eph.body_position(t, body)[1]
        jd = self.chart.jd
        for k in range(1, 401):
            for lo, hi in ((jd + k - 1, jd + k), (jd - k, jd - k + 1)):
                if (speed(lo) < 0) != (speed(hi) < 0):
                    a, b = lo, hi
                    while b - a > 1 / 1440:
                        m = (a + b) / 2
                        a, b = (m, b) if (speed(m) < 0) == (speed(a) < 0) else (a, m)
                    return (a + b) / 2, speed(b) < 0
        return None

    def test_reference_stations(self):
        bodies = dict(zip(stations.BODIES, (eph.MERCURY, eph.VENUS, eph.MARS, eph.JUPITER,
                                            eph.SATURN, eph.URANUS, eph.NEPTUNE, eph.PLUTO,
                                            eph.CHIRON)))
        self.assertEqual(set(self.chart.stations), set(bodies))
        for name, body in bodies.items():
            with self.subTest(name):
                when, retro = self.independent(body)
                s = self.chart.stations[name]
                self.assertLessEqual(abs(s.jd - when), 1 / 24)
                self.assertEqual(s.after, when > self.chart.jd)
                self.assertEqual(s.turns_retrograde, retro)
                self.assertEqual(s.days, int(abs(when - self.chart.jd)))

    def test_reference_days(self):
        # Stepping by whole days (section 6 of the specification):
        # Merkurius +4, Venus -247, Mars -177, Jupiter +50, Saturnus +3,
        # Uranus +13, Neptunus +62, Pluto -2 (the step that holds the station).
        steps = {"Mercury": 4, "Venus": -247, "Mars": -177, "Jupiter": 50, "Saturn": 3,
                 "Uranus": 13, "Neptune": 62, "Pluto": -2}
        for name, step in steps.items():
            s = self.chart.stations[name]
            self.assertEqual(s.after, step > 0, name)
            self.assertEqual(s.days, abs(step) - 1, name)


if __name__ == "__main__":
    unittest.main()
