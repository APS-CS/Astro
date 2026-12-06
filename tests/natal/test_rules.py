"""The rule tables of the fact sheet (docs/natal-faktaark.md, R6-R13)."""
import unittest

from astrocal.natal import rules


class TablesTest(unittest.TestCase):
    def test_every_sign_has_exactly_one_ruler(self):
        self.assertEqual(len(rules.RULERS), 12)
        self.assertEqual(len(rules.SIGNS), 12)
        self.assertTrue(set(rules.RULERS) <= set(rules.PLANETS))

    def test_the_modern_rulers(self):
        expected = {"Väduren": "Mars", "Oxen": "Venus", "Tvillingarna": "Merkurius",
                    "Kräftan": "Månen", "Lejonet": "Solen", "Jungfrun": "Merkurius",
                    "Vågen": "Venus", "Skorpionen": "Pluto", "Skytten": "Jupiter",
                    "Stenbocken": "Saturnus", "Vattumannen": "Uranus", "Fiskarna": "Neptunus"}
        self.assertEqual(dict(zip(rules.SIGNS, rules.RULERS)), expected)

    def test_every_planet_rules_a_sign(self):
        self.assertEqual(set(rules.RULERS), set(rules.PLANETS))

    def test_exaltations_are_traditional_and_outer_planets_have_none(self):
        expected = {"Solen": "Väduren", "Månen": "Oxen", "Merkurius": "Jungfrun",
                    "Venus": "Fiskarna", "Mars": "Stenbocken", "Jupiter": "Kräftan",
                    "Saturnus": "Vågen"}
        self.assertEqual({p: rules.SIGNS[s] for p, s in rules.EXALTATIONS.items()}, expected)
        for planet in ("Uranus", "Neptunus", "Pluto"):
            self.assertNotIn(planet, rules.EXALTATIONS)

    def test_signs_are_assigned_in_cycles(self):
        self.assertEqual(rules.ELEMENTS, ("eld", "jord", "luft", "vatten"))
        self.assertEqual(rules.MODALITIES, ("kardinal", "fast", "rörlig"))
        self.assertEqual({e for e, p in rules.POLARITY.items() if p == "maskulin"}, {"eld", "luft"})
        self.assertEqual({e for e, p in rules.POLARITY.items() if p == "feminin"}, {"jord", "vatten"})

    def test_sect(self):
        self.assertEqual(rules.DAY_PLANETS, ("Solen", "Jupiter", "Saturnus"))
        self.assertEqual(rules.NIGHT_PLANETS, ("Månen", "Venus", "Mars"))
        self.assertEqual(set(rules.DAY_PLANETS + rules.NIGHT_PLANETS + ("Merkurius",)),
                         set(rules.CLASSICAL))
        self.assertEqual(rules.DAY_HOUSES, (7, 8, 9, 10, 11, 12))

    def test_joys(self):
        self.assertEqual(rules.JOYS, {"Merkurius": 1, "Månen": 3, "Venus": 5, "Mars": 6,
                                      "Solen": 9, "Jupiter": 11, "Saturnus": 12})
        self.assertEqual(set(rules.JOYS), set(rules.CLASSICAL))

    def test_house_types_cover_every_house_once(self):
        houses = [h for _, hs in rules.HOUSE_TYPES for h in hs]
        self.assertEqual(sorted(houses), list(range(1, 13)))
        self.assertEqual(dict(rules.HOUSE_TYPES)["hörnhus"], (1, 4, 7, 10))
        self.assertEqual(dict(rules.HOUSE_TYPES)["följande hus"], (2, 5, 8, 11))

    def test_hemispheres(self):
        h = dict(rules.HEMISPHERES)
        self.assertEqual(sorted(h["östra"] + h["västra"]), list(range(1, 13)))
        self.assertEqual(sorted(h["över horisonten"] + h["under horisonten"]), list(range(1, 13)))
        self.assertEqual(h["östra"], (10, 11, 12, 1, 2, 3))
        self.assertEqual(h["över horisonten"], (7, 8, 9, 10, 11, 12))

    def test_sign_distances(self):
        self.assertEqual(rules.SIGN_DISTANCE, {0: 0, 60: 2, 90: 3, 120: 4, 180: 6})

    def test_limits(self):
        self.assertEqual(rules.FIGURE_ORB_ARCMIN, 300)
        self.assertEqual(rules.FIGURE_GROUP_ARCMIN, 60)
        self.assertEqual(rules.ASTEROID_CONJUNCTION_ARCMIN, 90)
        self.assertEqual(rules.ASTEROID_ASPECT_ARCMIN, 30)
        self.assertEqual(rules.BOUNDARY_ARCMIN, 60)
        self.assertEqual(dict(rules.SUN_PROXIMITY), {"cazimi": 17, "förbränd": 510,
                                                     "under strålarna": 1020})
        self.assertEqual(rules.MIDPOINT_ARCMIN, 90)
        self.assertEqual(rules.STATION_SEARCH_DAYS, 400)

    def test_asteroid_targets(self):
        t = rules.ASTEROID_TARGETS
        self.assertEqual(set(t[0]) - set(t[60]), {"DSC", "IC", "Sydnoden"})
        self.assertEqual(t[60], t[90])
        self.assertEqual(t[60], t[120])
        self.assertEqual(set(t[180]),
                         set(rules.PLANETS) | {"Lilith", "Chiron", "Lyckopunkten", "Vertex"})
        # Vertex is a target in all five aspects.
        self.assertTrue(all("Vertex" in targets for targets in t.values()))

    def test_names_cover_the_factors(self):
        self.assertEqual(len(rules.FACTORS), 17)
        self.assertTrue(set(rules.FACTORS) <= set(rules.CHART_NAMES.values()))
        self.assertTrue(set(rules.POINT_ORDER) >= set(rules.FACTORS))
        self.assertEqual(len(set(rules.POINT_ORDER)), len(rules.POINT_ORDER))
        self.assertNotIn("Node (T)", rules.CHART_NAMES)
        self.assertNotIn("Lilith (T)", rules.CHART_NAMES)

    def test_version(self):
        self.assertEqual(rules.RULES_VERSION, 1)


if __name__ == "__main__":
    unittest.main()
