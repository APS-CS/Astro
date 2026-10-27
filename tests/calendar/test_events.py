"""Events from the real ephemeris (no data files)."""
import math
import unittest

from astrocal.calendar import events as ev
from astrocal.calendar.grid import Grid, search_window
from astrocal.core import ephemeris as swe
from astrocal.core.ephemeris import BODY_NAMES, PLANETS, body_position
from astrocal.core.timeutil import format_utc, jd_to_minute, year_start_jd
from astrocal.calendar.search import unwrap

YEARS = (2025, 2026, 2027)
_cache = {}


def computed(year):
    """Grid and all window events for a year, computed once per test run."""
    if year not in _cache:
        grid = ev.build_grid(year)
        _cache[year] = (grid, ev.all_events(grid, year))
    return _cache[year]


def by_text(events, prefix):
    return [e for e in events if e.text.startswith(prefix)]


class KnownEventsTest(unittest.TestCase):
    """Published times, allowed to differ by up to two minutes."""

    KNOWN = [
        ("Sun enters Aries", "2025-03-20 09:01"),
        ("Sun enters Cancer", "2025-06-21 02:42"),
        ("Sun enters Capricorn", "2025-12-21 15:03"),
        ("New Moon", "2025-01-29 12:36"),
        ("Full Moon", "2025-09-07 18:09"),
    ]

    def test_known(self):
        _, events = computed(2025)
        for text, when in self.KNOWN:
            hits = [e for e in events if e.text == text
                    and format_utc(jd_to_minute(e.jd))[:10] == when[:10]]
            self.assertEqual(len(hits), 1, text)
            got = jd_to_minute(hits[0].jd)
            hh, mm = map(int, when[11:].split(":"))
            delta = abs((got.hour * 60 + got.minute) - (hh * 60 + mm))
            self.assertLessEqual(delta, 2, f"{text}: {format_utc(got)}")

    def test_mercury_retrograde_spring_2025(self):
        texts = [e.text for e in ev.in_year(computed(2025)[1], 2025)
                 if e.text.startswith("Mercury")
                 and "2025-03-01" <= format_utc(jd_to_minute(e.jd)) < "2025-04-20"]
        self.assertEqual(texts, [
            "Mercury enters Aries",
            "Mercury stations retrograde",
            "Mercury re-enters Pisces (retrograde)",
            "Mercury stations direct",
            "Mercury re-enters Aries",
        ])


class StructureTest(unittest.TestCase):
    def test_lunations_alternate_and_counts(self):
        for year in YEARS:
            lun = sorted(by_text(computed(year)[1], "New Moon")
                         + by_text(computed(year)[1], "Full Moon"), key=lambda e: e.jd)
            for a, b in zip(lun, lun[1:]):
                self.assertNotEqual(a.text, b.text, f"{year}: {format_utc(jd_to_minute(b.jd))}")
            in_year = ev.in_year(lun, year)
            for name in ("New Moon", "Full Moon"):
                self.assertIn(len([e for e in in_year if e.text == name]), (12, 13))
            new = [e.jd for e in lun if e.text == "New Moon"]
            for a, b in zip(new, new[1:]):
                self.assertTrue(29.1 <= b - a <= 30.0, b - a)

    def test_sun_ingresses(self):
        for year in YEARS:
            sun = ev.in_year(by_text(computed(year)[1], "Sun "), year)
            self.assertEqual(len(sun), 12)
            self.assertTrue(all(" enters " in e.text for e in sun))

    def test_stations_alternate(self):
        for year in YEARS:
            for body in PLANETS:
                name = BODY_NAMES[body]
                st = sorted(by_text(computed(year)[1], f"{name} stations"),
                            key=lambda e: e.jd)
                for a, b in zip(st, st[1:]):
                    self.assertNotEqual(a.text, b.text, f"{year} {name}")
            mercury = ev.in_year(by_text(computed(year)[1], "Mercury stations"), year)
            self.assertTrue(6 <= len(mercury) <= 8, len(mercury))

    def test_ingress_balance_and_direction(self):
        for year in YEARS:
            grid, events = computed(year)
            for body in (swe.SUN,) + PLANETS:
                name = BODY_NAMES[body]
                ingresses = [e for e in events
                             if e.kind == "Ingress" and e.bodies == (name,)]
                backward = [e for e in ingresses if e.text.endswith("(retrograde)")]
                forward = len(ingresses) - len(backward)
                lon = unwrap(grid.lon[body])
                sign_diff = math.floor(lon[-1] / 30) - math.floor(lon[0] / 30)
                self.assertEqual(forward - len(backward), sign_diff, f"{year} {name}")
                for e in ingresses:
                    speed = body_position(e.jd, body)[1]
                    if e in backward:
                        self.assertLess(speed, 0, e.text)
                    else:
                        self.assertGreater(speed, 0, e.text)


class PassLabelTest(unittest.TestCase):
    START, END = 0.0, 2000.0

    def labels(self, times):
        return ev.pass_labels(times, self.START, self.END)

    def test_single_hit(self):
        self.assertEqual(self.labels([1000.0]), [None])

    def test_series_inside_window(self):
        self.assertEqual(self.labels([800.0, 900.0, 1100.0]),
                         ["pass 1 of 3", "pass 2 of 3", "pass 3 of 3"])

    def test_series_reaching_edge(self):
        self.assertEqual(self.labels([1300.0, 1500.0, 1700.0]),
                         ["pass 1", "pass 2", "pass 3"])
        self.assertEqual(self.labels([100.0, 450.0]), ["pass 1", "pass 2"])

    def test_gap_of_400_days_splits(self):
        self.assertEqual(self.labels([600.0, 1000.0, 1300.0]),
                         [None, "pass 1 of 2", "pass 2 of 2"])


class AspectTest(unittest.TestCase):
    def aspects(self, year):
        return [e for e in computed(year)[1] if e.kind == "Aspect"]

    def test_great_conjunction_2020(self):
        hits = [e for e in self.aspects(2020) if e.text == "Jupiter conjunct Saturn"]
        self.assertEqual(len(hits), 1)
        got = format_utc(jd_to_minute(hits[0].jd))
        self.assertEqual(got[:13], "2020-12-21 18")
        self.assertLessEqual(abs(int(got[14:16]) - 20), 2, got)
        self.assertEqual(hits[0].position,
                         "Jupiter 0°29′ Aquarius, Saturn 0°29′ Aquarius")

    def test_jupiter_pluto_2020_three_passes(self):
        hits = ev.in_year([e for e in self.aspects(2020)
                           if e.text.startswith("Jupiter conjunct Pluto")], 2020)
        self.assertEqual([(format_utc(jd_to_minute(e.jd))[:10], e.text) for e in hits], [
            ("2020-04-05", "Jupiter conjunct Pluto (pass 1 of 3)"),
            ("2020-06-30", "Jupiter conjunct Pluto (pass 2 of 3)"),
            ("2020-11-12", "Jupiter conjunct Pluto (pass 3 of 3)"),
        ])

    def test_saturn_neptune_2026(self):
        hits = ev.in_year([e for e in self.aspects(2026)
                           if e.text.startswith("Saturn conjunct Neptune")], 2026)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].text, "Saturn conjunct Neptune")
        self.assertEqual(format_utc(jd_to_minute(hits[0].jd))[:10], "2026-02-20")

    def test_series_started_before_window(self):
        # The series began 2025-08-29, before the 2027 search window, and its
        # last pass lies more than 400 days before the window end.
        hits = ev.in_year([e for e in self.aspects(2027)
                           if e.text.startswith("Uranus sextile Neptune")], 2027)
        self.assertEqual([(format_utc(jd_to_minute(e.jd))[:10], e.text) for e in hits], [
            ("2027-01-15", "Uranus sextile Neptune (pass 4 of 5)"),
            ("2027-06-06", "Uranus sextile Neptune (pass 5 of 5)"),
        ])

    def test_carry_over_labels_are_final(self):
        # 2011-01-04 falls in the carry-over period of 2010 and ends its series.
        grid = Grid(*search_window(2010), bodies=ev.ASPECT_BODIES)

        def label(horizon):
            return [e.text for e in ev.aspects(grid, horizon)
                    if e.text.startswith("Jupiter conjunct Uranus")
                    and format_utc(jd_to_minute(e.jd)).startswith("2011-01-04")]

        # Without a horizon the series seems to reach the window end.
        self.assertEqual(label(None), ["Jupiter conjunct Uranus (pass 3)"])
        self.assertEqual(label(year_start_jd(2011) + ev.MAX_LEAD_DAYS),
                         ["Jupiter conjunct Uranus (pass 3 of 3)"])

    def test_pass_numbers_agree_between_runs(self):
        numbers = {}
        for year in YEARS:
            for e in self.aspects(year):
                if "(pass " not in e.text:
                    continue
                key = (e.bodies, e.detail, format_utc(jd_to_minute(e.jd)))
                n = e.text.split("(pass ")[1].split()[0].rstrip(")")
                self.assertEqual(numbers.setdefault(key, n), n, f"{year}: {e.text}")

    def test_only_window_hits_returned(self):
        grid = computed(2027)[0]
        self.assertTrue(all(e.jd >= grid.start for e in self.aspects(2027)))

    def test_separation_is_exact(self):
        names = {v: k for k, v in BODY_NAMES.items()}
        angles = {v: k for k, v in ev.ASPECT_NAMES.items()}
        for year in (2020,) + YEARS:
            for e in self.aspects(year):
                a, b = (body_position(e.jd, names[n])[0] for n in e.bodies)
                sep = abs((a - b + 180.0) % 360.0 - 180.0)
                self.assertAlmostEqual(sep, angles[e.detail], delta=1e-4, msg=e.text)

    def test_no_duplicates(self):
        for year in (2020,) + YEARS:
            hits = sorted(self.aspects(year), key=lambda e: (e.bodies, e.detail, e.jd))
            for x, y in zip(hits, hits[1:]):
                if (x.bodies, x.detail) == (y.bodies, y.detail):
                    self.assertGreater(y.jd - x.jd, 1.0, y.text)


class EclipseTest(unittest.TestCase):
    @staticmethod
    def summary(start_year, end_year):
        found = ev.eclipses(year_start_jd(start_year), year_start_jd(end_year))
        return [(format_utc(jd_to_minute(e.jd)), e.text) for e in sorted(found, key=lambda e: e.jd)]

    def test_types_and_times(self):
        self.assertEqual(self.summary(2026, 2027), [
            ("2026-02-17 12:12 UTC", "Annular Solar Eclipse"),
            ("2026-03-03 11:34 UTC", "Total Lunar Eclipse"),
            ("2026-08-12 17:46 UTC", "Total Solar Eclipse"),
            ("2026-08-28 04:13 UTC", "Partial Lunar Eclipse"),
        ])
        self.assertIn(("2023-04-20 04:17 UTC", "Hybrid Solar Eclipse"), self.summary(2023, 2024))
        self.assertIn(("2027-02-20 23:13 UTC", "Penumbral Lunar Eclipse"), self.summary(2027, 2028))

    def test_details(self):
        found = {e.text: e for e in ev.eclipses(year_start_jd(2026), year_start_jd(2027))}
        clock = lambda pair: [format_utc(jd_to_minute(t))[11:16] for t in pair]
        lunar, solar = found["Total Lunar Eclipse"].eclipse, found["Total Solar Eclipse"].eclipse
        self.assertEqual(clock(lunar.totality), ["11:05", "12:03"])
        self.assertEqual(clock(solar.central_line), ["17:00", "18:32"])
        self.assertEqual(clock(found["Annular Solar Eclipse"].eclipse.central_line),
                         ["11:48", "12:36"])
        self.assertIsNone(found["Partial Lunar Eclipse"].eclipse.totality)
        hybrid = [e for e in ev.eclipses(year_start_jd(2023), year_start_jd(2024))
                  if e.text == "Hybrid Solar Eclipse"][0]
        self.assertEqual(clock(hybrid.eclipse.central_line), ["02:37", "05:57"])
        partial = [e for e in ev.eclipses(year_start_jd(2025), year_start_jd(2026))
                   if e.text == "Partial Solar Eclipse"]
        self.assertTrue(partial and all(e.eclipse.central_line is None
                                        and not e.eclipse.non_central for e in partial))
        self.assertTrue(found["Total Solar Eclipse"].position.endswith(", see Eclipses"))
        self.assertEqual(found["Total Solar Eclipse"].position,
                         solar.position + ", see Eclipses")

    def test_non_central_eclipses(self):
        found = [(format_utc(jd_to_minute(e.jd))[:10], e.text)
                 for e in ev.eclipses(year_start_jd(2043), year_start_jd(2044))
                 if e.eclipse.non_central]
        self.assertEqual(found, [("2043-04-09", "Total Solar Eclipse"),
                                 ("2043-10-03", "Annular Solar Eclipse")])
        annular = [e for e in ev.eclipses(year_start_jd(2014), year_start_jd(2015))
                   if e.text == "Annular Solar Eclipse"][0]
        self.assertTrue(annular.eclipse.non_central)
        self.assertIsNone(annular.eclipse.central_line)

    def test_eclipses_lie_near_lunations(self):
        # Every solar eclipse within 6 hours of a new moon, every lunar
        # eclipse within 6 hours of a full moon (structural check, section 14).
        for year in YEARS:
            events = computed(year)[1]
            for e in (x for x in events if x.kind == "Eclipse"):
                wanted = "New Moon" if e.eclipse.solar else "Full Moon"
                nearest = min(abs(x.jd - e.jd) for x in events if x.text == wanted)
                self.assertLess(nearest * 24, 6, f"{e.text} {format_utc(jd_to_minute(e.jd))}")

    def test_counts_per_year(self):
        for year in YEARS:
            found = ev.in_year([e for e in computed(year)[1] if e.kind == "Eclipse"], year)
            solar = sum(e.eclipse.solar for e in found)
            self.assertTrue(4 <= len(found) <= 7 and 2 <= solar <= 5, (year, len(found), solar))


class CarryOverTest(unittest.TestCase):
    def test_carry_over_window(self):
        carry = ev.carry_over(computed(2026)[1], 2026)
        start, end = ev.carry_cutoff(2026, 0), ev.carry_cutoff(2026, ev.MAX_LEAD_DAYS)
        self.assertTrue(carry)
        self.assertTrue(all(start <= jd_to_minute(e.jd) < end for e in carry))
        self.assertEqual(carry, sorted(carry, key=ev.Event.sort_key))
        # Eclipse rows drop the pointer to the Eclipses section.
        eclipses = [e for e in carry if e.kind == "Eclipse"]
        self.assertTrue(eclipses and all("see Eclipses" not in e.position for e in eclipses))

    def test_within_lead(self):
        carry = ev.carry_over(computed(2026)[1], 2026)
        self.assertEqual(ev.within_lead(carry, 2026, 0), [])
        week = ev.within_lead(carry, 2026, 7)
        self.assertTrue(all(jd_to_minute(e.jd) < ev.carry_cutoff(2026, 7) for e in week))
        self.assertEqual(ev.within_lead(carry, 2026, ev.MAX_LEAD_DAYS), carry)


if __name__ == "__main__":
    unittest.main()
