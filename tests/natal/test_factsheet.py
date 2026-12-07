"""The fact sheet as a whole (docs/natal-faktaark.md): the locked reference
file, determinism, the "Regler" section against natal.rules, escaping, and
R5 against astro-seek's ratios.

tests/natal/fixtures/faktaark_1970.md locks the output against unintended
changes; it does not prove the rules right (test_factsheet_rules does).
After an intended change, write it again with

    python -m tests.natal.test_factsheet --write
"""
import os
import re
import sys
import datetime as _dt
import unittest
import zoneinfo
from fractions import Fraction
from unittest import mock

from astrocal.core import ephemeris as eph
from astrocal.core.datafiles import parse_checksums, read_file
from astrocal.natal import APP_NAME, APP_VERSION, api, asteroids, chart, factsheet as fs, rules, selftest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
EPHE = os.path.join(DATA, "ephe")
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
SHEET = os.path.join(FIXTURES, "faktaark_1970.md")
ASTROSEEK = os.path.join(FIXTURES, "astroseek_1970_natal.txt")
PACKAGE_DIR = os.path.dirname(os.path.abspath(eph.__file__))
HAVE_EPHE = os.path.isfile(os.path.join(EPHE, "seas_18.se1"))

REFERENCE_HEADER = fs.Header(
    "", "1970-01-01 00:00 CET (UTC+1)", "1969-12-31 23:00 UTC", "Stockholm, Sweden",
    api.coordinates(selftest.REFERENCE_LAT, selftest.REFERENCE_LON), "Europe/Stockholm",
    f"{APP_NAME} {APP_VERSION}")


def reference_parts():
    """The reference chart and its 196 asteroid rows, every file as pinned."""
    eph.set_ephemeris_dir(EPHE)
    try:
        c = chart.compute(selftest.REFERENCE_UTC, selftest.REFERENCE_LAT, selftest.REFERENCE_LON)
        with open(os.path.join(DATA, "checksums.sha256"), encoding="utf-8") as fh:
            pinned = parse_checksums(fh.read())
        _, raw = read_file(os.path.join(DATA, "asteroids.csv"), pinned["asteroids.csv"])
        rows = asteroids.compute(asteroids.parse(raw), c.jd, c.cusps, pinned)
    finally:
        eph.set_ephemeris_dir(PACKAGE_DIR)
    return c, rows


def reference_zone():
    """Stockholm around the reference time: CET, UTC+1 (Sweden had no summer
    time 1950-1979), so the locked file does not depend on installed zone data.
    The change to summer time is tested with a real zone in TimeLabelTest."""
    return _dt.timezone(_dt.timedelta(hours=1), "CET")


def reference_shifted():
    """R19: the reference chart at UTC − and + 15 minutes, as the app computes them."""
    eph.set_ephemeris_dir(EPHE)
    try:
        return api.shifted_charts(selftest.REFERENCE_UTC, selftest.REFERENCE_LAT,
                                  selftest.REFERENCE_LON, reference_zone())
    finally:
        eph.set_ephemeris_dir(PACKAGE_DIR)


def reference_sheet() -> str:
    c, rows = reference_parts()
    return fs.render(c, rows, REFERENCE_HEADER, reference_shifted())


def section(text, number):
    start = text.index(f"\n## {number}.")
    end = text.find("\n## ", start + 1)
    return text[start:end if end >= 0 else None]


@unittest.skipUnless(HAVE_EPHE, "data/ephe/seas_18.se1 not present")
class ReferenceFileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart, cls.rows = reference_parts()
        cls.shifted = reference_shifted()
        cls.text = fs.render(cls.chart, cls.rows, REFERENCE_HEADER, cls.shifted)

    def test_matches_the_locked_file_byte_for_byte(self):
        with open(SHEET, "rb") as fh:
            locked = fh.read()
        self.assertEqual(self.text.encode("utf-8"), locked)

    def test_same_input_same_text(self):
        self.assertEqual(fs.render(self.chart, self.rows, REFERENCE_HEADER, self.shifted), self.text)

    def test_sections_in_order(self):
        headings = re.findall(r"^## (.+)$", self.text, re.M)
        self.assertEqual(headings, ["1. Huvud", "2. Regler", "3. Horoskopets struktur",
                                    "4. Faktorer", "5. Asteroidkontakter", "6. Bilaga"])
        blocks = re.findall(r"^### (.+)$", section(self.text, 4), re.M)
        self.assertEqual(tuple(blocks), rules.FACTORS)

    def test_every_fact_line_is_labelled(self):
        label = re.compile(r"\((beräknat|R\d+)\)(; .*\(R1[45]\))*:?$")
        for number in (3, 4, 5):
            for line in section(self.text, number).splitlines():
                if line.startswith(("- ", "  - ")):
                    self.assertRegex(line, label)
        self.assertIn("### Positioner (beräknat)", self.text)

    def test_header(self):
        head = section("\n" + self.text, 1)
        self.assertIn("- Regelversion: 1\n", head)
        self.assertIn(f"- App: {APP_NAME} {APP_VERSION}\n", head)
        self.assertIn("- Hussystem: Placidus\n", head)

    def test_appendix_has_every_asteroid_row(self):
        rows = re.findall(r"^\| (\d+) \| ", section(self.text, 6), re.M)
        self.assertEqual(rows[-196:], [str(n) for n in range(1, 197)])
        self.assertIn("| 31 | Group 2 | Lysithea | – | – | – |  | inte beräknad |", self.text)

    def test_r5_ratios_round_to_astroseek(self):
        # Decision G1: the ratio of the speed as written, rounded to two
        # decimals here only, is astro-seek's for Mercury to Pluto.
        with open(ASTROSEEK, encoding="utf-8") as fh:
            theirs = dict(re.findall(r"^(\w+): -?[\d°’]+ \(\w+, cca ([\d.]+)x avg speed\)", fh.read(), re.M))
        for name in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"):
            with self.subTest(name):
                ratio = fs.speed_ratio(rules.CHART_NAMES[name], self.chart.row(name).speed)
                self.assertEqual(f"{float(ratio):.2f}", f"{float(theirs[name]):.2f}")

    def test_reference_conclusions(self):
        # Worked out by hand from the positions in the reference file.
        t = self.text
        self.assertIn("- Stellium i tecken: Stenbocken: Solen, Merkurius och Venus (R1)", t)
        self.assertIn("- Ömsesidig reception: Venus och Saturnus (R8)", t)
        self.assertIn("- Nattfödd: Solen i hus 3 (R11)", t)
        self.assertIn("- Axel- och husgräns: 0°22′ efter ASC (R3)", t)          # Uranus 8°43′ Vågen
        self.assertIn("- Solnärhet: förbränd, 5°42′ från Solen (R4)", t)        # Venus
        self.assertIn("- Sydnoden: 15°17′ Jungfrun, hus 11 (R15)", t)
        self.assertIn("- Mittpunkt: 25°16′ Lejonet (R9)", t)


class RulesSectionTest(unittest.TestCase):
    def test_one_line_per_rule(self):
        lines = fs.rules_lines()
        self.assertEqual([l.split(" ")[0] for l in lines], [f"R{n}" for n in range(1, 20)])

    def test_values_come_from_the_constants(self):
        def arcmin(m):
            return f"{m // 60}°{m % 60:02d}′"
        text = "\n".join(fs.rules_lines())
        expected = [
            f"varje ben högst {arcmin(rules.FIGURE_ORB_ARCMIN)}",
            f"punkter inom {arcmin(rules.FIGURE_GROUP_ARCMIN)}",
            f"konjunktion högst {arcmin(rules.ASTEROID_CONJUNCTION_ARCMIN)}",
            f"opposition högst {arcmin(rules.ASTEROID_ASPECT_ARCMIN)}",
            f"högst {arcmin(rules.BOUNDARY_ARCMIN)} från",
            f"konjunktion högst {arcmin(rules.MIDPOINT_ARCMIN)} med Solen–Pluto, Nordnoden, "
            f"Lilith, Chiron, Lyckopunkten och Vertex.",
            f"halvsextil 30°, halvkvadrat 45°, kvintil 72°, sesquikvadrat 135°, bikvintil 144° "
            f"och kvinkunx 150°, högst {arcmin(rules.MINOR_ORB_ARCMIN)}",
            "konjunktion, kvadrat, trigon och opposition högst 7°00′ (10°00′ om Solen eller "
            "Månen ingår), sextil högst 4°00′ (5°30′ om Solen eller Månen ingår)",
            "halvkvadrat, kvintil, sesquikvadrat och bikvintil flaggas aldrig",
            f"minst {rules.STELLIUM_MIN} av",
            f"±{rules.STATION_SEARCH_DAYS} dygn",
            f"Inte med i version {rules.RULES_VERSION}",
        ]
        expected += [f"{n} högst {arcmin(m)}" for n, m in rules.SUN_PROXIMITY]
        expected += [f"{s} {r}" for s, r in zip(rules.SIGNS, rules.RULERS)]
        expected += [f"{p} {rules.SIGNS[s]}" for p, s in rules.EXALTATIONS.items()]
        expected += [f"{p} hus {h}" for p, h in rules.JOYS.items()]
        expected += [f"{rules.ASPECT_NAMES[k]} {v}" for k, v in rules.SIGN_DISTANCE.items()]
        for piece in expected:
            self.assertIn(piece, text)
        for mean in ("Merkurius 1,383", "Venus 1,198", "Mars 0,524", "Jupiter 0,0828",
                     "Saturnus 0,0335", "Uranus 0,0115", "Neptunus 0,0064", "Pluto 0,0038"):
            self.assertIn(mean, text)

    def test_a_changed_constant_changes_the_text(self):
        with mock.patch.object(rules, "FIGURE_ORB_ARCMIN", 240):
            self.assertIn("varje ben högst 4°00′", fs.rules_lines()[0])
        with mock.patch.dict(rules.MEAN_SPEEDS, {"Merkurius": Fraction("1.5")}):
            self.assertIn("Merkurius 1,5,", fs.rules_lines()[4])
        with mock.patch.object(rules, "SUN_PROXIMITY", (("cazimi", 16),)):
            self.assertIn("cazimi högst 0°16′; bara", fs.rules_lines()[3])
        with mock.patch.object(rules, "JOYS", {"Solen": 5}):
            self.assertEqual(fs.rules_lines()[11], "R12 Glädje: Solen hus 5.")
        with mock.patch.object(rules, "MINOR_ORB_ARCMIN", 90):
            self.assertIn("kvinkunx 150°, högst 1°30′ (härlett", fs.rules_lines()[16])
        with mock.patch.object(rules, "FOCUS_ORB_ARCMIN", 30):
            self.assertIn("exakt orb högst 0°30′", fs.rules_lines()[17])
        with mock.patch.object(rules, "ASTEROID_CONJUNCTION_ARCMIN", 90):
            self.assertIn("konjunktion högst 1°30′ mot ASC", fs.rules_lines()[1])

    @unittest.skipUnless(HAVE_EPHE, "data/ephe/seas_18.se1 not present")
    def test_the_sheet_prints_the_rules_used(self):
        c, rows = reference_parts()
        with mock.patch.object(rules, "BOUNDARY_ARCMIN", 30):
            text = fs.render(c, rows, REFERENCE_HEADER)
        self.assertIn("faktor högst 0°30′ från", section(text, 2))
        self.assertIn("- Axel- och husgräns: 0°22′ efter ASC (R3)", text)       # Uranus, within 0°30′
        self.assertNotIn("0°53′ efter kusp 2", text)                           # Jupiter, beyond it


def synthetic_chart(**lons):
    """A chart with made-up positions (chart names); the rest spread out."""
    base = {"Sun": 10.0, "Moon": 50.0, "Mercury": 25.0, "Venus": 340.0, "Mars": 100.0,
            "Jupiter": 140.0, "Saturn": 170.0, "Uranus": 205.0, "Neptune": 230.0,
            "Pluto": 265.0, "Node (M)": 290.0, "Node (T)": 290.0, "Lilith (M)": 315.0,
            "Lilith (T)": 315.0, "Chiron": 75.0, "Fortune": 125.0, "Vertex": 185.0,
            "ASC": 0.0, "MC": 270.0}
    base.update(lons)
    cusps = tuple(normal(base["ASC"] + 30.0 * i) for i in range(12))
    rows = tuple(chart.Point(n, base[n], 1.0, chart.house_of(base[n], cusps))
                 for n in base if n not in ("ASC", "MC"))
    angles = {"ASC": base["ASC"], "MC": base["MC"], "DSC": normal(base["ASC"] + 180.0),
              "IC": normal(base["MC"] + 180.0)}
    angles = {k: chart.Point(k, v, 360.0, chart.house_of(v, cusps)) for k, v in angles.items()}
    return chart.Chart(2440587.5, 0.0, 0.0, chart.PLACIDUS, cusps, rows, angles, False, 0.0)


def normal(x):
    return x % 360.0


def asteroid_row(order, name, number, lon, speed=0.0, c=None):
    entry = asteroids.Entry(1, "G", order, name, number, "seas_18", "")
    if lon is None:
        return asteroids.Row(entry, asteroids.MISSING)
    return asteroids.Row(entry, asteroids.OK, lon, speed, chart.house_of(lon, c.cusps))


def block(text, name):
    start = text.index(f"\n### {name}\n") + 1
    end = text.find("\n\n###", start)
    end2 = text.find("\n\n## ", start)
    return text[start:min(e for e in (end, end2) if e >= 0) + 1]


class RenderTest(unittest.TestCase):
    def render(self, c, alias=""):
        h = fs.Header(alias, "l", "u", "p", "c", "z", "AstroNatal 0")
        return fs.render(c, [], h)

    def test_south_node_r15_in_both_blocks(self):
        text = self.render(synthetic_chart(**{"Mars": 100.0, "Node (M)": 280.5}))
        self.assertRegex(text, r"- Mars opposition Nordnoden, orb 0°30′, \w+ \(beräknat\); "
                               r"alltså Mars konjunktion Sydnoden \(R15\)")
        self.assertRegex(text, r"- Nordnoden opposition Mars, orb 0°30′, \w+ \(beräknat\); "
                               r"alltså Sydnoden konjunktion Mars \(R15\)")

    def test_r15_mirrors_every_mirrored_aspect(self):
        # Nordnoden 290°. Mars 100° + v: each aspect v from Mars, mirrored to 180 − v,
        # with the same orb (0°30′) and the same direction as the line itself.
        mirrors = {0: "opposition", 60: "trigon", 90: "kvadrat", 120: "sextil", 180: "konjunktion",
                   30: "kvinkunx", 150: "halvsextil", 45: "sesquikvadrat", 135: "halvkvadrat"}
        names = {0: "konjunktion", 60: "sextil", 90: "kvadrat", 120: "trigon", 180: "opposition",
                 30: "halvsextil", 150: "kvinkunx", 45: "halvkvadrat", 135: "sesquikvadrat",
                 72: "kvintil", 144: "bikvintil"}
        for v, name in names.items():
            with self.subTest(v=v):
                text = self.render(synthetic_chart(**{"Mars": normal(290.0 - v - 0.5),
                                                      "Node (M)": 290.0}))
                line = re.search(rf"^  - Nordnoden {name} Mars, orb 0°30′, (\w+) \((\w+)\)(.*)$",
                                 text, re.M)
                self.assertIsNotNone(line)
                if v in mirrors:
                    self.assertEqual(line.group(3), f"; alltså Sydnoden {mirrors[v]} Mars (R15)")
                    self.assertRegex(text, rf"  - Mars {name} Nordnoden, orb 0°30′, {line.group(1)} "
                                           rf"\({line.group(2)}\); alltså Mars {mirrors[v]} Sydnoden \(R15\)")
                else:
                    self.assertEqual(line.group(3), "")

    def test_r15_mirror_is_checked_by_r14(self):
        # Nordnoden 29°30′ Väduren (sign 0), so Sydnoden 29°30′ Vågen (sign 6).
        # Mars 29°00′ Lejonet (sign 4): trigon 0°30′, 4 signs; mirror sextil to
        # Sydnoden, 2 signs: no flag on either.
        text = self.render(synthetic_chart(**{"Node (M)": 29.5, "Mars": 149.0}))
        self.assertRegex(text, r"  - Nordnoden trigon Mars, orb 0°30′, \w+ \(beräknat\); "
                               r"alltså Sydnoden sextil Mars \(R15\)\n")
        # Mars 0°30′ Jungfrun (sign 5): trigon 1°00′ over 5 signs, flagged; the
        # mirror sextil to Sydnoden is 1 sign, flagged too.
        text = self.render(synthetic_chart(**{"Node (M)": 29.5, "Mars": 150.5}))
        self.assertRegex(text, r"  - Nordnoden trigon Mars, orb 1°00′, \w+ \(beräknat\); "
                               r"över teckengräns \(R14\); alltså Sydnoden sextil Mars \(R15\); "
                               r"över teckengräns \(R14\)\n")

    def test_focus_comes_first_in_section_3(self):
        text = self.render(synthetic_chart())
        self.assertIn("## 3. Horoskopets struktur\n\n### Tyngdpunkter\n\n- Solen, Månen och ASC: ", text)
        self.assertLess(text.index("### Tyngdpunkter"), text.index("### Figurer"))

    def test_rulers_without_sun_or_reception(self):
        # ASC 0° Väduren: Mars rules it; Mars 10° Kräftan (fall), hus 4, 90° from Solen.
        # Månen in Oxen is ruled by Venus, so no reception.
        text = self.render(synthetic_chart())
        self.assertIn("- Horoskopets härskare: Mars (ASC i Väduren), 10°00′ Kräftan, hus 4, direkt; "
                      "värdighet fall (R18)\n", text)

    def test_rulers_with_sun_and_reception(self):
        # Mars 15° Stenbocken (upphöjelse), Saturnus 5° Väduren (fall), 5° from Solen at 10°:
        # förbränd; each in the other's sign: reception. MC 270° Stenbocken: Saturnus rules it.
        text = self.render(synthetic_chart(Mars=285.0, Saturn=5.0))
        self.assertIn("- Horoskopets härskare: Mars (ASC i Väduren), 15°00′ Stenbocken, hus 10, direkt; "
                      "värdighet upphöjelse; ömsesidig reception med Saturnus (R18)\n", text)
        self.assertIn("- MC:s härskare: Saturnus (MC i Stenbocken), 5°00′ Väduren, hus 1, direkt; "
                      "värdighet fall; förbränd; ömsesidig reception med Mars (R18)\n", text)

    def test_without_asteroids(self):
        text = self.render(synthetic_chart())
        self.assertIn("- Asteroidlistan saknas; inga kontakter prövade (R2)", text)
        self.assertIn("### Asteroider, 0 rader (beräknat)", text)
        for name in rules.BIG_ASTEROIDS:
            self.assertIn(f"### {name}\n\n- Position: ingen, asteroidlistan saknas (R16)\n\n", text)

    def render_with(self, c, rows):
        return fs.render(c, rows, fs.Header("", "l", "u", "p", "c", "z", "AstroNatal 0"))

    def test_large_asteroids_and_minor_aspects(self):
        # Solen 10°, Jupiter 41°30′ (halvsextil, orb 1°30′, both 1°/day: separating).
        # Ceres 12°30′ at 0°15′/day: conjunction with Solen, orb 2°30′, closing (applying).
        # Psyche 11°30′: R2 conjunction with Solen 1°30′; Eros 70°15′: R2 sextile 0°15′.
        c = synthetic_chart(Jupiter=41.5)
        rows = [asteroid_row(1, "Ceres", 1, 12.5, 0.25, c), asteroid_row(2, "Pallas", 2, None),
                asteroid_row(5, "Psyche", 16, 11.5, 0.2, c), asteroid_row(6, "Eros", 433, 70.25, 0.5, c)]
        text = self.render_with(c, rows)
        sun = block(text, "Solen")
        self.assertIn("  - Solen konjunktion Ceres, orb 2°30′, applicerande (R16)", sun)
        # Venus at 340° is an exact halvsextil too (0°00′), so it comes first.
        self.assertIn("- Mindre aspekter (R17):\n  - Solen halvsextil Venus, orb 0°00′, separerande (R17)\n"
                      "  - Solen halvsextil Jupiter, orb 1°30′, separerande (R17)\n", sun)
        self.assertIn("- Asteroider kring Solen (R2):\n  - Solen konjunktion Psyche (MPC 16), "
                      "orb 1°30′ (R2)\n- Asteroidaspekter (R2):\n  - Solen sextil Eros (MPC 433), "
                      "orb 0°15′ (R2)", sun)
        ceres = block(text, "Ceres")
        self.assertTrue(ceres.startswith("### Ceres\n\n- Position: 12°30′ Väduren, hus 1 (beräknat)\n"
                                         "- Rörelse: direkt, 0°15′00″ per dygn (beräknat)\n"))
        self.assertIn("- Aspekter (R16):", ceres)
        self.assertIn("  - Ceres konjunktion Solen, orb 2°30′, applicerande (R16)", ceres)
        self.assertNotIn("Asteroider kring", ceres)            # no R2 for Ceres-Vesta
        self.assertEqual(block(text, "Pallas"), "### Pallas\n\n- Position: ingen, fil saknas (R16)\n")
        self.assertEqual(block(text, "Juno"),
                         "### Juno\n\n- Position: ingen, saknas i asteroidlistan (R16)\n")
        # Ceres stays in the asteroid table and stays out of the positions table and R2.
        positions = text[text.index("### Positioner"):text.index("### Huskuspar")]
        self.assertNotIn("Ceres", positions)
        self.assertIn("| 1 | G | Ceres | 1 | 12°30′ Väduren |", text)
        self.assertNotIn("Ceres (MPC 1)", text)

    def test_porphyry_is_named(self):
        c = synthetic_chart()
        c = chart.Chart(c.jd, c.lat, c.lon, chart.PORPHYRY, c.cusps, c.rows, c.angles, c.day, 0.0)
        self.assertIn("- Hussystem: Porphyry (Placidus är odefinierat på den här latituden; "
                      "Porphyry används)", self.render(c))

    def test_missing_station_is_said(self):
        self.assertIn("- Närmaste station: ingen inom 400 dygn (R5)", self.render(synthetic_chart()))

    def test_alias_is_inert_markdown(self):
        alias = "<img src=x onerror=alert(1)> [a](http://x) *b* `c` # d | e"
        text = self.render(synthetic_chart(), alias)
        first = text.splitlines()[0]
        self.assertEqual(first, "# Faktaark: \\<img src=x onerror=alert(1)\\> \\[a\\](http://x) "
                                "\\*b\\* \\`c\\` \\# d \\| e")
        head = text.split("## 2. Regler")[0]
        self.assertNotRegex(head, r"(?<!\\)[<\[*`|]")   # every markup character escaped

    def test_md_escapes_only_markup(self):
        self.assertEqual(fs.md("Anna-Lisa Örjansdotter, Malmö"), "Anna-Lisa Örjansdotter, Malmö")
        self.assertEqual(fs.md("a\\b&c!d~e_f"), "a\\\\b\\&c\\!d\\~e\\_f")


class TimeChangesTest(unittest.TestCase):
    """R19 with made-up charts (synthetic_chart: ASC 0°, MC 270°, houses of 30°)."""

    def test_no_change(self):
        c = synthetic_chart()
        self.assertEqual(fs.time_changes(c, c), fs.TimeChanges((), (), (), (), (), ()))

    def test_house_and_sign(self):
        # Mars 100° (Kräftan, hus 4) to 89°30′ (Tvillingarna, hus 3).
        ch = fs.time_changes(synthetic_chart(), synthetic_chart(Mars=89.5))
        self.assertEqual(ch.houses, (("Mars", 3, 4),))
        self.assertEqual(ch.signs, (("Mars", 2, 3),))

    def test_asc_sign_names_the_new_ruler(self):
        # ASC 0° Väduren to 359°30′ Fiskarna: Neptunus rules it instead of Mars.
        given, other = synthetic_chart(), synthetic_chart(ASC=359.5)
        self.assertIn(("ASC", 11, 0), fs.time_changes(given, other).signs)
        lines = fs.time_lines(fs.Shifted(-15, "23.45 CET", other), given)
        self.assertIn("ASC i Fiskarna (i stället för Väduren), horoskopets härskare Neptunus "
                      "(i stället för Mars)", lines[2])

    def test_aspect_added_and_removed(self):
        # Solen 10°, Mars 100°: an exact square. Mars 117° is 107° from Solen: no aspect
        # (17° from the square, 13° from the trine), so the square falls away.
        given, other = synthetic_chart(), synthetic_chart(Mars=117.0)
        ch = fs.time_changes(given, other)
        self.assertIn(("Solen", "Mars", 90), ch.removed)
        self.assertNotIn(("Solen", "Mars", 90), ch.added)
        ch = fs.time_changes(other, given)
        self.assertIn(("Solen", "Mars", 90), ch.added)
        self.assertNotIn(("Solen", "Mars", 90), ch.removed)

    def test_figure_added_and_removed(self):
        # Saturnus 190°: opposition Solen 10°, square Mars 100°: a T-square with apex Mars.
        given, other = synthetic_chart(), synthetic_chart(Saturn=190.0)
        t_square = ("T-kvadrat", ("Solen", "Mars", "Saturnus"))
        self.assertIn(t_square, fs.time_changes(given, other).figures_added)
        self.assertIn(t_square, fs.time_changes(other, given).figures_removed)
        lines = fs.time_lines(fs.Shifted(15, "00.15 CET", other), given)
        self.assertIn("T-kvadrat: Solen, Mars, Saturnus", lines[5])

    def test_fortune_vertex_dsc_and_ic_are_not_compared(self):
        # Lyckopunkten 125° to 245° and Vertex 185° to 95°: other signs, houses and aspects.
        given, other = synthetic_chart(), synthetic_chart(Fortune=245.0, Vertex=95.0)
        self.assertEqual(fs.time_changes(given, other), fs.TimeChanges((), (), (), (), (), ()))
        # Pluto 180° is on DSC: only the opposition with ASC is an R19 aspect.
        keys = fs._time_aspects(synthetic_chart(Pluto=180.0))
        self.assertIn(("Pluto", "ASC", 180), keys)
        self.assertFalse([k for k in keys if {"DSC", "IC"} & set(k[:2])])

    def test_every_category_is_written(self):
        c = synthetic_chart()
        self.assertEqual(fs.time_lines(fs.Shifted(-15, "23.45 CET", c), c), [
            "- Vid −15 min (23.45 CET) (R19):",
            "  - Hus: inga ändringar (R19)",
            "  - Tecken: inga ändringar (R19)",
            "  - Aspekter som tillkommer: inga (R19)",
            "  - Aspekter som faller bort: inga (R19)",
            "  - Figurer som tillkommer: inga (R19)",
            "  - Figurer som faller bort: inga (R19)",
        ])

    def test_not_tried_without_the_shifted_charts(self):
        h = fs.Header("", "l", "u", "p", "c", "z", "AstroNatal 0")
        text = fs.render(synthetic_chart(), [], h)
        self.assertIn("### Tidskänslighet\n\n- Tidskänslighet: inte prövad (R19)\n\n### Figurer", text)
        c = synthetic_chart()
        text = fs.render(c, [], h, [fs.Shifted(15, "00.15 CET", c), fs.Shifted(-15, "23.45 CET", c)])
        self.assertLess(text.index("- Vid −15 min"), text.index("- Vid +15 min"))
        self.assertLess(text.index("### Tyngdpunkter"), text.index("### Tidskänslighet"))


def _stockholm():
    try:
        return zoneinfo.ZoneInfo("Europe/Stockholm")
    except zoneinfo.ZoneInfoNotFoundError:
        return None


@unittest.skipIf(_stockholm() is None, "no zone data for Europe/Stockholm")
class TimeLabelTest(unittest.TestCase):
    """Each moment is written with its own abbreviation, across a change of clocks.
    Made-up dates: Stockholm went to summer time on 28 March 2021 at 01:00 UTC
    (02.00 CET became 03.00 CEST; 02.10 local did not exist)."""

    def test_across_the_change_to_summer_time(self):
        zone = _stockholm()
        given = _dt.datetime(2021, 3, 28, 1, 10, tzinfo=_dt.timezone.utc)          # 03.10 CEST
        with mock.patch.object(chart, "compute", return_value=None) as compute:
            shifted = api.shifted_charts(given, 59.33, 18.07, zone)
        self.assertEqual([(s.minutes, s.local) for s in shifted],
                         [(-15, "01.55 CET"), (15, "03.25 CEST")])
        self.assertEqual([call.args[0] for call in compute.call_args_list],
                         [given - _dt.timedelta(minutes=15), given + _dt.timedelta(minutes=15)])
        before = _dt.datetime(2021, 3, 28, 0, 50, tzinfo=_dt.timezone.utc)          # 01.50 CET
        self.assertEqual(api.local_label(before, zone), "01.50 CET")
        self.assertEqual(api.local_label(before + _dt.timedelta(minutes=15), zone), "03.05 CEST")

    def test_fixed_zone_of_the_reference(self):
        self.assertEqual(api.local_label(selftest.REFERENCE_UTC, _stockholm()), "00.00 CET")
        self.assertEqual(api.local_label(selftest.REFERENCE_UTC, reference_zone()), "00.00 CET")


def write():
    text = reference_sheet()
    with open(SHEET, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(f"{SHEET}: {len(text.splitlines())} lines")


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        write()
    else:
        unittest.main()
