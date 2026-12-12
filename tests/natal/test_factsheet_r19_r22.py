"""The yod (R1) and the rules R19-R22 of the fact sheet, with made-up positions,
plus a made-up chart north of the Arctic Circle (Porphyry).

Every expected value is worked out by hand in the comments; none comes from
running the fact sheet itself.
"""
import datetime as dt
import os
import unittest

from astrocal.core import ephemeris as eph
from astrocal.core.datafiles import parse_checksums, read_file
from astrocal.natal import asteroids, chart, factsheet as fs, rules

from .test_factsheet import (DATA, EPHE, HAVE_EPHE, PACKAGE_DIR, block, normal, section,
                             synthetic_chart)

EPS = 1e-9


def render(c, rows=()):
    return fs.render(c, list(rows), fs.Header("", "l", "u", "p", "c", "z", "AstroNatal 0"))


def kinds(found):
    return [(f.kind, tuple(g.name for g in f.groups), f.apex.name if f.apex else None)
            for f in found]


# --- R1 yod ------------------------------------------------------------------------

class YodTest(unittest.TestCase):

    def test_yod_within_orb(self):
        # Solen 0 sextil Månen 60, orb 0; Merkurius 212.5: 147.5 from Solen and 152.5
        # from Månen, both quincunxes 2°30′, the limit itself.
        found = fs.figures({"Solen": 0.0, "Månen": 60.0, "Merkurius": 212.5})
        self.assertEqual(kinds(found), [(rules.YOD, ("Solen", "Månen", "Merkurius"), "Merkurius")])
        self.assertEqual([(l.a.name, l.b.name, l.angle) for l in found[0].legs],
                         [("Solen", "Månen", 60), ("Solen", "Merkurius", 150),
                          ("Månen", "Merkurius", 150)])
        self.assertEqual(found[0].widest, 2.5)

    def test_quincunx_beyond_the_limit(self):
        # 2°31′ on both quincunxes: no yod.
        found = fs.figures({"Solen": 0.0, "Månen": 60.0, "Merkurius": 212.5 + 1 / 60})
        self.assertEqual(found, [])

    def test_sextile_limit(self):
        # The two quincunxes together bound the sextile's orb, so the 5°00′ limit
        # binds only through a group (A): apex Merkurius 212.5 / Venus 213.5.
        # Solen 0 - Merkurius 212.5: 147.5, orb 2°30′. Månen at 65 + x:
        # Venus 213.5 - (65 + x) = 148.5 - x, orb 1.5 + x. Solen - Månen 65 + x: orb 5 + x.
        yod = fs.figures({"Solen": 0.0, "Månen": 65.0, "Merkurius": 212.5, "Venus": 213.5})
        self.assertEqual(kinds(yod), [(rules.YOD, ("Solen", "Månen", "Merkurius/Venus"),
                                       "Merkurius/Venus")])
        self.assertEqual(yod[0].legs[0].orb, 5.0)
        none = fs.figures({"Solen": 0.0, "Månen": 65.0 + 1 / 60, "Merkurius": 212.5,
                           "Venus": 213.5})
        self.assertEqual(none, [])

    def test_other_legs_keep_five_degrees(self):
        # A T-square leg at 2°31′ still counts: the 2°30′ limit is the quincunx's alone.
        found = fs.figures({"Solen": 0.0, "Månen": 182.5 + 1 / 60, "Merkurius": 90.0})
        self.assertEqual([f.kind for f in found], [rules.T_SQUARE])

    def test_step_d_keeps_the_tighter_yod(self):
        # Two apexes 2° apart (not grouped) on the same sextile: they share two of
        # three groups, so D keeps the tighter, Merkurius 210 (orbs 0).
        found = fs.figures({"Solen": 0.0, "Månen": 60.0, "Merkurius": 210.0, "Venus": 212.0})
        self.assertEqual(kinds(found), [(rules.YOD, ("Solen", "Månen", "Merkurius"), "Merkurius")])

    def test_yod_beside_a_small_grand_trine(self):
        # Solen 0, Månen 60, Mars 120 is a small grand trine (trine 0-120, sextiles to 60);
        # Merkurius 210 is the apex of a yod on Solen-Månen. They share two groups but are
        # of different types, and E holds no yod: both are reported, in FIGURE_TYPES order.
        found = fs.figures({"Solen": 0.0, "Månen": 60.0, "Mars": 120.0, "Merkurius": 210.0})
        self.assertEqual(kinds(found), [
            (rules.SMALL_GRAND_TRINE, ("Solen", "Månen", "Mars"), "Månen"),
            (rules.YOD, ("Solen", "Månen", "Merkurius"), "Merkurius")])

    def test_rendered_with_its_apex(self):
        # Sun 10, Moon 70 (sextile), Mercury 220: 150 from both.
        text = render(synthetic_chart(Sun=10.0, Moon=70.0, Mercury=220.0))
        self.assertIn("- Yod: Solen, Månen, Merkurius; spets Merkurius; ben: Solen sextil Månen "
                      "0°00′; Solen kvinkunx Merkurius 0°00′; Månen kvinkunx Merkurius 0°00′; "
                      "vidaste ben 0°00′ (R1)", text)

    def test_not_in_r10(self):
        r10 = fs.rules_lines()[9]
        self.assertTrue(r10.startswith("R10 "))
        self.assertNotIn("yod", r10)
        self.assertIn("kvinkunxerna i en yod högst 2°30′", fs.rules_lines()[0])


# --- R19 houses --------------------------------------------------------------------

# Unequal cusps. Signs on the cusps: 1 Oxen, 2 Tvillingarna, 3 Kräftan, 4 Jungfrun,
# 5 Vågen, 6 Skorpionen, 7 Skytten, 8 and 9 Stenbocken, 10-12 Vattumannen. Without a
# cusp: Lejonet (in house 3, 100-160) and Fiskarna and Väduren (in house 12, 320-40,
# which crosses 0°: 80°00′).
CUSPS = (40.0, 70.0, 100.0, 160.0, 190.0, 220.0, 250.0, 280.0, 295.0, 300.0, 310.0, 320.0)
LONS = {
    "Solen": 200.0,       # Vågen, house 5: fall
    "Månen": 105.0,       # Kräftan, house 3: own sign; rules house 3
    "Merkurius": 345.0,   # Fiskarna, house 12: detriment and fall
    "Venus": 350.0,       # Fiskarna, house 12: exalted
    "Mars": 15.0,         # Väduren, house 12: own sign
    "Jupiter": 175.0,     # Jungfrun, house 4: no dignity
    "Saturnus": 5.0,      # Väduren, house 12: fall
    "Uranus": 65.0,       # Tvillingarna, house 1
    "Neptunus": 255.0,    # Skytten, house 7, retrograde
    "Pluto": 50.0,        # Oxen, house 1, retrograde: detriment
    "Nordnoden": 300.0,   # exactly on the cusp of house 10
    "Sydnoden": 120.0,    # house 3
    "Lilith": 230.0,      # house 6, which has no planet
    "Chiron": 85.0,       # house 2
    "Pallas": 90.0,       # house 2
    "Juno": 140.0,        # house 3
    "Vesta": 270.0,       # house 7
    "Lyckopunkten": 285.0,  # house 8
    "Vertex": 305.0,      # house 10
}


def house_sky(lons=LONS, cusps=CUSPS, speeds=None):
    speeds = dict({n: 1.0 for n in lons}, **(speeds or {"Neptunus": -0.01, "Pluto": -0.01}))
    houses = {n: chart.house_of(v, cusps) for n, v in lons.items()}
    return fs._Sky(dict(lons), speeds, houses, cusps, {}, {"Ceres": "saknas i asteroidlistan"})


class HouseTest(unittest.TestCase):

    def setUp(self):
        self.lines = fs._houses(house_sky())

    def line(self, h):
        return next(l for l in self.lines if l.startswith(f"- Hus {h} "))

    def test_sizes(self):
        self.assertEqual(fs.house_sizes(CUSPS),
                         [30.0, 30.0, 60.0, 30.0, 30.0, 30.0, 30.0, 15.0, 5.0, 10.0, 10.0, 80.0])

    def test_one_intercepted_sign(self):
        # House 3, Kräftan 10°: ruler Månen in its own sign and house; Lejonet inside,
        # ruled by Solen in fall in house 5.
        self.assertEqual(self.line(3),
                         "- Hus 3 (kusp 10°00′ Kräftan, 60°00′): härskare Månen, eget tecken, i "
                         "Kräftan i hus 3; planeter: Månen; övriga: Sydnoden och Juno; innesluter "
                         "Lejonet, härskare Solen, fall, i Vågen i hus 5 (R19)")

    def test_two_intercepted_signs_across_zero(self):
        # House 12 from 320 to 40: Fiskarna before Väduren, as the zodiac passes them.
        self.assertEqual(self.line(12),
                         "- Hus 12 (kusp 20°00′ Vattumannen, 80°00′): härskare Uranus, i "
                         "Tvillingarna i hus 1; planeter: Merkurius, Venus, Mars och Saturnus; "
                         "övriga: inga; innesluter Fiskarna, härskare Neptunus, retrograd, i "
                         "Skytten i hus 7; innesluter Väduren, härskare Mars, eget tecken, i "
                         "Väduren i hus 12 (R19)")
        self.assertEqual(fs.intercepted_in(12, CUSPS), [11, 0])

    def test_ruler_conditions(self):
        self.assertIn("härskare Venus, upphöjelse, i Fiskarna i hus 12;", self.line(1))
        self.assertIn("härskare Merkurius, exil och fall, i Fiskarna i hus 12;", self.line(2))
        self.assertIn("härskare Jupiter, i Jungfrun i hus 4;", self.line(7))
        self.assertIn("härskare Saturnus, fall, i Väduren i hus 12;", self.line(8))
        self.assertEqual(self.line(6),
                         "- Hus 6 (kusp 10°00′ Skorpionen, 30°00′): härskare Pluto, retrograd, "
                         "exil, i Oxen i hus 1; planeter: inga; övriga: Lilith (R19)")

    def test_planets_and_others(self):
        self.assertIn("; planeter: Uranus och Pluto; övriga: inga (R19)", self.line(1))
        self.assertIn("; planeter: inga; övriga: Chiron och Pallas (R19)", self.line(2))
        # Nordnoden exactly on the cusp belongs to house 10.
        self.assertIn("; planeter: inga; övriga: Nordnoden och Vertex (R19)", self.line(10))
        self.assertIn("; planeter: Neptunus; övriga: Vesta (R19)", self.line(7))
        # Ceres has no position: in no house.
        self.assertFalse(any("Ceres" in l for l in self.lines))

    def test_summary_lines(self):
        self.assertEqual(self.lines[-4:], [
            "- Tecken på två kuspar: Stenbocken (hus 8 och 9); Vattumannen (hus 10, 11 och 12) (R19)",
            # Ruler of house 3, Månen, stands in house 3.
            "- Härskare i eget hus: hus 3 (Månen) (R19)",
            # House 1: Venus in 12; house 12: Uranus in 1. Houses 10 and 11 (Uranus, in 1)
            # give nothing: Venus, the ruler of 1, is not in 10 or 11.
            "- Ömsesidigt husutbyte: hus 1 och hus 12 (R19)",
            "- Hus utan planeter: 2, 6, 8, 9, 10 och 11 (R19)"])

    def test_exchange_each_pair_once(self):
        # Houses 1 and 5 are both ruled by Venus (Oxen, Vågen). Venus in house 12 and
        # Uranus (12) in house 1: (1, 12). Mercury (2 and 4) in house 7 and Jupiter (7)
        # in house 2: (2, 7) once; 4 - 7 is no exchange, Jupiter is not in 4.
        lons = dict(LONS, Merkurius=255.5, Jupiter=75.0)
        lines = fs._houses(house_sky(lons))
        self.assertIn("- Ömsesidigt husutbyte: hus 1 och hus 12; hus 2 och hus 7 (R19)", lines)
        self.assertEqual(fs.house_exchanges(CUSPS, house_sky(lons).houses), [(1, 12), (2, 7)])

    def test_nothing_found(self):
        # Equal houses from 0°: every sign on one cusp, nothing intercepted.
        cusps = tuple(30.0 * i for i in range(12))
        lons = {"Solen": 75.0, "Månen": 135.0, "Merkurius": 195.0, "Venus": 255.0,
                "Mars": 315.0, "Jupiter": 15.0, "Saturnus": 105.0, "Uranus": 165.0,
                "Neptunus": 225.0, "Pluto": 285.0}
        # Rulers: 1 Mars (11), 2 Venus (9), 3 Merkurius (7), 4 Månen (5), 5 Solen (3),
        # 6 Merkurius (7), 7 Venus (9), 8 Pluto (10), 9 Jupiter (1), 10 Saturnus (4),
        # 11 Uranus (6), 12 Neptunus (8): none at home, no pair. The planets fill houses
        # 1 and 3-11: 2 and 12 are empty.
        lines = fs._houses(house_sky(lons, cusps, speeds={}))
        self.assertEqual(lines[-4:], ["- Tecken på två kuspar: inga (R19)",
                                      "- Härskare i eget hus: inga (R19)",
                                      "- Ömsesidigt husutbyte: inga (R19)",
                                      "- Hus utan planeter: 2 och 12 (R19)"])
        self.assertTrue(all("innesluter" not in l for l in lines))

    def test_in_the_sheet_after_rulers(self):
        # Synthetic chart: no asteroid list, so Ceres-Vesta have no position.
        text = render(synthetic_chart())
        part = section(text, 3)
        self.assertLess(part.index("### Härskare"), part.index("### Hus\n"))
        self.assertLess(part.index("### Hus\n"), part.index("### Element, modalitet"))
        houses = part[part.index("### Hus\n"):part.index("### Element")]
        for name in rules.BIG_ASTEROIDS:
            self.assertNotIn(name, houses)
        # Mars 100: Kräftan, house 4, in fall.
        self.assertIn("- Hus 1 (kusp 0°00′ Väduren, 30°00′): härskare Mars, fall, i Kräftan i hus 4;",
                      houses)


# --- R20 moon phase --------------------------------------------------------------------

PHASES = ["nymåne", "tilltagande skära", "första kvarteret", "tilltagande gibbös måne",
          "fullmåne", "spridande fas", "sista kvarteret", "balsamisk fas"]


class MoonPhaseTest(unittest.TestCase):

    def test_every_phase_and_boundary(self):
        for k, name in enumerate(PHASES):
            with self.subTest(k=k):
                self.assertEqual(fs.moon_phase(0.0, 45.0 * k), (45.0 * k, name))
                self.assertEqual(fs.moon_phase(0.0, 45.0 * k + 22.5)[1], name)
                before = fs.moon_phase(0.0, 45.0 * k - EPS)[1]
                self.assertEqual(before, PHASES[k - 1])

    def test_angle_across_zero(self):
        # Sun 300, Moon 30: 30 - 300 = -270, mod 360 = 90.
        self.assertEqual(fs.moon_phase(300.0, 30.0), (90.0, "första kvarteret"))
        # Moon just behind the Sun: 359°59′, balsamic.
        angle, name = fs.moon_phase(10.0, 10.0 - EPS)
        self.assertEqual((fs.arc(angle), name), ("359°59′", "balsamisk fas"))

    def test_last_quarter_just_past_270(self):
        # As in the reference chart: 270°03′ is past the boundary at 270.
        angle, name = fs.moon_phase(0.0, 270.05)
        self.assertEqual((fs.arc(angle), name), ("270°03′", "sista kvarteret"))
        angle, name = fs.moon_phase(0.0, 270.0 - EPS)
        self.assertEqual((fs.arc(angle), name), ("269°59′", "spridande fas"))

    def test_lines_in_sun_and_moon_blocks(self):
        # Sun 10, Moon 50: 40°, new moon.
        text = render(synthetic_chart())
        for name in ("Solen", "Månen"):
            self.assertIn("- Månfas: 40°00′, nymåne (R20)\n", block(text, name))
        self.assertEqual(text.count("- Månfas:"), 2)


# --- R21 morning or evening star --------------------------------------------------------

class StarTest(unittest.TestCase):

    def test_sides(self):
        self.assertEqual(fs.star_text(5.0, 10.0), "morgonstjärna, 5°00′ väster om Solen")
        self.assertEqual(fs.star_text(10.0 + 18 + 53.5 / 60, 10.0),
                         "aftonstjärna, 18°53′ öster om Solen")
        self.assertEqual(fs.star_text(10.0, 10.0), "i konjunktion med Solen")
        self.assertEqual(fs.star_text(10.0 + EPS, 10.0), "aftonstjärna, 0°00′ öster om Solen")

    def test_across_zero(self):
        # Sun 355, planet 5: 10° east. Sun 5, planet 355: 10° west.
        self.assertEqual(fs.star_text(5.0, 355.0), "aftonstjärna, 10°00′ öster om Solen")
        self.assertEqual(fs.star_text(355.0, 5.0), "morgonstjärna, 10°00′ väster om Solen")

    def test_lines_only_for_mercury_and_venus(self):
        # Sun 10, Mercury 25 (east), Venus 340 (30° west).
        text = render(synthetic_chart())
        self.assertIn("- Morgon- eller aftonstjärna: aftonstjärna, 15°00′ öster om Solen (R21)",
                      block(text, "Merkurius"))
        self.assertIn("- Morgon- eller aftonstjärna: morgonstjärna, 30°00′ väster om Solen (R21)",
                      block(text, "Venus"))
        self.assertEqual(text.count("- Morgon- eller aftonstjärna:"), 2)

    def test_rule_says_nothing_about_visibility(self):
        r21 = fs.rules_lines()[20]
        self.assertTrue(r21.startswith("R21 "))
        self.assertIn("R21 säger ingenting om huruvida planeten syns.", r21)


# --- R22 degree 0 or 29 --------------------------------------------------------------------

class EdgeDegreeTest(unittest.TestCase):

    def test_degrees(self):
        for within, expected in ((0.0, 0), (59 / 60, 0), (1.0, None), (28 + 59 / 60, None),
                                 (29.0, 29), (29 + 59 / 60, 29)):
            for sign in (0, 5, 11):
                with self.subTest(within=within, sign=sign):
                    self.assertEqual(fs.edge_degree(30.0 * sign + within), expected)

    def test_lines_in_blocks(self):
        # Sun 29°30′ Väduren; Mercury 28°59′ Oxen (not listed); Node 0°12′ Lejonet and
        # its south node 0°12′ Vattumannen; Vertex 29°30′ (not an R22 point); ASC 0°, MC 270.
        c = synthetic_chart(Sun=29.5, Mercury=58 + 59.5 / 60, **{"Node (M)": 120.2},
                            Vertex=89.5)
        text = render(c)
        self.assertIn("- Position: 29°30′ Väduren, hus 1 (beräknat)\n- Grad: 29° i tecknet (R22)\n",
                      block(text, "Solen"))
        self.assertNotIn("(R22)", block(text, "Merkurius"))
        node = block(text, "Nordnoden")
        self.assertIn("- Grad: 0° i tecknet (R22)\n", node)
        self.assertIn("- Grad, Sydnoden: 0° i tecknet (R22)\n", node)
        self.assertNotIn("(R22)", block(text, "Vertex"))
        self.assertIn("- Grad: 0° i tecknet (R22)\n", block(text, "ASC"))
        self.assertIn("- Grad: 0° i tecknet (R22)\n", block(text, "MC"))

    def test_south_node_alone(self):
        # Node 15° and its south node 15°: no line in either form.
        text = render(synthetic_chart(**{"Node (M)": 135.0}))
        self.assertNotIn("(R22)", block(text, "Nordnoden"))


# --- north of the Arctic Circle ------------------------------------------------------------

TROMSO_UTC = dt.datetime(2001, 6, 21, 10, 0, tzinfo=dt.timezone.utc)   # 12.00 local (CEST)
TROMSO_LAT, TROMSO_LON = 69.65, 18.96


def tromso_parts():
    eph.set_ephemeris_dir(EPHE)
    try:
        c = chart.compute(TROMSO_UTC, TROMSO_LAT, TROMSO_LON)
        with open(os.path.join(DATA, "checksums.sha256"), encoding="utf-8") as fh:
            pinned = parse_checksums(fh.read())
        _, raw = read_file(os.path.join(DATA, "asteroids.csv"), pinned["asteroids.csv"])
        rows = asteroids.compute(asteroids.parse(raw), c.jd, c.cusps, pinned)
    finally:
        eph.set_ephemeris_dir(PACKAGE_DIR)
    return c, rows


@unittest.skipUnless(HAVE_EPHE, "data/ephe/seas_18.se1 not present")
class ArcticTest(unittest.TestCase):

    def test_sheet_builds_with_porphyry(self):
        c, rows = tromso_parts()
        self.assertEqual(c.house_system, chart.PORPHYRY)
        text = render(c, rows)
        part = section(text, 3)
        houses = part[part.index("### Hus\n"):part.index("### Element")]
        lines = [l for l in houses.splitlines() if l.startswith("- ")]
        self.assertEqual(len(lines), 16)
        self.assertTrue(all(l.endswith(" (R19)") for l in lines))
        sizes = fs.house_sizes(c.cusps)
        self.assertAlmostEqual(sum(sizes), 360.0, places=9)
        for h in range(1, 13):
            self.assertTrue(lines[h - 1].startswith(f"- Hus {h} (kusp "))
        self.assertEqual(text.count("- Månfas:"), 2)
        self.assertEqual(text.count("- Morgon- eller aftonstjärna:"), 2)


if __name__ == "__main__":
    c, rows = tromso_parts()
    text = render(c, rows)
    part = section(text, 3)
    print(part[part.index("### Hus\n"):part.index("### Element")])
