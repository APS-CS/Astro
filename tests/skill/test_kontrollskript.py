"""The stand-alone check scripts in skill/: the fact sheet and order check, and
the check of a finished text. Reference chart and made-up texts only.
"""
import ast
import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest

from astrocal.natal import factsheet as fs, rules
from tests.natal.test_factsheet import HAVE_EPHE, SHEET, reference_sheet, synthetic_chart
from tests.test_security import violations

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKILL = os.path.join(ROOT, "skill", "skriva-horoskopsrapport")
SCRIPTS = os.path.join(SKILL, "scripts")
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")

_bytecode = sys.dont_write_bytecode
sys.path.insert(0, SCRIPTS)
try:
    import kontrollera_faktaark as kf
    import kontrollera_text as kt
finally:
    sys.path[:] = [p for p in sys.path if p != SCRIPTS]
    sys.dont_write_bytecode = _bytecode

with open(SHEET, encoding="utf-8") as fh:
    ARK = fh.read()
with open(os.path.join(SKILL, "bestallning.md"), encoding="utf-8") as fh:
    MALL = fh.read()
EXEMPEL = MALL.split("## Exempel (påhittat)\n\n```\n")[1].split("```")[0]
ORDER = EXEMPEL.replace("Alias: Test-A", "Alias: –")


def run(main, *argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = main(list(argv))
    return code, out.getvalue()


def ark_fynd(text):
    return kf.kontrollera_faktaark(text.split("\n"))


def fel(fynd):
    return [f for f in fynd if f.niva == kf.FEL]


def fixture(name):
    return os.path.join(FIXTURES, name)


# --- the scripts as files ----------------------------------------------------------------

class StandAloneTest(unittest.TestCase):
    NAMES = ("kontrollera_faktaark.py", "kontrollera_text.py")

    def test_standard_library_only_and_reads_only(self):
        for name in self.NAMES:
            with open(os.path.join(SCRIPTS, name), encoding="utf-8") as fh:
                source = fh.read()
            self.assertEqual(violations(source, "skill/" + name), [])
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    for n in ([a.name for a in node.names] if isinstance(node, ast.Import)
                              else [node.module]):
                        self.assertTrue(n == "kontrollera_faktaark"
                                        or n.split(".")[0] in sys.stdlib_module_names, n)
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "open":
                    # open(path, encoding=...): no mode, so read only.
                    self.assertEqual(len(node.args), 1)
                    self.assertEqual([k.arg for k in node.keywords], ["encoding"])

    def test_run_isolated_from_the_repo(self):
        # Copied elsewhere, as when packed with the skill: no astrocal, nothing written.
        with tempfile.TemporaryDirectory() as d:
            for name in self.NAMES:
                with open(os.path.join(SCRIPTS, name), "rb") as src, \
                        open(os.path.join(d, name), "wb") as dst:
                    dst.write(src.read())
            for argv, code in (((self.NAMES[0], SHEET), 0),
                               ((self.NAMES[1], SHEET, fixture("korrekt_sv.md"), "--sprak", "sv"), 0),
                               ((self.NAMES[1], SHEET, fixture("fel_sv.md"), "--sprak", "sv"), 1),
                               ((self.NAMES[0], "finns-inte.md"), 2)):
                done = subprocess.run([sys.executable, "-I", os.path.join(d, argv[0]), *argv[1:]],
                                      capture_output=True, cwd=d)
                self.assertEqual(done.returncode, code, done.stderr.decode("utf-8", "replace"))
            self.assertEqual(sorted(os.listdir(d)), sorted(self.NAMES))

    def test_usage_errors(self):
        for main, argv in ((kf.main, ()), (kf.main, ("a", "b", "c")), (kf.main, ("--x",)),
                           (kf.main, ("finns-inte.md",)), (kf.main, (SHEET, "finns-inte.md")),
                           (kt.main, (SHEET, SHEET)), (kt.main, (SHEET, SHEET, "--sprak", "de")),
                           (kt.main, (SHEET, "--sprak", "sv")),
                           (kt.main, (SHEET, "finns-inte.md", "--sprak", "sv"))):
            self.assertEqual(run(main, *argv)[0], 2, argv)


# --- A: the fact sheet --------------------------------------------------------------------

class FactSheetTest(unittest.TestCase):

    def test_reference_sheet(self):
        self.assertEqual(ark_fynd(ARK), [])
        self.assertEqual(run(kf.main, SHEET)[0], 0)

    @unittest.skipUnless(HAVE_EPHE, "data/ephe/seas_18.se1 not present")
    def test_rendered_reference_sheet(self):
        self.assertEqual(ark_fynd(reference_sheet()), [])

    def test_rendered_made_up_sheet(self):
        # No asteroid list: Ceres-Vesta have no position. An alias with Markdown characters.
        text = fs.render(synthetic_chart(), [], fs.Header("Test_A", "l", "u", "p", "c", "z", "a"))
        self.assertEqual([(f.niva, f.kategori) for f in ark_fynd(text)],
                         [(kf.GRANSKA, "faktorer")] * 4)
        order = ORDER.replace("Alias: –", "Alias: Test_A").split("\n")
        alias = kf.huvudfalt(text.split("\n"))["Alias"][0][1]
        self.assertEqual(kf.kontrollera_bestallning(order, alias), [])

    def test_constants_match_the_program(self):
        self.assertEqual(kf.FÖRVÄNTAD_REGELVERSION, rules.RULES_VERSION)
        self.assertEqual(kf.FÖRVÄNTADE_REGLER, len(fs.rules_lines()))
        self.assertEqual(kf.FAKTORER, rules.FACTORS)
        self.assertEqual(kf.TECKEN, rules.SIGNS)
        self.assertEqual(set(kt.ASPEKTER), set(rules.ASPECT_NAMES.values()))
        self.assertEqual(set(kt.GRUNDFAKTORER), set(rules.POINT_ORDER))
        text = fs.render(synthetic_chart(), [], fs.Header("", "l", "u", "p", "c", "z", "a"))
        part = text[text.index("\n## 3."):text.index("\n## 4.")]
        self.assertEqual(tuple(re.findall(r"^### (.+)$", part, re.M)), kf.UNDERAVSNITT)
        head = text[text.index("\n## 1."):text.index("\n## 2.")]
        self.assertEqual(tuple(re.findall(r"^- ([^:]+):", head, re.M)), kf.HUVUDFALT)

    def broken(self, old, new, category, count=1):
        self.assertIn(old, ARK)
        found = ark_fynd(ARK.replace(old, new, count))
        self.assertTrue(found, (old, new))
        self.assertEqual({(f.niva, f.kategori) for f in found}, {(kf.FEL, category)}, (old, new))

    def test_a1_sections(self):
        self.broken("# Faktaark\n", "# Horoskop\n", "avsnitt")
        self.broken("## 5. Asteroidkontakter\n", "", "avsnitt")
        self.broken("## 5. Asteroidkontakter\n", "## 6. Bilaga\n", "avsnitt")

    def test_a2_header(self):
        for name in kf.HUVUDFALT:
            self.broken(f"- {name}: ", f"- X{name}: ", "huvud")
        self.broken("- Tidszon: Europe/Stockholm", "- Tidszon: ", "huvud")

    def test_a3_rules_version(self):
        self.broken("- Regelversion: 1\n", "- Regelversion: 2\n", "regelversion")

    def test_a4_rules(self):
        self.broken("- R22 Grad", "- Grad", "regler")
        self.broken("- R22 Grad", "- R21 Grad", "regler")
        self.broken("- R22 Grad", "- R23 Grad", "regler")
        r12 = next(l for l in ARK.split("\n") if l.startswith("- R12 "))
        r13 = next(l for l in ARK.split("\n") if l.startswith("- R13 "))
        self.broken(f"{r12}\n{r13}", f"{r13}\n{r12}", "regler")

    def test_a5_structure(self):
        self.broken("### Stellium\n", "### Stjärnhop\n", "struktur")
        self.broken("### Sekt\n", "", "struktur")
        self.broken("- Hus 7 (kusp", "- Hus sju (kusp", "hus")

    def test_a6_factors(self):
        self.broken("### Vertex\n", "### Vertexet\n", "faktorer")
        self.broken("- Position: 10°06′ Stenbocken, hus 3 (beräknat)", "- Läge: okänt", "faktorer")
        self.broken("- Position: 10°06′ Stenbocken, hus 3 (beräknat)", "- Position: ingen, x (R16)",
                    "faktorer")
        self.broken("- Position: 10°06′ Stenbocken, hus 3", "- Position: 10°06′ Stenbocken", "faktorer")

    def test_a6_large_asteroid_without_position(self):
        line = next(l for l in ARK[ARK.index("### Juno\n"):].split("\n") if l.startswith("- Pos"))
        found = ark_fynd(ARK.replace(line, "- Position: ingen, inte beräknad (R16)"))
        self.assertEqual([(f.niva, f.kategori) for f in found], [(kf.GRANSKA, "faktorer")])

    def test_a7_rule_not_tested(self):
        self.broken("- Inneslutna tecken: inga (R8)", "- Inneslutna tecken: inte prövad (R8)",
                    "oprövad regel")


# --- B: the order ---------------------------------------------------------------------------

class OrderTest(unittest.TestCase):

    def check(self, text):
        return kf.kontrollera_bestallning(text.split("\n"), "–")

    def test_example(self):
        self.assertEqual(self.check(ORDER), [])
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "b.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(ORDER)
            self.assertEqual(run(kf.main, SHEET, path)[0], 0)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(EXEMPEL)               # Alias Test-A
            self.assertEqual(run(kf.main, SHEET, path)[0], 1)

    def test_whole_file_with_the_template_filled_in(self):
        self.assertEqual(len(self.check(MALL)), len(kf.BESTALLNINGSFALT))     # empty template
        empty = MALL.split("## Mall\n\n```\n")[1].split("```")[0]
        self.assertEqual(self.check(MALL.replace(empty, ORDER, 1)), [])

    def test_separate_texts(self):
        text = ORDER.replace("hel rapport", "enskilda texter")
        self.assertTrue(self.check(text))                                      # Delar: inga
        parts = "Delar:\n" + "".join(f"- {d}\n" for d in kf.DELAR)
        self.assertEqual(self.check(text.replace("Delar: inga\n", parts)), [])
        self.assertIn("finns inte i listan",
                      self.check(text.replace("Delar: inga\n", "Delar:\n- Eris\n"))[0].text)

    def test_parts_match_the_template(self):
        listed = re.search(r"Giltiga namn under Delar: (.+)\.", MALL)[1]
        self.assertEqual(tuple(listed.split(", ")), kf.DELAR)

    def test_every_field_is_required(self):
        for name in kf.BESTALLNINGSFALT:
            found = self.check(re.sub(
                rf"^{name}:.*\n(?:- .*\n)*", "", ORDER, flags=re.M))
            self.assertEqual([f.text for f in found], [f"fältet {name} saknas"])

    def test_invalid_values(self):
        for old, new in (("Alias: –", "Alias: Test-B"), ("Alias: –", "Alias:"),
                         ("hel rapport", "halv rapport"), ("Språk: svenska", "Språk: engelska"),
                         ("Längd: standard", "Längd: lagom"), ("Tilltal: du", "Tilltal: ni"),
                         ("Fokus: arbete, vad som ger glädje", "Fokus:"),
                         ("Delar: inga", "Delar:\n- Solen"), ("Delar: inga", "Delar: Solen"),
                         ("Tilltal: du", "Tilltal: du\nTilltal: du"),
                         ("Tilltal: du", "Tilltal: du\n- du"), ("Tilltal: du", "Tilltal: du\nTon: varm"),
                         ("Tillägg:\n- visdomsord", "Tillägg: visdomsord")):
            self.assertIn(old, ORDER)
            self.assertTrue(fel(self.check(ORDER.replace(old, new, 1))), new)

    def test_valid_values(self):
        for old, new in (("Språk: svenska", "Språk: engelska (brittisk)"),
                         ("Längd: standard", "Längd: cirka 600 ord per text"),
                         ("Tilltal: du", "Tilltal: tredje person"),
                         ("Tillägg:\n- visdomsord", "Tillägg: inga")):
            self.assertEqual(self.check(ORDER.replace(old, new, 1)), [], new)


# --- the text ----------------------------------------------------------------------------------

class TextTest(unittest.TestCase):
    FAKTA = kt.Fakta(ARK.split("\n"))

    def found(self, text, sprak="sv"):
        rader = text.split("\n")
        return (kt.kontrollera_fakta(rader, self.FAKTA, sprak) + kt.kontrollera_stil(rader, sprak))

    def levels(self, text, category, sprak="sv"):
        return [f.niva for f in self.found(text, sprak) if f.kategori == category]

    def test_facts_read_from_the_sheet(self):
        f = self.FAKTA
        self.assertEqual((f.tecken["Månen"], f.hus["Månen"], f.retrograd["Månen"]),
                         ("Vågen", 1, False))
        self.assertEqual((f.tecken["Sydnoden"], f.hus["Sydnoden"], f.retrograd["Sydnoden"]),
                         ("Jungfrun", 11, True))
        self.assertEqual((f.tecken["DSC"], f.tecken["IC"]), ("Väduren", "Stenbocken"))
        self.assertEqual(f.aspekter_mellan("Solen", "Sydnoden"), {"trigon"})        # R15
        self.assertEqual(f.aspekter_mellan("Ceres", "Vesta"), {"opposition"})       # R16
        self.assertEqual(f.aspekter_mellan("Solen", "Vesta"), {"sesquikvadrat"})    # R17
        self.assertEqual(f.aspekter_mellan("Solen", "Erato"), {"konjunktion"})      # R2
        self.assertEqual(f.position["Lilith"], "2°45′ Lejonet")      # the point, not MPC 1181
        self.assertIn((2, 29), f.alla_grader)                        # a figure's leg

    def test_correct_texts(self):
        for name, sprak in (("korrekt_sv.md", "sv"), ("korrekt_en.md", "en")):
            code, out = run(kt.main, SHEET, fixture(name), "--sprak", sprak)
            self.assertEqual(code, 0, out)
            self.assertNotIn(": FEL [", out)

    def test_every_category_found(self):
        code, out = run(kt.main, SHEET, fixture("fel_sv.md"), "--sprak", "sv")
        self.assertEqual(code, 1)
        for line, level, category in (
                (1, "FEL", "tecken"), (3, "FEL", "hus"), (4, "FEL", "aspekt"), (5, "FEL", "aspekt"),
                (6, "FEL", "rörelse"), (7, "FEL", "gradtal"), (8, "FEL", "gradtal"),
                (9, "FEL", "friskrivning"), (11, "FEL", "begrepp"), (12, "FEL", "ordningstal"),
                (13, "FEL", "streck"), (14, "FEL", "streck"), (16, "FEL", "form"),
                (18, "FEL", "form"), (20, "GRANSKA", "kommatering"), (20, "GRANSKA", "versal"),
                (21, "GRANSKA", "hus med ord"), (22, "GRANSKA", "precision")):
            self.assertIn(f"rad {line}: {level} [{category}]", out)
        self.assertIn("Solen trigon Månen; i faktaarket: kvadrat", out)
        self.assertIn("spänningsfigur", out)
        self.assertRegex(out.splitlines()[-1], r"^Sammanfattning: \d+ FEL, \d+ GRANSKA\.$")

    def test_facts_with_errors(self):
        for text, category in (
                ("Månen i Lejonet", "tecken"), ("Solen i fjärde huset", "hus"),
                ("Solen i 4:e huset", "hus"), ("Solens plats i hus fyra", "hus"),
                ("Månen, vilsen i Lejonets tecken", "tecken"),
                ("Solen i Stenbocken och fjärde huset", "hus"), ("IC i Vågen", "tecken"),
                ("Södra noden i Fiskarna", "tecken"), ("Mars i kvadrat mot Saturnus", "aspekt"),
                ("Kvadraten mellan Mars och Saturnus", "aspekt"),
                ("Solen i sextil till Sydnoden", "aspekt"), ("den retrograda Venus", "rörelse"),
                ("Venus är retrograd", "rörelse"), ("Neptunus på 28°", "gradtal"),
                ("Neptunus på 29°52′", "gradtal"), ("Solen på 10,1°", "gradtal")):
            self.assertEqual(self.levels(text, category), ["FEL"], text)

    def test_english_errors(self):
        for text, category in (
                ("The Moon in Leo", "tecken"), ("Your Sun is in the fourth house", "hus"),
                ("The Sun in the 4th house", "hus"), ("The Sun in house 4", "hus"),
                ("Mars square Saturn", "aspekt"), ("the Moon trines the Sun", "aspekt"),
                ("the retrograde Venus", "rörelse"), ("Neptune at 28°", "gradtal"),
                ("There is no scientific basis", "friskrivning"), ("A T-square", "begrepp"),
                ("a dash — here", "streck"), ("an en dash – here", "streck")):
            self.assertEqual(self.levels(text, category, "en"), ["FEL"], text)
        self.assertEqual(self.levels("a spaced - hyphen", "streck", "en"), [])
        self.assertEqual(self.levels("a few arcminutes", "precision", "en"), ["GRANSKA"])

    def test_never_an_error(self):
        for text in ("Venus härskar över Vågen", "Månen, som står i Vågen, och Solen", "i solen",
                     "Vi låg i solen i Fiskarnas land", "Månens noder i Fiskarna och Jungfrun",
                     "Månens norra nod i Fiskarna", "Solen och Månen i Vågen",
                     "Medan Månen vilar i Stenbocken står Solen", "Venus är inte retrograd",
                     "Saturnus är retrograd och Venus direkt", "Månens härskare i Stenbocken",
                     "Månen i kvadrat mot Solen i Vågen", "Härskaren till Månen i Stenbocken",
                     "Solen i kvadrat mot Månen och i konjunktion med Venus",
                     "Kuspen till andra huset står på 1°26′", "Karma i Vågen",
                     "Solen i konjunktion med Erato", "Solen i Stenbocken. Månen i Vågen."):
            self.assertEqual(fel(self.found(text)), [], text)

    def test_general_and_hypothetical_sentences(self):
        for text in ("Månen trivs traditionellt i Kräftan, men här står den i Vågen.",
                     "Mars i Stenbocken räknas som upphöjd, och din Mars står i Fiskarna.",
                     "Hade Månen stått i Lejonet hade bilden varit en annan.",
                     "Om Månen stod i fjärde huset"):
            self.assertEqual(fel(self.found(text)), [], text)
        # The marker only lowers the level: the placement is still listed.
        self.assertEqual(self.levels("Månen trivs i Kräftan", "tecken"), ["GRANSKA"])
        self.assertEqual(self.levels("Månen skulle stå i fjärde huset", "hus"), ["GRANSKA"])
        for text in ("The Moon is traditionally happy in Cancer", "If the Moon were in Leo",
                     "Had the Moon been in Leo", "The Moon in Leo tends to shine"):
            self.assertEqual(self.levels(text, "tecken", "en"), ["GRANSKA"], text)
        # Only sign and house; "om" elsewhere and in a heading is no marker, nor is the
        # marker carried to the next sentence.
        self.assertEqual(self.levels("Mars trivs i kvadrat mot Saturnus", "aspekt"), ["FEL"])
        for text in ("Månen står i Lejonet.", "Berättelsen om Månen i Lejonet", "# Om Månen i Lejonet",
                     "Det brukar ta tid. Månen i Lejonet."):
            self.assertEqual(self.levels(text, "tecken"), ["FEL"], text)

    def test_degrees_that_belong_to_one_factor(self):
        for text in ("Merkurius står 18°53′ öster om Solen och är därför aftonstjärna.",
                     "Venus står 5°42′ väster om Solen", "Solen står 18°53′ från Merkurius",
                     "Merkurius ligger nära Solen, 18°53′ bort",
                     "Du föddes i sista kvarteret, 270°03′ efter nymånen.",
                     "Månen står 270°03′ före Solen", "Månfasen är 270°03′",
                     "Det första huset är 23°05′ stort", "Hus 3 mäter 39°58′",
                     "Med sina 39°58′ är det tredje huset störst",
                     "En kvadrat är 90°", "Solen i kvadrat mot Månen, 90°",
                     "Solen och Månen står 90° från varandra"):
            self.assertEqual(self.levels(text, "gradtal"), ["GRANSKA"], text)
        for text in ("Mercury is 18°53′ east of the Sun", "270°03′ after the new moon",
                     "The first house spans 23°05′", "A trine is 120°"):
            self.assertEqual(self.levels(text, "gradtal", "en"), ["GRANSKA"], text)

    def test_the_same_degrees_elsewhere_are_errors(self):
        for text in ("Venus står 18°53′ öster om Solen.", "Merkurius står 5°42′ öster om Solen",
                     "Venus ligger nära Solen, 18°53′ bort", "Mars står 18°53′ öster om Solen",
                     "Merkurius på 18°53′ Stenbocken", "Venus på 270°03′", "Talet är 270°03′",
                     "Det andra huset är 23°05′ stort", "Solen på 23°05′ i första huset",
                     "Neptunus på 90°", "Månen på 30°", "Månen, 30° Vågen", "Neptunus på 28°."):
            self.assertEqual(self.levels(text, "gradtal"), ["FEL"], text)

    def test_every_degree_is_listed(self):
        self.assertEqual(self.levels("Solen på 10°06′ och Månen på 10°", "gradtal"),
                         ["GRANSKA", "GRANSKA"])

    def test_line_number_inside_a_paragraph(self):
        found = self.found("Första raden.\n\nEn mening som\nslutar med Månen\ni Lejonet.")
        self.assertEqual([(f.rad, f.kategori) for f in found], [(5, "tecken")])

    def test_stops_on_a_broken_sheet(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "ark.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(ARK.replace("- Regelversion: 1\n", "- Regelversion: 2\n"))
            code, out = run(kt.main, path, fixture("korrekt_sv.md"), "--sprak", "sv")
        self.assertEqual(code, 1)
        self.assertIn("texten är inte kontrollerad", out)

    def test_control_characters_are_not_echoed(self):
        found = self.found("T-kvadrat\n\n- \x1b[31mrad")
        self.assertTrue(all("\x1b" not in str(f) for f in found))


if __name__ == "__main__":
    unittest.main()
