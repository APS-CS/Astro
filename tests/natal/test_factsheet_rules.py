"""Each rule of the fact sheet (R1-R15), with made-up positions.

Every expected value is worked out by hand in the comments; none comes from
running the fact sheet itself.
"""
import unittest
from fractions import Fraction
from unittest import mock

from astrocal.natal import asteroids, factsheet as fs, rules

EPS = 1e-9


def kinds(found):
    return [(f.kind, tuple(g.name for g in f.groups)) for f in found]


# --- R1 figures ------------------------------------------------------------------

class GroupTest(unittest.TestCase):
    """A and B."""

    def test_points_within_one_degree_form_a_group(self):
        groups = fs.figure_groups({"Månen": 100.0, "IC": 101.0, "Solen": 200.0})
        self.assertEqual([g.name for g in groups], ["Solen", "Månen/IC"])

    def test_just_over_one_degree_is_no_group(self):
        groups = fs.figure_groups({"Månen": 100.0, "Mars": 101.0 + EPS})
        self.assertEqual([g.name for g in groups], ["Månen", "Mars"])

    def test_groups_chain(self):
        # Solen–Jupiter are 1°36′ apart, but Mars links them.
        groups = fs.figure_groups({"Jupiter": 11.6, "Solen": 10.0, "Mars": 10.8})
        self.assertEqual([g.name for g in groups], ["Solen/Mars/Jupiter"])

    def test_group_across_zero(self):
        groups = fs.figure_groups({"Venus": 359.6, "Saturnus": 0.3})
        self.assertEqual([g.name for g in groups], ["Venus/Saturnus"])

    def test_dsc_and_ic_only_in_a_group_with_another_point(self):
        groups = fs.figure_groups({"ASC": 0.0, "DSC": 180.0, "MC": 270.0, "IC": 90.0})
        self.assertEqual([g.name for g in groups], ["ASC", "MC"])
        groups = fs.figure_groups({"ASC": 0.0, "DSC": 180.0, "Chiron": 180.5,
                                   "MC": 270.0, "IC": 90.0})
        self.assertEqual([g.name for g in groups], ["Chiron/DSC", "ASC", "MC"])

    def test_points_outside_r1_are_ignored(self):
        groups = fs.figure_groups({"Lyckopunkten": 10.0, "Vertex": 20.0, "Solen": 30.0})
        self.assertEqual([g.name for g in groups], ["Solen"])


class LegTest(unittest.TestCase):
    def test_leg_from_the_group_point_with_least_orb(self):
        lons = {"Solen": 0.0, "Månen": 0.8, "Mars": 90.5}
        sun_moon, mars = fs.figure_groups(lons)[0], fs.figure_groups(lons)[1]
        leg = fs.leg(sun_moon, mars, 90, lons)
        # Solen–Mars 90.5 (orb 0.5), Månen–Mars 89.7 (orb 0.3): Månen gives 0°18′.
        self.assertEqual(leg.pair, ("Månen", "Mars"))
        self.assertAlmostEqual(leg.orb, 0.3)

    def test_leg_limit_is_inclusive(self):
        lons = {"Solen": 0.0, "Mars": 95.0}
        a, b = fs.figure_groups(lons)
        self.assertEqual(fs.leg(a, b, 90, lons).orb, 5.0)
        lons["Mars"] = 95.0 + EPS
        a, b = fs.figure_groups(lons)
        self.assertIsNone(fs.leg(a, b, 90, lons))

    def test_asc_mc_is_never_a_leg(self):
        lons = {"ASC": 0.0, "MC": 90.0}
        a, b = fs.figure_groups(lons)
        self.assertIsNone(fs.leg(a, b, 90, lons))

    def test_asc_mc_excluded_inside_groups(self):
        # Venus/ASC against MC: ASC–MC is exact but excluded; Venus–MC has orb 0°54′.
        lons = {"ASC": 0.0, "Venus": 0.9, "MC": 90.0}
        groups = fs.figure_groups(lons)
        self.assertEqual([g.name for g in groups], ["Venus/ASC", "MC"])
        leg = fs.leg(groups[0], groups[1], 90, lons)
        self.assertEqual(leg.pair, ("Venus", "MC"))
        self.assertAlmostEqual(leg.orb, 0.9)

    def test_no_pair_of_axes_counts(self):
        # Decision G2 (revised): Chiron/DSC against ASC. DSC–ASC would be
        # exact; Chiron–ASC is 179.5 apart, orb 0°30′.
        lons = {"ASC": 0.0, "DSC": 180.0, "Chiron": 180.5}
        groups = fs.figure_groups(lons)
        leg = fs.leg(groups[0], groups[1], 180, lons)
        self.assertEqual((leg.pair, leg.orb), (("Chiron", "ASC"), 0.5))

    def test_moon_near_ic_is_measured_from_the_moon(self):
        # Månen 0°43′ before IC: the group Månen/IC against MC. IC–MC would
        # give 0°00′; the real opposition Månen–MC has orb 0°43′.
        lons = {"MC": 100.0, "IC": 280.0, "Månen": 280.0 - 43 / 60}
        groups = fs.figure_groups(lons)
        self.assertEqual([g.name for g in groups], ["Månen/IC", "MC"])
        leg = fs.leg(groups[0], groups[1], 180, lons)
        self.assertEqual(leg.pair, ("Månen", "MC"))
        self.assertAlmostEqual(leg.orb, 43 / 60)

    def test_every_pair_of_axes_is_excluded(self):
        for a, b, angle in (("ASC", "MC", 90), ("ASC", "DSC", 180), ("MC", "IC", 180),
                            ("ASC", "IC", 90), ("MC", "DSC", 90), ("DSC", "IC", 90)):
            with self.subTest(pair=(a, b)):
                lons = {a: 0.0, b: float(angle)}
                ga, gb = fs.Group((a,)), fs.Group((b,))
                self.assertIsNone(fs.leg(ga, gb, angle, lons))


class FigureTypeTest(unittest.TestCase):
    def test_t_square(self):
        found = fs.figures({"Solen": 0.0, "Månen": 180.0, "Mars": 90.0})
        self.assertEqual(kinds(found), [(rules.T_SQUARE, ("Solen", "Månen", "Mars"))])
        self.assertEqual(found[0].apex.name, "Mars")
        self.assertEqual(found[0].widest, 0.0)

    def test_t_square_at_the_limit(self):
        # Mars at 95: Solen–Mars 95 (orb 5), Månen–Mars 85 (orb 5).
        found = fs.figures({"Solen": 0.0, "Månen": 180.0, "Mars": 95.0})
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].widest, 5.0)
        self.assertEqual(fs.figures({"Solen": 0.0, "Månen": 180.0, "Mars": 95.0 + EPS}), [])

    def test_t_square_across_zero(self):
        found = fs.figures({"Solen": 358.0, "Månen": 178.0, "Mars": 88.0})
        self.assertEqual(kinds(found), [(rules.T_SQUARE, ("Solen", "Månen", "Mars"))])

    def test_grand_cross(self):
        found = fs.figures({"Solen": 0.0, "Månen": 90.0, "Mars": 180.0, "Jupiter": 270.0})
        self.assertEqual(kinds(found), [(rules.GRAND_CROSS, ("Solen", "Månen", "Mars", "Jupiter"))])

    def test_grand_trine(self):
        found = fs.figures({"Solen": 10.0, "Månen": 130.0, "Mars": 250.0})
        self.assertEqual(kinds(found), [(rules.GRAND_TRINE, ("Solen", "Månen", "Mars"))])

    def test_small_grand_trine(self):
        found = fs.figures({"Solen": 0.0, "Månen": 120.0, "Mars": 60.0})
        self.assertEqual(kinds(found), [(rules.SMALL_GRAND_TRINE, ("Solen", "Månen", "Mars"))])

    def test_kite(self):
        found = fs.figures({"Solen": 0.0, "Månen": 120.0, "Mars": 240.0, "Jupiter": 180.0})
        self.assertEqual(kinds(found), [(rules.KITE, ("Solen", "Månen", "Mars", "Jupiter"))])
        self.assertEqual(found[0].apex.name, "Jupiter")

    def test_mystic_rectangle(self):
        # Solen–Mars and Månen–Jupiter in opposition; sides 60, 120, 60, 120.
        found = fs.figures({"Solen": 0.0, "Månen": 60.0, "Mars": 180.0, "Jupiter": 240.0})
        self.assertEqual(kinds(found), [(rules.MYSTIC_RECTANGLE, ("Solen", "Månen", "Mars", "Jupiter"))])

    def test_figure_with_a_group(self):
        found = fs.figures({"Solen": 0.0, "Månen": 180.0, "Mars": 90.0, "Venus": 90.5})
        self.assertEqual(kinds(found), [(rules.T_SQUARE, ("Solen", "Månen", "Venus/Mars"))])

    def test_asc_mc_cannot_close_a_t_square(self):
        self.assertEqual(fs.figures({"ASC": 0.0, "MC": 90.0, "Solen": 180.0}), [])
        self.assertEqual(len(fs.figures({"Mars": 0.0, "MC": 90.0, "Solen": 180.0})), 1)


class SelectionTest(unittest.TestCase):
    """D and E."""

    def test_d_keeps_the_tightest_of_figures_sharing_all_but_one_point(self):
        # Grand trines Solen/Månen/Mars (widest 0) and Solen/Månen/Jupiter
        # (Jupiter 242: orbs 2 and 2, widest 2) share two points. Venus 30,
        # Saturnus 151, Uranus 270 make a third (widest 1) that shares none.
        lons = {"Solen": 0.0, "Månen": 120.0, "Mars": 240.0, "Jupiter": 242.0,
                "Venus": 30.0, "Saturnus": 151.0, "Uranus": 270.0}
        raw = [f for f in fs.find_figures(lons) if f.kind == rules.GRAND_TRINE]
        self.assertEqual(len(raw), 3)
        kept = [f for f in fs.figures(lons) if f.kind == rules.GRAND_TRINE]
        self.assertEqual([tuple(g.name for g in f.groups) for f in kept],
                         [("Solen", "Månen", "Mars"), ("Venus", "Saturnus", "Uranus")])

    def test_d_compares_only_figures_of_the_same_type(self):
        # The mystic rectangle Solen 0, Månen 60, Mars 180, Jupiter 240 and the
        # T-square Solen/Mars/Saturnus (Saturnus 90) share the opposition
        # Solen–Mars, all of the T-square but one point: both stay.
        lons = {"Solen": 0.0, "Månen": 60.0, "Mars": 180.0, "Jupiter": 240.0, "Saturnus": 90.0}
        self.assertEqual(kinds(fs.figures(lons)),
                         [(rules.MYSTIC_RECTANGLE, ("Solen", "Månen", "Mars", "Jupiter")),
                          (rules.T_SQUARE, ("Solen", "Mars", "Saturnus"))])

    def test_d_ties_on_the_widest_leg_go_by_point_order(self):
        # Small grand trines Solen 0/Saturnus 240/Jupiter 300 and Månen 180/
        # Jupiter 300/Saturnus 240 are both exact and share Jupiter and Saturnus:
        # the one with Solen comes first in point order and is kept.
        lons = {"Solen": 0.0, "Månen": 180.0, "Jupiter": 300.0, "Saturnus": 240.0}
        kept = [f for f in fs.figures(lons) if f.kind == rules.SMALL_GRAND_TRINE]
        self.assertEqual([tuple(g.name for g in f.groups) for f in kept],
                         [("Solen", "Jupiter", "Saturnus")])

    def test_e_t_squares_inside_a_grand_cross(self):
        lons = {"Solen": 0.0, "Månen": 90.0, "Mars": 180.0, "Jupiter": 270.0}
        raw = kinds(fs.find_figures(lons))
        self.assertEqual(sum(k == rules.T_SQUARE for k, _ in raw), 4)
        self.assertEqual([k for k, _ in kinds(fs.figures(lons))], [rules.GRAND_CROSS])

    def test_e_grand_trine_and_small_grand_trine_inside_a_kite(self):
        lons = {"Solen": 0.0, "Månen": 120.0, "Mars": 240.0, "Jupiter": 180.0}
        raw = {k for k, _ in kinds(fs.find_figures(lons))}
        self.assertEqual(raw, {rules.KITE, rules.GRAND_TRINE, rules.SMALL_GRAND_TRINE})
        self.assertEqual([k for k, _ in kinds(fs.figures(lons))], [rules.KITE])

    def test_e_keeps_a_figure_outside_the_larger_one(self):
        # A grand trine Venus/Saturnus/Uranus beside a kite is not inside it.
        lons = {"Solen": 0.0, "Månen": 120.0, "Mars": 240.0, "Jupiter": 180.0,
                "Venus": 30.0, "Saturnus": 150.0, "Uranus": 270.0}
        found = kinds(fs.figures(lons))
        self.assertIn((rules.GRAND_TRINE, ("Venus", "Saturnus", "Uranus")), found)
        self.assertNotIn((rules.GRAND_TRINE, ("Solen", "Månen", "Mars")), found)


class StelliumTest(unittest.TestCase):
    def test_sign_and_house(self):
        signs = {"Solen": 0, "Merkurius": 0, "Venus": 0, "Mars": 1}
        houses = {"Solen": 1, "Merkurius": 2, "Venus": 2, "Mars": 2}
        by_sign, by_house = fs.stelliums(signs, houses)
        self.assertEqual(by_sign, [(0, ("Solen", "Merkurius", "Venus"))])
        self.assertEqual(by_house, [(2, ("Merkurius", "Venus", "Mars"))])

    def test_two_are_not_a_stellium(self):
        self.assertEqual(fs.stelliums({"Solen": 0, "Månen": 0}, {"Solen": 1, "Månen": 1}), ([], []))

    def test_only_the_planets_count(self):
        signs = {"Solen": 0, "Månen": 0, "Nordnoden": 0, "Lilith": 0, "Chiron": 0}
        self.assertEqual(fs.stelliums(signs, {}), ([], []))


# --- R2 asteroid contacts ----------------------------------------------------------

def contacts(targets, *lons):
    return [(c.target, c.angle, c.asteroid) for c in
            fs.asteroid_contacts(targets, [(f"A{i}", 1000 + i, lon) for i, lon in enumerate(lons)])]


class AsteroidContactTest(unittest.TestCase):
    def test_conjunction_limit(self):
        self.assertEqual(contacts({"Solen": 0.0}, 1.5), [("Solen", 0, "A0")])
        self.assertEqual(contacts({"Solen": 0.0}, 1.5 + EPS), [])

    def test_aspect_limit(self):
        for angle in (60, 90, 120, 180):
            with self.subTest(angle=angle):
                self.assertEqual(contacts({"Solen": 0.0}, angle + 0.5), [("Solen", angle, "A0")])
                self.assertEqual(contacts({"Solen": 0.0}, angle - 0.5 - EPS), [])

    def test_across_zero(self):
        found = fs.asteroid_contacts({"Solen": 359.5}, [("A", 1, 0.5)])
        self.assertEqual((found[0].angle, found[0].orb), (0, 1.0))

    def test_targets_by_aspect(self):
        # DSC, IC and Sydnoden: conjunction only.
        for target in ("DSC", "IC", "Sydnoden"):
            self.assertEqual(contacts({target: 0.0}, 0.2), [(target, 0, "A0")])
            self.assertEqual(contacts({target: 0.0}, 60.0, 90.0, 120.0, 180.0), [])
        # ASC, MC, Nordnoden: no opposition (it is a conjunction with DSC, IC, Sydnoden).
        for target in ("ASC", "MC", "Nordnoden"):
            self.assertEqual(len(contacts({target: 0.0}, 0.0, 60.0, 90.0, 120.0)), 4)
            self.assertEqual(contacts({target: 0.0}, 180.0), [])
        self.assertEqual(contacts({"Nordnoden": 0.0, "Sydnoden": 180.0}, 180.3),
                         [("Sydnoden", 0, "A0")])

    def test_vertex_at_the_limits(self):
        # Conjunction 1°30′, the other four aspects 0°30′, opposition included.
        self.assertEqual(contacts({"Vertex": 10.0}, 11.5), [("Vertex", 0, "A0")])
        self.assertEqual(contacts({"Vertex": 10.0}, 8.5), [("Vertex", 0, "A0")])
        self.assertEqual(contacts({"Vertex": 10.0}, 11.5 + EPS), [])
        self.assertEqual(contacts({"Vertex": 10.0}, 8.5 - EPS), [])
        for angle in (60, 90, 120, 180):
            with self.subTest(angle=angle):
                self.assertEqual(contacts({"Vertex": 10.0}, 10.0 + angle + 0.5),
                                 [("Vertex", angle, "A0")])
                self.assertEqual(contacts({"Vertex": 10.0}, 10.0 - angle - 0.5),
                                 [("Vertex", angle, "A0")])
                self.assertEqual(contacts({"Vertex": 10.0}, 10.0 + angle + 0.5 + EPS), [])
                self.assertEqual(contacts({"Vertex": 10.0}, 10.0 - angle - 0.5 - EPS), [])

    def test_vertex_across_zero(self):
        found = fs.asteroid_contacts({"Vertex": 359.75}, [("A", 1, 0.5), ("B", 2, 90.25)])
        self.assertEqual([(c.asteroid, c.angle, c.orb) for c in found],
                         [("B", 90, 0.5), ("A", 0, 0.75)])

    def test_opposition_targets(self):
        for target in rules.PLANETS + ("Lilith", "Chiron", "Lyckopunkten", "Vertex"):
            self.assertEqual(contacts({target: 10.0}, 190.0), [(target, 180, "A0")])

    def test_sorted_by_written_orb_then_point_then_name(self):
        targets = {"Månen": 0.0, "Solen": 100.0}
        found = fs.asteroid_contacts(targets, [("B", 2, 0.51), ("A", 1, 100.52), ("C", 3, 0.2)])
        # Orbs 0°30′36″, 0°31′12″, 0°12′: 0°12′ first, then 0°30′ (B), then 0°31′ (A).
        self.assertEqual([c.asteroid for c in found], ["C", "B", "A"])
        found = fs.asteroid_contacts(targets, [("B", 2, 0.51), ("A", 1, 100.505)])
        # Both 0°30′: Solen comes before Månen.
        self.assertEqual([c.target for c in found], ["Solen", "Månen"])
        found = fs.asteroid_contacts(targets, [("B", 2, 0.5), ("A", 1, 0.505)])
        self.assertEqual([c.asteroid for c in found], ["A", "B"])

    def test_inputs_once_per_asteroid_and_only_with_a_position(self):
        def row(order, name, number, status="ok", lon=10.0):
            entry = asteroids.Entry(1, "G", order, name, number, "file", "")
            return asteroids.Row(entry, status, lon if status == "ok" else None,
                                 1.0 if status == "ok" else None, 1 if status == "ok" else None)
        rows = [row(1, "Eros", 433), row(2, "Lysithea", None, "not computed"),
                row(3, "Eros", 433), row(4, "Ceres", 1, "file missing")]
        self.assertEqual(fs.asteroid_inputs(rows), [("Eros", 433, 10.0)])


# --- R3 axes and cusps -----------------------------------------------------------------

CUSPS = tuple(float(30 * i) for i in range(12))     # cusp 1 at 0, cusp 10 at 270
AXES = {"ASC": 0.0, "MC": 270.0, "DSC": 180.0, "IC": 90.0}


def bounds(name, lon, axes=AXES, cusps=CUSPS):
    return [(b.target, b.orb, b.side) for b in fs.boundaries(name, lon, axes, cusps)]


class BoundaryTest(unittest.TestCase):
    def test_before_and_after(self):
        self.assertEqual(bounds("Månen", 89.0), [("IC", 1.0, "före")])
        self.assertEqual(bounds("Månen", 91.0), [("IC", 1.0, "efter")])
        self.assertEqual(bounds("Månen", 89.0 - EPS), [])
        self.assertEqual(bounds("Månen", 90.0), [("IC", 0.0, "på")])

    def test_across_zero(self):
        found = bounds("Solen", 359.25)
        self.assertEqual(found[0][0::2], ("ASC", "före"))
        self.assertAlmostEqual(found[0][1], 0.75)

    def test_cusps_and_axes_once(self):
        self.assertEqual(bounds("Mars", 30.5), [("kusp 2", 0.5, "efter")])
        self.assertEqual(bounds("Mars", 270.5), [("MC", 0.5, "efter")])   # not cusp 10 again

    def test_axes_exempt_against_themselves_and_opposite(self):
        self.assertEqual(bounds("ASC", 0.0), [])
        self.assertEqual(bounds("MC", 270.0), [])
        # ASC near MC (possible far north) and near cusp 12 count.
        axes = {"ASC": 0.0, "MC": 0.5, "DSC": 180.0, "IC": 180.5}
        self.assertEqual(bounds("ASC", 0.0, axes, CUSPS), [("MC", 0.5, "före")])
        cusps = (0.0, 30.0, 60.0, 90.0, 120.0, 150.0, 180.0, 210.0, 240.0, 270.0, 300.0, 359.5)
        self.assertEqual(bounds("ASC", 0.0, AXES, cusps), [("kusp 12", 0.5, "efter")])

    def test_two_targets_sorted_by_written_distance(self):
        cusps = (0.0, 30.0, 60.0, 90.0, 91.0, 150.0, 180.0, 210.0, 240.0, 270.0, 300.0, 330.0)
        self.assertEqual([b[0] for b in bounds("Venus", 90.75, AXES, cusps)], ["kusp 5", "IC"])


# --- R4 the Sun --------------------------------------------------------------------------

class SunProximityTest(unittest.TestCase):
    def test_categories_at_their_limits(self):
        cazimi = 17 / 60
        self.assertEqual(fs.sun_proximity("Merkurius", cazimi, 0.0), "cazimi")
        self.assertEqual(fs.sun_proximity("Merkurius", cazimi + EPS, 0.0), "förbränd")
        self.assertEqual(fs.sun_proximity("Venus", 8.5, 0.0), "förbränd")
        self.assertEqual(fs.sun_proximity("Venus", 8.5 + EPS, 0.0), "under strålarna")
        self.assertEqual(fs.sun_proximity("Mars", 17.0, 0.0), "under strålarna")
        self.assertIsNone(fs.sun_proximity("Mars", 17.0 + EPS, 0.0))

    def test_before_the_sun_and_across_zero(self):
        self.assertEqual(fs.sun_proximity("Jupiter", 359.9, 0.1), "cazimi")
        self.assertEqual(fs.sun_proximity("Saturnus", 352.0, 1.0), "under strålarna")  # 9°

    def test_only_the_five_planets(self):
        for name in ("Månen", "Uranus", "Neptunus", "Pluto", "Chiron"):
            self.assertIsNone(fs.sun_proximity(name, 0.0, 0.0))


# --- R5 speed -------------------------------------------------------------------------------

class SpeedTest(unittest.TestCase):
    def test_ratio_uses_the_speed_truncated_to_arcseconds(self):
        # 0°34′05.9″ is written 0°34′05″ = 2045″; 2045 / 3600 / 1.383 = 0.41075…
        speed = (34 * 60 + 5.9) / 3600
        self.assertEqual(fs.speed_ratio("Merkurius", speed), Fraction(2045, 3600) / Fraction("1.383"))
        self.assertEqual(fs.ratio_text(fs.speed_ratio("Merkurius", speed)), "0,41")
        self.assertEqual(fs.speed_ratio("Merkurius", -speed), fs.speed_ratio("Merkurius", speed))

    def test_classes_at_the_limits(self):
        with mock.patch.dict(rules.MEAN_SPEEDS, {"Merkurius": Fraction(1)}):
            # 360″ = 0.1° per day: exactly 0.1×, which is not below 0.1.
            self.assertEqual(fs.speed_class(fs.speed_ratio("Merkurius", 0.1)), "långsam")
            self.assertEqual(fs.speed_class(fs.speed_ratio("Merkurius", 359.5 / 3600)), "nära station")
            self.assertIsNone(fs.speed_class(fs.speed_ratio("Merkurius", 0.5)))
            self.assertEqual(fs.speed_class(fs.speed_ratio("Merkurius", 1799.5 / 3600)), "långsam")

    def test_ratio_text_truncates(self):
        self.assertEqual(fs.ratio_text(Fraction(1999, 1000)), "1,99")
        self.assertEqual(fs.ratio_text(Fraction(1, 10)), "0,10")
        self.assertEqual(fs.ratio_text(Fraction(473, 100)), "4,73")

    def test_no_class_without_a_mean(self):
        for name in ("Solen", "Månen", "Chiron", "Nordnoden", "Lilith"):
            self.assertIsNone(fs.speed_ratio(name, 0.001))


# --- R6 dignity --------------------------------------------------------------------------------

class DignityTest(unittest.TestCase):
    def sign(self, name):
        return rules.SIGNS.index(name)

    def test_dignities(self):
        cases = {
            ("Merkurius", "Jungfrun"): ["eget tecken", "upphöjelse"],
            ("Merkurius", "Fiskarna"): ["exil", "fall"],
            ("Solen", "Lejonet"): ["eget tecken"],
            ("Solen", "Vattumannen"): ["exil"],
            ("Solen", "Väduren"): ["upphöjelse"],
            ("Solen", "Vågen"): ["fall"],
            ("Venus", "Jungfrun"): ["fall"],
            ("Venus", "Skorpionen"): ["exil"],
            ("Mars", "Kräftan"): ["fall"],
            ("Jupiter", "Stenbocken"): ["fall"],       # exil is Tvillingarna (modern rulers)
            ("Jupiter", "Tvillingarna"): ["exil"],
            ("Saturnus", "Väduren"): ["fall"],
            ("Månen", "Skorpionen"): ["fall"],
            ("Månen", "Stenbocken"): ["exil"],
            ("Pluto", "Oxen"): ["exil"],
            ("Uranus", "Lejonet"): ["exil"],
            ("Uranus", "Skorpionen"): [],
            ("Neptunus", "Jungfrun"): ["exil"],
        }
        for (planet, sign), expected in cases.items():
            self.assertEqual(fs.dignities(planet, self.sign(sign)), expected, (planet, sign))


# --- R7 balance ------------------------------------------------------------------------------------

class BalanceTest(unittest.TestCase):
    def test_counts(self):
        # Väduren eld kardinal, Oxen jord fast, Tvillingarna luft rörlig, Kräftan vatten kardinal.
        signs = {"Solen": 0, "Månen": 1, "Merkurius": 2, "Venus": 3, "Mars": 0}
        b = fs.balance(signs)
        self.assertEqual(b.elements, {"eld": ("Solen", "Mars"), "jord": ("Månen",),
                                      "luft": ("Merkurius",), "vatten": ("Venus",)})
        self.assertEqual(b.modalities, {"kardinal": ("Solen", "Venus", "Mars"), "fast": ("Månen",),
                                        "rörlig": ("Merkurius",)})
        self.assertEqual(b.polarities, {"maskulin": ("Solen", "Merkurius", "Mars"),
                                        "feminin": ("Månen", "Venus")})

    def test_only_planets_count(self):
        b = fs.balance({"Solen": 0, "Nordnoden": 1, "ASC": 1})
        self.assertEqual(sum(len(v) for v in b.elements.values()), 1)

    def test_hemispheres(self):
        found = dict(fs.hemispheres({"Solen": 1, "Månen": 10, "Mars": 4, "Venus": 7, "Chiron": 7}))
        self.assertEqual(found["östra"], ("Solen", "Månen"))
        self.assertEqual(found["västra"], ("Venus", "Mars"))
        self.assertEqual(found["över horisonten"], ("Månen", "Venus"))
        self.assertEqual(found["under horisonten"], ("Solen", "Mars"))


# --- R8 rulers -------------------------------------------------------------------------------------

S = {name: i for i, name in enumerate(rules.SIGNS)}
REFERENCE_SIGNS = {  # the 1970 chart
    "Solen": S["Stenbocken"], "Månen": S["Vågen"], "Merkurius": S["Stenbocken"],
    "Venus": S["Stenbocken"], "Mars": S["Fiskarna"], "Jupiter": S["Skorpionen"],
    "Saturnus": S["Oxen"], "Uranus": S["Vågen"], "Neptunus": S["Skorpionen"],
    "Pluto": S["Jungfrun"],
}


class RulerTest(unittest.TestCase):
    def test_chain_into_a_closed_loop(self):
        # Solen in Stenbocken -> Saturnus in Oxen -> Venus in Stenbocken -> Saturnus.
        path, end = fs.chain("Solen", REFERENCE_SIGNS["Solen"], REFERENCE_SIGNS)
        self.assertEqual(path, ("Solen", "Saturnus", "Venus", "Saturnus"))
        self.assertEqual(end, ("Venus", "Saturnus"))

    def test_chain_from_a_point(self):
        # Nordnoden in Fiskarna -> Neptunus in Skorpionen -> Pluto in Jungfrun ->
        # Merkurius in Stenbocken -> Saturnus -> Venus -> Saturnus.
        path, end = fs.chain("Nordnoden", S["Fiskarna"], REFERENCE_SIGNS)
        self.assertEqual(path, ("Nordnoden", "Neptunus", "Pluto", "Merkurius", "Saturnus",
                                "Venus", "Saturnus"))

    def test_final_dispositor(self):
        signs = dict(REFERENCE_SIGNS, Jupiter=S["Skytten"], Solen=S["Skytten"])
        self.assertEqual(fs.chain("Jupiter", S["Skytten"], signs), (("Jupiter",), ("Jupiter",)))
        self.assertEqual(fs.chain("Solen", S["Skytten"], signs), (("Solen", "Jupiter"), ("Jupiter",)))

    def test_several_endpoints(self):
        signs = dict(REFERENCE_SIGNS, Jupiter=S["Skytten"])
        ends = fs.endpoints(signs)
        self.assertEqual([e for e, _ in ends], [("Venus", "Saturnus"), ("Jupiter",)])
        self.assertEqual(dict(ends)[("Jupiter",)], ("Jupiter",))
        self.assertIn("Neptunus", dict(ends)[("Venus", "Saturnus")])

    def test_mutual_reception(self):
        self.assertEqual(fs.mutual_receptions(REFERENCE_SIGNS), [("Venus", "Saturnus")])
        self.assertEqual(fs.mutual_receptions(dict(REFERENCE_SIGNS, Saturnus=S["Väduren"])), [])

    def test_house_rulers_and_intercepted_signs(self):
        cusps = (25.0, 70.0, 100.0, 130.0, 160.0, 190.0, 205.0, 250.0, 280.0, 310.0, 340.0, 10.0)
        # Oxen (30-60) holds no cusp: inside house 1. Skorpionen (210-240): house 7.
        self.assertEqual(fs.intercepted(cusps), [(S["Oxen"], 1), (S["Skorpionen"], 7)])
        rulers = fs.house_rulers(cusps)
        self.assertEqual(rulers[0], (1, S["Väduren"], "Mars"))
        self.assertEqual(rulers[6], (7, S["Vågen"], "Venus"))
        self.assertEqual(rulers[11], (12, S["Väduren"], "Mars"))

    def test_no_intercepted_sign_with_equal_houses(self):
        self.assertEqual(fs.intercepted(tuple(float(5 + 30 * i) for i in range(12))), [])

    def test_ruled_houses(self):
        cusps = (25.0, 70.0, 100.0, 130.0, 160.0, 190.0, 205.0, 250.0, 280.0, 310.0, 340.0, 10.0)
        self.assertEqual(fs.ruled_houses("Mars", cusps), ((1, 12), ()))
        self.assertEqual(fs.ruled_houses("Venus", cusps), ((6, 7), (S["Oxen"],)))
        self.assertEqual(fs.ruled_houses("Pluto", cusps), ((), (S["Skorpionen"],)))


# --- R9 midpoint -------------------------------------------------------------------------------------

class MidpointTest(unittest.TestCase):
    def test_shorter_arc(self):
        self.assertEqual(fs.asc_mc_midpoint(0.0, 270.0), 315.0)
        self.assertEqual(fs.asc_mc_midpoint(350.0, 80.0), 35.0)
        self.assertEqual(fs.asc_mc_midpoint(100.0, 10.0), 55.0)

    def test_conjunctions(self):
        lons = {"Solen": 316.5, "Månen": 316.5 + EPS, "ASC": 0.0, "MC": 270.0, "Vertex": 314.0}
        found = fs.midpoint_contacts(315.0, lons)
        self.assertEqual([(n, o) for n, o, _ in found], [("Vertex", 1.0), ("Solen", 1.5)])


# --- R11-R13 -----------------------------------------------------------------------------------------

class SectTest(unittest.TestCase):
    def test_day_or_night(self):
        self.assertTrue(fs.is_day(7))
        self.assertTrue(fs.is_day(12))
        self.assertFalse(fs.is_day(6))
        self.assertFalse(fs.is_day(1))

    def test_mercury(self):
        self.assertEqual(fs.sect_of("Merkurius", 100.0, 90.0), "dag")    # (100 − 90) = 10
        self.assertEqual(fs.sect_of("Merkurius", 100.0, 110.0), "natt")  # 350
        self.assertEqual(fs.sect_of("Merkurius", 5.0, 355.0), "dag")     # 10, across zero
        self.assertEqual(fs.sect_of("Merkurius", 100.0, 100.0), "dag")   # 0 < 180

    def test_others(self):
        for p in ("Solen", "Jupiter", "Saturnus"):
            self.assertEqual(fs.sect_of(p, 0.0, 0.0), "dag")
        for p in ("Månen", "Venus", "Mars"):
            self.assertEqual(fs.sect_of(p, 0.0, 0.0), "natt")
        self.assertIsNone(fs.sect_of("Uranus", 0.0, 0.0))


class JoyAndHouseTypeTest(unittest.TestCase):
    def test_joy(self):
        self.assertTrue(fs.in_joy("Solen", 9))
        self.assertFalse(fs.in_joy("Solen", 3))
        self.assertTrue(fs.in_joy("Saturnus", 12))
        self.assertFalse(fs.in_joy("Uranus", 1))

    def test_house_type(self):
        self.assertEqual([fs.house_type(h) for h in (1, 2, 3, 10, 11, 12)],
                         ["hörnhus", "följande hus", "fallande hus"] * 2)


# --- R14 ---------------------------------------------------------------------------------------------

class SignBoundaryTest(unittest.TestCase):
    def test_flags(self):
        self.assertTrue(fs.crosses_sign(29.0, 31.0, 0))      # Väduren and Oxen
        self.assertFalse(fs.crosses_sign(28.0, 29.9, 0))
        self.assertTrue(fs.crosses_sign(359.0, 1.0, 0))      # Fiskarna and Väduren
        self.assertTrue(fs.crosses_sign(29.0, 91.0, 60))     # Väduren and Kräftan: 3 signs
        self.assertFalse(fs.crosses_sign(5.0, 64.0, 60))
        self.assertFalse(fs.crosses_sign(5.0, 184.0, 180))
        self.assertTrue(fs.crosses_sign(29.5, 179.5, 180))   # Väduren and Jungfrun: 5 signs
        self.assertFalse(fs.crosses_sign(29.5, 180.5, 180))  # Väduren and Vågen: 6
        self.assertFalse(fs.crosses_sign(350.0, 85.0, 90))   # Fiskarna and Tvillingarna: 3
        self.assertTrue(fs.crosses_sign(1.0, 239.0, 120))    # Väduren and Skorpionen: 5 signs


if __name__ == "__main__":
    unittest.main()
