"""The rule tables of the fact sheet (docs/natal-faktaark.md, R6-R13)."""
import unittest

from astrocal.core import aspects as core_aspects
from astrocal.natal import chart, rules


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
        # R14 only for aspects of a whole number of signs (R17: semisextile, quincunx).
        self.assertEqual(rules.SIGN_DISTANCE, {0: 0, 30: 1, 60: 2, 90: 3, 120: 4, 150: 5, 180: 6})
        for angle in (45, 72, 135, 144):
            self.assertNotIn(angle, rules.SIGN_DISTANCE)

    def test_big_asteroids(self):
        # R16: by MPC number, as in data/asteroids.csv.
        self.assertEqual(rules.BIG_ASTEROIDS, {"Ceres": 1, "Pallas": 2, "Juno": 3, "Vesta": 4})
        self.assertTrue(set(rules.BIG_ASTEROIDS).isdisjoint(rules.FIGURE_POINTS))
        self.assertTrue(set(rules.BIG_ASTEROIDS).isdisjoint(rules.MIDPOINT_POINTS))
        for targets in rules.ASTEROID_TARGETS.values():
            self.assertTrue(set(rules.BIG_ASTEROIDS).isdisjoint(targets))

    def test_aspect_orbs_are_astroseeks(self):
        # R16 uses the orbs of the aspect computation (core.aspects), in arcminutes.
        self.assertEqual(rules.MAJOR_ORB_ARCMIN, {0: (420, 600), 60: (240, 330), 90: (420, 600),
                                                  120: (420, 600), 180: (420, 600)})
        from_core = {a.angle: (round(core_aspects.orb_limit(a, False) * 60),
                               round(core_aspects.orb_limit(a, True) * 60))
                     for a in core_aspects.ASPECTS}
        self.assertEqual(rules.MAJOR_ORB_ARCMIN, from_core)
        self.assertEqual(rules.LUMINARIES, ("Solen", "Månen"))
        # R17: 2°30′, also with the Sun or the Moon; derived from astro-seek's lists.
        self.assertEqual(rules.MINOR_ORB_ARCMIN, 150)
        self.assertIn("2°28′ med, 2°34′ inte med", rules.MINOR_ORB_SOURCE)

    def test_south_node_mirror(self):
        # R15: v with the north node is 180 − v with the south node.
        self.assertEqual(rules.SOUTH_NODE_MIRROR, {0: 180, 180: 0, 60: 120, 120: 60, 90: 90,
                                                   30: 150, 150: 30, 45: 135, 135: 45})
        self.assertNotIn(72, rules.SOUTH_NODE_MIRROR)
        self.assertNotIn(144, rules.SOUTH_NODE_MIRROR)

    def test_minor_aspects(self):
        self.assertEqual({k: rules.ASPECT_NAMES[k] for k in rules.MINOR_ASPECTS},
                         {30: "halvsextil", 45: "halvkvadrat", 72: "kvintil", 135: "sesquikvadrat",
                          144: "bikvintil", 150: "kvinkunx"})
        self.assertNotIn("mindre aspekter", " ".join(rules.NOT_INCLUDED))
        self.assertNotIn("yod", " ".join(rules.NOT_INCLUDED))

    def test_yod(self):
        # R1: the quincunxes of a yod at most the orb of R17; its apex named like a T-square's.
        self.assertEqual(rules.FIGURE_QUINCUNX_ARCMIN, 150)
        self.assertEqual(rules.FIGURE_QUINCUNX_ARCMIN, rules.MINOR_ORB_ARCMIN)
        self.assertEqual(rules.FIGURE_TYPES[-1], rules.YOD)
        self.assertEqual(rules.FIGURE_APEX, (rules.T_SQUARE, rules.YOD))
        self.assertNotIn(rules.YOD, rules.FIGURE_CONTAINS)

    def test_r19_to_r22_tables(self):
        self.assertEqual(rules.HOUSE_OTHER_POINTS,
                         ("Nordnoden", "Sydnoden", "Lilith", "Chiron", "Ceres", "Pallas", "Juno",
                          "Vesta", "Lyckopunkten", "Vertex"))
        self.assertEqual(set(rules.MOON_PHASE_NAMES), set(chart.PHASE_NAMES))
        self.assertEqual(chart.PHASE_START, 0.0)
        self.assertEqual(rules.STAR_PLANETS, ("Merkurius", "Venus"))
        self.assertEqual(rules.EDGE_DEGREES, (0, 29))
        self.assertEqual(rules.EDGE_POINTS, rules.PLANETS + ("Nordnoden", "Sydnoden", "Lilith",
                                                             "Chiron", "ASC", "MC"))

    def test_aspect_points(self):
        self.assertEqual(rules.ASPECT_POINTS, rules.FACTORS + ("DSC", "IC"))
        self.assertEqual(rules.NO_ASPECT_POINTS, ("ASC", "MC", "DSC", "IC"))

    def test_limits(self):
        self.assertEqual(rules.FIGURE_ORB_ARCMIN, 300)
        self.assertEqual(rules.FIGURE_GROUP_ARCMIN, 60)
        self.assertEqual(rules.ASTEROID_CONJUNCTION_ARCMIN, 120)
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
        self.assertEqual(len(rules.FACTORS), 21)
        self.assertEqual(rules.FACTORS[10:17], ("Nordnoden", "Lilith", "Chiron", "Ceres", "Pallas",
                                                "Juno", "Vesta"))
        self.assertEqual(rules.FACTORS[17:], ("Lyckopunkten", "Vertex", "ASC", "MC"))
        big = set(rules.BIG_ASTEROIDS)
        self.assertEqual(set(rules.FACTORS) - big - set(rules.CHART_NAMES.values()), set())
        self.assertTrue(set(rules.POINT_ORDER) >= set(rules.FACTORS))
        self.assertEqual(len(set(rules.POINT_ORDER)), len(rules.POINT_ORDER))
        self.assertNotIn("Node (T)", rules.CHART_NAMES)
        self.assertNotIn("Lilith (T)", rules.CHART_NAMES)

    def test_r23_fixed_stars(self):
        self.assertEqual(rules.FIXED_STARS, (
            ("Algol", ",bePer"), ("Alcyone", ",etTau"), ("Aldebaran", ",alTau"),
            ("Capella", ",alAur"), ("Sirius", ",alCMa"), ("Procyon", ",alCMi"),
            ("Regulus", ",alLeo"), ("Alkaid", ",etUMa"), ("Algorab", ",deCrv"),
            ("Spica", ",alVir"), ("Arcturus", ",alBoo"), ("Alphecca", ",alCrB"),
            ("Antares", ",alSco"), ("Vega", ",alLyr"), ("Deneb Algedi", ",deCap"),
            ("Fomalhaut", ",alPsA")))
        self.assertEqual(rules.FIXED_STAR_ORB_ARCMIN, 60)
        self.assertEqual(rules.FIXED_STAR_TARGETS, rules.ASTEROID_TARGETS[rules.CONJUNCTION])
        self.assertNotIn("fixstjärnor", rules.NOT_INCLUDED)

    def test_version(self):
        self.assertEqual(rules.RULES_VERSION, 1)


if __name__ == "__main__":
    unittest.main()
