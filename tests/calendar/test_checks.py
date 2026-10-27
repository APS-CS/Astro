"""Self-checks (section 14): real data passes, damaged data is caught."""
import dataclasses
import unittest

from astrocal.calendar import checks
from astrocal.calendar import events as ev
from astrocal.core.timeutil import jd_to_minute

_cache = {}


def window(year):
    """Grid and all window events for a year, computed once."""
    if year not in _cache:
        grid = ev.build_grid(year)
        _cache[year] = (grid, ev.all_events(grid, year))
    return _cache[year]


def problems(grid, events):
    try:
        checks.structural(grid, events)
    except checks.SelfCheckError as exc:
        return exc.problems
    return []


class RealDataTest(unittest.TestCase):
    def test_years_pass(self):
        for year in (2025, 2026, 2027):
            grid, events = window(year)
            self.assertEqual(problems(grid, events), [], year)
            self.assertEqual(checks.plausibility(year, events), [], year)


class DamagedDataTest(unittest.TestCase):
    def setUp(self):
        self.grid, self.events = window(2026)

    def first(self, predicate):
        return next(e for e in self.events if predicate(e))

    def without(self, victim):
        return [e for e in self.events if e is not victim]

    def test_missed_ingress(self):
        victim = self.first(lambda e: e.kind == "Ingress" and e.bodies == ("Mars",))
        found = problems(self.grid, self.without(victim))
        self.assertTrue(any(p.startswith("Mars: ingresses per sign boundary") for p in found), found)

    def test_wrong_direction(self):
        victim = self.first(lambda e: e.kind == "Ingress" and e.bodies == ("Venus",)
                            and not e.text.endswith("(retrograde)"))
        flipped = dataclasses.replace(victim, text=victim.text + " (retrograde)")
        found = problems(self.grid, self.without(victim) + [flipped])
        self.assertTrue(any("contradicts its direction" in p for p in found), found)

    def test_doubled_station(self):
        victim = self.first(lambda e: e.kind == "Station" and e.bodies == ("Mercury",))
        found = problems(self.grid, self.events + [dataclasses.replace(victim, jd=victim.jd + 1)])
        self.assertTrue(any("two stations" in p for p in found), found)

    def test_missed_lunation(self):
        victim = self.first(lambda e: e.text == "Full Moon")
        found = problems(self.grid, self.without(victim))
        self.assertTrue(any("two New Moons in a row" in p for p in found), found)

    def test_eclipse_far_from_lunation(self):
        victim = self.first(lambda e: e.kind == "Eclipse" and self.grid.start + 30 < e.jd)
        moved = dataclasses.replace(victim, jd=victim.jd + 1.0)
        found = problems(self.grid, self.without(victim) + [moved])
        self.assertTrue(any("within 6 hours" in p for p in found), found)

    def test_expected_balance(self):
        self.assertEqual(checks._expected_balance(10, 75), [0, 1, 1] + [0] * 9)
        self.assertEqual(checks._expected_balance(75, 10), [0, -1, -1] + [0] * 9)
        self.assertEqual(sum(checks._expected_balance(0.5, 720.5)), 24)

    def test_plausibility_warns(self):
        in_year_new = [e for e in self.events if e.text == "New Moon"
                       and jd_to_minute(e.jd).year == 2026]
        fewer = [e for e in self.events if e is not in_year_new[3]]
        warnings = checks.plausibility(2026, fewer)
        self.assertTrue(any("new moons (usually 12–13)" in w for w in warnings), warnings)
        self.assertTrue(any("days between new moons" in w for w in warnings), warnings)


if __name__ == "__main__":
    unittest.main()
