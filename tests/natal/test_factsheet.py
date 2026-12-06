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
import unittest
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


def reference_sheet() -> str:
    c, rows = reference_parts()
    return fs.render(c, rows, REFERENCE_HEADER)


def section(text, number):
    start = text.index(f"\n## {number}.")
    end = text.find("\n## ", start + 1)
    return text[start:end if end >= 0 else None]


@unittest.skipUnless(HAVE_EPHE, "data/ephe/seas_18.se1 not present")
class ReferenceFileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart, cls.rows = reference_parts()
        cls.text = fs.render(cls.chart, cls.rows, REFERENCE_HEADER)

    def test_matches_the_locked_file_byte_for_byte(self):
        with open(SHEET, "rb") as fh:
            locked = fh.read()
        self.assertEqual(self.text.encode("utf-8"), locked)

    def test_same_input_same_text(self):
        self.assertEqual(fs.render(self.chart, self.rows, REFERENCE_HEADER), self.text)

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
        self.assertEqual([l.split(" ")[0] for l in lines], [f"R{n}" for n in range(1, 16)])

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
            f"konjunktion högst {arcmin(rules.MIDPOINT_ARCMIN)} med faktorerna",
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

    def test_without_asteroids(self):
        text = self.render(synthetic_chart())
        self.assertIn("- Asteroidlistan saknas; inga kontakter prövade (R2)", text)
        self.assertIn("### Asteroider, 0 rader (beräknat)", text)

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
