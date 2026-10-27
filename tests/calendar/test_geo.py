"""Geodata: parsing safeguards, point-in-polygon, area, names and direction
(synthetic data only; the real files are used in test_acceptance)."""
import json
import math
import os
import tempfile
import unittest

from astrocal.calendar import eclipse_geo, geo
from astrocal.calendar.geo import GeoDataError, Polygon, Ring
from astrocal.core.datafiles import DataFileError


def ring(*points):
    return Ring([list(p) for p in points], "test")


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


def feature(coords, kind="Polygon", **props):
    base = {"ADM0_A3": "TST", "ADMIN": "Testland", "SOVEREIGNT": "Testland",
            "TYPE": "Sovereign country"}
    base.update(props)
    return {"type": "Feature", "properties": base,
            "geometry": {"type": kind, "coordinates": coords}}


def collection(*features):
    return json.dumps({"type": "FeatureCollection", "features": list(features)}).encode()


class PointInPolygonTest(unittest.TestCase):
    def test_square_with_hole(self):
        poly = Polygon([ring(*box(0, 0, 10, 10)), ring(*box(4, 4, 6, 6))])
        self.assertTrue(poly.contains(2, 2))
        self.assertTrue(poly.contains(9.5, 0.5))
        self.assertFalse(poly.contains(5, 5))      # in the hole
        self.assertFalse(poly.contains(11, 5))     # outside the box
        self.assertFalse(poly.contains(5, -0.5))

    def test_ring_is_closed_automatically(self):
        r = ring([0, 0], [10, 0], [10, 10], [0, 10])
        self.assertEqual((r.xs[-1], r.ys[-1]), (0.0, 0.0))
        self.assertTrue(r.contains(5, 5))

    def test_country_split_at_180(self):
        raw = collection(feature([[box(170, -10, 180, 10)], [box(-180, -10, -170, 10)]],
                                 kind="MultiPolygon"))
        countries = geo.load_countries(raw, "test")
        for lon in (175, 179.9, -179.9, -175, 185, -185):   # 185 and -185 normalise
            self.assertIsNotNone(geo.country_at(countries, lon, 0), lon)
        self.assertIsNone(geo.country_at(countries, 160, 0))
        self.assertEqual(geo.normalize_lon(180), -180)

    def test_band_index_covers_long_edges(self):
        # One edge spans 40 degrees of latitude; points in every band must see it.
        poly = Polygon([ring([0, -20], [10, -20], [10, 20], [0, 20], [0, -20])])
        for lat in range(-19, 20):
            self.assertTrue(poly.contains(5, lat + 0.5), lat)


class AreaTest(unittest.TestCase):
    def test_equal_area_shoelace(self):
        one_degree = geo.ring_area(ring(*box(0, 0, 1, 1)))
        expected = math.radians(1) * math.sin(math.radians(1))
        self.assertAlmostEqual(one_degree, expected, places=12)
        polar = geo.ring_area(ring(*box(0, 70, 1, 71)))
        self.assertAlmostEqual(polar / one_degree, math.cos(math.radians(70.5)), delta=0.01)
        self.assertLess(polar, 0.35 * one_degree)

    def test_main_polygon_by_true_area(self):
        # 10 x 10 degrees near the pole is larger in square degrees but
        # smaller in true area than 8 x 8 degrees at the equator.
        raw = collection(feature([[box(0, 70, 10, 80)], [box(20, 0, 28, 8)]], kind="MultiPolygon"))
        country = geo.load_countries(raw, "test")[0]
        self.assertEqual(country.main.bbox, (20.0, 0.0, 28.0, 8.0))


class SafetyTest(unittest.TestCase):
    def test_non_finite_numbers_are_rejected(self):
        for bad in (b'[[[0, 0], [NaN, 0], [1, 1], [0, 0]]]', b'[[[0, 0], [1e999, 0], [1, 1], [0, 0]]]',
                    b'[[[0, 0], [Infinity, 0], [1, 1], [0, 0]]]'):
            raw = (b'{"type":"FeatureCollection","features":[{"type":"Feature","properties":'
                   b'{"ADM0_A3":"T","ADMIN":"T","SOVEREIGNT":"T","TYPE":"Country"},'
                   b'"geometry":{"type":"Polygon","coordinates":' + bad + b'}}]}')
            with self.assertRaises(GeoDataError):
                geo.load_countries(raw, "test")

    def test_malformed_files_are_rejected(self):
        cases = [
            b"not json",
            b'{"type": "FeatureCollection"}',
            collection(feature(box(0, 0, 1, 1), kind="LineString")),
            collection(feature([[[0, 0], [1, 0], [0, 0]]])),            # too few points
            collection(feature([[[0, 0], [1, 0], ["x", 1], [0, 0]]])),  # not a number
            collection(feature([[[0, 0], [1, 0], [True, 1], [0, 0]]])),  # bool is not a number
            collection(feature([box(0, 0, 200, 1)])),                   # longitude out of range
            collection({"type": "Feature", "properties": {"ADMIN": "x"},
                        "geometry": {"type": "Polygon", "coordinates": [box(0, 0, 1, 1)]}}),
        ]
        for raw in cases:
            with self.assertRaises(GeoDataError, msg=raw[:60]):
                geo.load_countries(raw, "test")

    def test_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "f.geojson")
            with open(path, "wb") as fh:
                fh.write(b"{}")
            info, raw = geo.read_file(path)
            self.assertEqual((info.name, info.size, raw), ("f.geojson", 2, b"{}"))
            geo.read_file(path, info.sha256.upper())
            with self.assertRaises(DataFileError):
                geo.read_file(path, "0" * 64)
            with self.assertRaises(DataFileError):
                geo.read_file(os.path.join(d, "missing.geojson"))

    def test_safe_name(self):
        self.assertEqual(geo.safe_name("Côte d’Ivoire"), "Côte d’Ivoire")
        self.assertEqual(geo.safe_name("Gulf of Olen‘k"), "Gulf of Olen‘k")
        self.assertEqual(geo.safe_name("<img src=x onerror=alert(1)>"), "?img src?x onerror?alert(1)?")
        self.assertEqual(geo.safe_name("A|B *C* [d](e) `f` #g; h\\i"), "A?B ?C? ?d?(e) ?f? ?g? h?i")
        control = "Line" + chr(0x0A) + "break" + chr(0x202E) + "X" + chr(0xA0) + "Y"
        self.assertEqual(geo.safe_name(control), "Line?break?X Y")
        self.assertEqual(geo.safe_name(None), "")


class NameTest(unittest.TestCase):
    def test_display_names(self):
        self.assertEqual(geo.display_name("Spain", "Spain", "Sovereign country"), "Spain")
        self.assertEqual(geo.display_name("Greenland", "Denmark", "Country"), "Greenland (Denmark)")
        self.assertEqual(geo.display_name("Kosovo", "Kosovo", "Disputed"), "Kosovo†")
        self.assertEqual(geo.display_name("Western Sahara", "Western Sahara", "Indeterminate"),
                         "Western Sahara†")
        self.assertEqual(geo.display_name("Gibraltar", "United Kingdom", "Disputed"),
                         "Gibraltar (United Kingdom)†")
        self.assertEqual(geo.display_name("Guam", "United States of America", "Dependency"),
                         "Guam (United States of America)")


class DirectionTest(unittest.TestCase):
    # A polygon from 170° E to 170° W, across the antimeridian (section 16).
    ACROSS = Polygon([ring([170, -10], [175, -10], [-175, -10], [-170, -10],
                           [-170, 10], [-175, 10], [175, 10], [170, 10], [170, -10])])

    def test_eastern_part_across_180(self):
        east = [(-175, -10), (-170, -10), (-170, 10), (-175, 10)]
        self.assertEqual(geo.direction(east, self.ACROSS), "eastern")
        west = [(170, -10), (175, -10), (175, 10), (170, 10)]
        self.assertEqual(geo.direction(west, self.ACROSS), "western")

    def test_labels(self):
        square = Polygon([ring(*box(0, 0, 10, 10))])
        self.assertEqual(geo.direction([(5, 9), (6, 9)], square), "northern")
        self.assertEqual(geo.direction([(9, 9)], square), "north-eastern")
        self.assertEqual(geo.direction([(1, 1)], square), "south-western")
        self.assertIsNone(geo.direction([(5, 5), (6, 4)], square))
        # Just under the 0.15 threshold in both axes: no label.
        self.assertIsNone(geo.direction([(6.4, 6.4)], Polygon([ring(*box(0, 0, 10, 10))])))


def sea_feature(name, coords):
    return {"type": "Feature", "properties": {"name": name},
            "geometry": {"type": "Polygon", "coordinates": coords}}


class SeaTest(unittest.TestCase):
    def setUp(self):
        land = collection(feature([box(0, 0, 10, 10)], ADM0_A3="LND", ADMIN="Land",
                                  SOVEREIGNT="Land"))
        # Distances are measured to vertices, so the polar sea gets one vertex
        # per degree along its edge at 180°.
        polar = ([[170, 70]] + [[180, lat] for lat in range(70, 81)] + [[170, 80], [170, 70]])
        seas = collection(sea_feature("BIG OCEAN", [box(-60, -60, 60, 60), box(-1, -1, 11, 11)]),
                          sea_feature("Small Bay", [box(20, 20, 25, 25)]),
                          sea_feature(None, [box(70, 0, 75, 5)]),
                          sea_feature("Polar Sea", [polar]))
        self.countries = geo.load_countries(land, "test")
        self.seas = geo.load_seas(seas, "test")

    def place(self, lon, lat):
        return geo.classify(self.countries, self.seas, lon, lat)

    def test_names(self):
        self.assertEqual([s.name for s in self.seas], ["Big Ocean", "Small Bay", "Polar Sea"])
        self.assertEqual(geo.sea_name("Gulf of Olen‘k"), "Gulf of Olen‘k")

    def test_land_then_smallest_sea(self):
        self.assertEqual(self.place(5, 5), geo.Place("country", "Land", "LND"))
        self.assertEqual(self.place(22, 22), geo.Place("sea", "Small Bay"))   # inside both seas
        self.assertEqual(self.place(40, 0), geo.Place("sea", "Big Ocean"))

    def test_open_ocean(self):
        # Inside the ocean's hole but not on land, near the hole's corner.
        self.assertEqual(self.place(10.5, 10.5).name, "open ocean (near Big Ocean)")
        self.assertEqual(self.place(72, 2), geo.Place("open ocean", "open ocean"))  # unnamed skipped
        self.assertEqual(self.place(-120, 0).name, "open ocean")                    # far from all

    def test_nearest_sea_across_180_and_near_the_pole(self):
        sea, km = geo.nearest_sea(self.seas, -178, 75)          # 2° east of 180
        self.assertEqual(sea.name, "Polar Sea")
        self.assertLess(km, 70)
        # At 80° N, 400 km is about 20° of longitude: beyond a plain 5° margin.
        sea, km = geo.nearest_sea(self.seas, 160, 80)
        self.assertEqual(sea.name, "Polar Sea")
        self.assertLess(km, 500)

    def test_distance(self):
        self.assertAlmostEqual(geo.distance_km(0, 0, 1, 0), 111.19, delta=0.05)
        self.assertAlmostEqual(geo.distance_km(179.5, 0, -179.5, 0), 111.19, delta=0.05)


class PathTest(unittest.TestCase):
    LAND = geo.Place("country", "Land", "LND")
    SEA = geo.Place("sea", "Sea")
    GAP = geo.Place("open ocean", "open ocean (near Sea)")

    def test_coastal_gaps_are_dropped_and_neighbours_merged(self):
        runs = [(self.LAND, 300), (self.GAP, 3), (self.LAND, 50), (self.GAP, 10), (self.SEA, 400)]
        self.assertEqual(eclipse_geo.drop_coastal_gaps(runs), [self.LAND, self.SEA])

    def test_long_open_ocean_and_path_ends_are_kept(self):
        runs = [(self.GAP, 3), (self.SEA, 100), (self.GAP, 400), (self.LAND, 20), (self.GAP, 2)]
        self.assertEqual(eclipse_geo.drop_coastal_gaps(runs),
                         [self.GAP, self.SEA, self.GAP, self.LAND, self.GAP])

    def test_runs(self):
        pts = [eclipse_geo.LinePoint(0, True, lon, 0) for lon in (0, 1, 2, 3)]
        runs = eclipse_geo.place_runs(pts, [self.SEA, self.SEA, self.LAND, self.LAND])
        self.assertEqual([p for p, _ in runs], [self.SEA, self.LAND])
        self.assertAlmostEqual(runs[0][1], 2 * 111.19, delta=0.2)   # to the first land point


class LunarVisibilityTest(unittest.TestCase):
    SQUARE = Polygon([ring(*box(0, 0, 10, 10))])

    def test_sample_times(self):
        times = eclipse_geo.sample_times(0.0, 12.5 / 1440)
        self.assertEqual(len(times), 4)                         # 0, 5, 10 min and U3
        self.assertAlmostEqual(times[-1], 12.5 / 1440)
        self.assertEqual(len(eclipse_geo.sample_times(0.0, 10 / 1440)), 3)

    def test_cap_and_vertex_checks(self):
        overhead = (geo.unit_vector(5, 5), 0.0)
        opposite = (geo.unit_vector(-175, -5), 0.0)
        across = (geo.unit_vector(95, 0), 0.0)                   # horizon runs at lon 5
        self.assertIs(eclipse_geo.visible_vertices(self.SQUARE, [overhead]), eclipse_geo.ALL)
        self.assertIs(eclipse_geo.visible_vertices(self.SQUARE, [opposite]), eclipse_geo.NONE)
        partial = eclipse_geo.visible_vertices(self.SQUARE, [across])
        flags = dict(zip(self.SQUARE.vertices(), partial))
        self.assertEqual(flags, {(0.0, 0.0): 0, (10.0, 0.0): 1, (10.0, 10.0): 1, (0.0, 10.0): 0})
        # Visible at any sample counts: opposite plus overhead is all.
        self.assertIs(eclipse_geo.visible_vertices(self.SQUARE, [opposite, overhead]), eclipse_geo.ALL)


if __name__ == "__main__":
    unittest.main()
