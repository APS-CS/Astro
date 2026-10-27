"""Acceptance tests against the real Natural Earth files (section 16).

Skipped when the files are missing. Countries are matched on ADM0_A3.
"""
import os
import unittest

from astrocal.calendar import eclipse_geo, geo
from astrocal.calendar import events as ev
from astrocal.core.timeutil import format_utc, jd_to_minute, year_start_jd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COUNTRIES = os.path.join(ROOT, "data", "naturalearth", "ne_10m_admin_0_countries.geojson")
MARINE = os.path.join(ROOT, "data", "naturalearth", "ne_10m_geography_marine_polys.geojson")
HAVE_DATA = os.path.exists(COUNTRIES) and os.path.exists(MARINE)
_geodata = []


def geodata():
    if not _geodata:
        _geodata.append(geo.load(COUNTRIES, MARINE))
    return _geodata[0]


def total_lunar(date):
    """Countries (code -> text) seeing totality of the total lunar eclipse on date."""
    year = int(date[:4])
    for e in ev.eclipses(year_start_jd(year), year_start_jd(year + 1)):
        if e.eclipse.totality and format_utc(jd_to_minute(e.jd)).startswith(date):
            return dict(eclipse_geo.lunar_visibility(geodata().countries, *e.eclipse.totality))
    raise AssertionError(f"no total lunar eclipse on {date}")


@unittest.skipUnless(HAVE_DATA, "Natural Earth files not in data/")
class LunarEclipseAcceptanceTest(unittest.TestCase):
    def test_2026_03_03_not_visible_from_bern_or_mbabane(self):
        # The Moon was below the horizon throughout in Bern and Mbabane.
        seen = total_lunar("2026-03-03")
        self.assertNotIn("CHE", seen)
        self.assertNotIn("SWZ", seen)

    def test_2025_09_07_visible_from_luxembourg_and_eswatini(self):
        # Luxembourg from maximum onwards, Eswatini from U1.
        seen = total_lunar("2025-09-07")
        self.assertIn("LUX", seen)
        self.assertIn("SWZ", seen)


def solar(date):
    """The solar eclipse on date, with geography added."""
    year = int(date[:4])
    for e in ev.eclipses(year_start_jd(year), year_start_jd(year + 1)):
        if e.eclipse.solar and format_utc(jd_to_minute(e.jd)).startswith(date):
            return eclipse_geo.add_geography([e], geodata())[0]
    raise AssertionError(f"no solar eclipse on {date}")


@unittest.skipUnless(HAVE_DATA, "Natural Earth files not in data/")
class SolarEclipseAcceptanceTest(unittest.TestCase):
    def test_2026_08_12_greenland_and_spain_on_the_central_line(self):
        # The specification also named Iceland, but the central line passes
        # some 34 km west of it: Iceland lies in the path of totality, not on
        # its central line, which is all this program follows (decided in
        # phase 5).
        e = solar("2026-08-12")
        codes = [code for code, _ in e.eclipse.path_countries]
        self.assertIn("GRL", codes)
        self.assertIn("ESP", codes)
        self.assertNotIn("ISL", codes)
        iceland = [c for c in geodata().countries if c.code == "ISL"][0]
        closest = min(geo.distance_km(p.lon, p.lat, x, y)
                      for p in eclipse_geo.central_line(*e.eclipse.central_line)
                      for x, y in iceland.main.vertices()
                      if -27 < p.lon < -20 and 64 < p.lat < 67)
        self.assertLess(closest, 50)

    def test_known_paths(self):
        cases = {"2024-04-08": {"MEX", "USA", "CAN"},
                 "2023-04-20": {"AUS", "TLS", "IDN"},    # hybrid: the total part only
                 "2027-08-02": {"MAR", "DZA", "TUN", "LBY", "EGY", "SAU", "YEM", "SOM"}}
        for date, expected in cases.items():
            codes = {code for code, _ in solar(date).eclipse.path_countries}
            self.assertEqual(codes, expected, date)

    def test_paths_have_no_short_coastal_gaps(self):
        e = solar("2026-08-12")
        self.assertEqual(e.eclipse.path[0], "Russia (northern)")
        self.assertEqual(e.eclipse.path_seas[-1], "Mediterranean Sea")
        self.assertNotIn("open ocean (near Greenland Sea)", e.eclipse.path)

    def test_non_central_total_eclipse(self):
        self.assertEqual(solar("2043-04-09").eclipse.maximum_near, "Russia")


@unittest.skipUnless(HAVE_DATA, "Natural Earth files not in data/")
class CountryDataAcceptanceTest(unittest.TestCase):
    def test_names_and_codes(self):
        names = {c.code: c.name for c in geodata().countries}
        self.assertEqual(len(names), 258)
        self.assertEqual(names["GRL"], "Greenland (Denmark)")
        self.assertEqual(names["FRA"], "France")           # ISO_A3 is -99 for France
        self.assertEqual(names["NOR"], "Norway")           # and for Norway
        self.assertEqual(names["KOS"], "Kosovo†")
        self.assertEqual(sum(n.endswith("†") for n in names.values()), 17)

    def test_points(self):
        countries = geodata().countries
        cases = {(18.07, 59.33): "SWE", (-3.70, 40.42): "ESP", (-21.9, 64.15): "ISL",
                 (-42.0, 72.0): "GRL", (139.69, 35.69): "JPN", (179.5, 66.0): "RUS",
                 (-179.5, 66.5): "RUS", (0.0, -85.0): "ATA"}
        for (lon, lat), code in cases.items():
            found = geo.country_at(countries, lon, lat)
            self.assertEqual(found.code if found else None, code, (lon, lat))
        self.assertIsNone(geo.country_at(countries, -30.0, 40.0))   # mid-Atlantic


if __name__ == "__main__":
    unittest.main()
