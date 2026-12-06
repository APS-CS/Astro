"""Downloads: file names, astro-seek text and stand-alone HTML (section 14)."""
import datetime as dt
import os
import unittest

from astrocal.core import ephemeris as eph
from astrocal.natal import api, chart, export, selftest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EPHE = os.path.join(ROOT, "data", "ephe")
FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures",
                       "astroseek_1970_natal.txt")
PACKAGE_DIR = os.path.dirname(os.path.abspath(eph.__file__))
DAY = dt.date(2026, 10, 25)


class FilenameTest(unittest.TestCase):
    def test_examples_from_the_specification(self):
        self.assertEqual(export.filename("Anna & Örjan", DAY, "html"), "natal_Anna__Orjan_20261025.html")
        self.assertEqual(export.filename("../../x", DAY, "txt"), "natal_x_20261025.txt")
        self.assertEqual(export.filename("", DAY, "html"), "natal_20261025.html")
        self.assertEqual(export.filename("A" * 100, DAY, "txt"), f"natal_{'A' * 40}_20261025.txt")
        self.assertEqual(export.filename("<>:\"/\\|?*", DAY, "html"), "natal_20261025.html")

    def test_letters_are_folded(self):
        self.assertEqual(export.name_part("Åsa Ärlig-Öst"), "Asa_Arlig-Ost")
        self.assertEqual(export.name_part("Søren Æbelø"), "Soren_AEbelo")
        self.assertEqual(export.name_part("Ĳsbrand Müller"), "IJsbrand_Muller")
        self.assertEqual(export.name_part("李"), "")

    def test_only_safe_characters_remain(self):
        for alias in ("a\x00b", "CON.txt", "x\u202ey", "..", "a b\tc"):
            part = export.name_part(alias)
            self.assertTrue(set(part) <= export._NAME_KEEP, alias)


class OrdinalTest(unittest.TestCase):
    def test_ordinals(self):
        self.assertEqual([export.ordinal(n) for n in (1, 2, 3, 4, 11, 12, 21)],
                         ["1st", "2nd", "3rd", "4th", "11th", "12th", "21st"])


@unittest.skipUnless(os.path.isfile(os.path.join(EPHE, "seas_18.se1")), "data/ephe not present")
class AstroSeekTextTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        eph.set_ephemeris_dir(EPHE)
        cls.chart = chart.compute(selftest.REFERENCE_UTC, selftest.REFERENCE_LAT, selftest.REFERENCE_LON)

    @classmethod
    def tearDownClass(cls):
        eph.set_ephemeris_dir(PACKAGE_DIR)

    def test_matches_astroseek_line_for_line(self):
        """Every line of astro-seek's positions, houses, aspects and speeds
        appears in our text in the same order; we add only the true node and
        Lilith. (The aspects are also compared by the rule of section 1.8 in
        test_aspects; here the reference chart has no boundary case.)"""
        ours = export.render_text(self.chart, "").split("\r\n")
        with open(FIXTURE, encoding="utf-8") as fh:
            theirs = fh.read().splitlines()
        sections = {}
        current = None
        for line in theirs:
            if line.endswith(":"):
                current = sections.setdefault(line, [])
            elif line and current is not None:
                current.append(line)
        expected = (["Planet positions:"] + sections["Planet positions:"] + ["", "House positions:"]
                    + sections["House positions:"] + ["", "Planet aspects:"]
                    + sections["Planet aspects:"] + ["", "Other aspects:"] + sections["Other aspects:"]
                    + ["", "Planet speed:"]
                    + [line.split(" (")[0] for line in sections["Planet speed:"]])  # no classification
        added = [line for line in ours if "(True)" in line]
        self.assertEqual([line for line in ours if "(True)" not in line and line], [e for e in expected if e])
        self.assertEqual(len(added), 4)   # positions and speeds of North Node (True), Lilith (True)

    def test_alias_line_and_line_endings(self):
        text = export.render_text(self.chart, "Anna")
        self.assertTrue(text.startswith("Alias: Anna\r\nPlanet positions:\r\n"))
        self.assertTrue(text.endswith("\r\n"))
        self.assertNotIn("\n", text.replace("\r\n", ""))
        self.assertNotIn("′", text)  # astro-seek's mark ’ is used, not the prime

    def test_polar_note_in_text(self):
        c = chart.compute(dt.datetime(1980, 7, 1, 12, tzinfo=dt.timezone.utc), 67.85, 20.22)
        self.assertIn(chart.POLAR_NOTE, export.render_text(c, ""))


class HtmlTest(unittest.TestCase):
    RESULT = {
        "alias": "<script>alert(1)</script>",
        "summary": {"local": "1970-01-01 00:00", "abbreviation": "CET", "offset": "UTC+1",
                    "dst": False, "utc": "1969-12-31 23:00 UTC", "place": "A <b>&</b> place",
                    "timezone": "Europe/Stockholm", "coordinates": "1°00′00″ N, 1°00′00″ E",
                    "house_system": "Placidus"},
        "positions": [{"body": "Sun", "sign": "Capricorn", "degree": "10°06′", "longitude": "280.1000",
                       "house": 3, "retrograde": False, "speed": "1°01′09″"}],
        "houses": [{"house": 1, "sign": "Libra", "degree": "8°20′", "angle": "ASC"}],
        "moon_phase": {"angle": "270°03′", "name": "Last Quarter"},
        "notes": ["note"],
        "aspects": {"planet": [{"a": "Sun", "aspect": "Square", "b": "Moon", "orb": "0°03′",
                                "applying": False}], "other": []},
        "asteroids": [{"group": 1, "name": "Group <1>", "rows": [
            {"name": "Ceres", "sign": "Aquarius", "degree": "21°06′", "retrograde": True, "house": 4,
             "status": "ok", "status_text": ""},
            {"name": "Eros<i>", "sign": None, "degree": None, "retrograde": None, "house": None,
             "status": "file missing", "status_text": "file missing"}]}],
    }
    PROVENANCE = api.Provenance("0.1.0", "2.10.3.2", {"ephe/seas_18.se1": "a" * 64,
                                                      "zoneinfo/Europe/Oslo": "b" * 64}, "c" * 64)

    def test_everything_is_escaped(self):
        page = export.render_html(self.RESULT, self.PROVENANCE)
        self.assertNotIn("<script", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertIn("A &lt;b&gt;&amp;&lt;/b&gt; place", page)

    def test_aspects_and_asteroids(self):
        page = export.render_html(self.RESULT, self.PROVENANCE)
        self.assertIn("<h2>Aspects</h2><h3>Planet aspects</h3>", page.replace("\n", ""))
        self.assertIn("<td>Sun</td><td>Square</td><td>Moon</td><td>0°03′</td><td>Separating</td>", page)
        self.assertIn("<h3>Other aspects</h3>\n<p>None.</p>", page)
        self.assertIn("<h3>Group &lt;1&gt;</h3>", page)
        self.assertIn("<td>Ceres</td><td>Aquarius</td><td>21°06′</td><td>R</td><td>4</td>", page)
        self.assertIn("<td>Eros&lt;i&gt;</td><td>file missing</td>", page)

    def test_standalone_and_without_script(self):
        page = export.render_html(self.RESULT, self.PROVENANCE)
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("<style>", page)
        for forbidden in ("<script", "<link", "src=", "http://", "https://"):
            self.assertNotIn(forbidden, page)

    def test_own_security_policy(self):
        # Opened from disk there are no server headers; the file carries its
        # own policy, placed before any content, that allows only inline style.
        page = export.render_html(self.RESULT, self.PROVENANCE)
        meta = ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
                'style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">')
        self.assertIn(meta, page)
        self.assertLess(page.index(meta), page.index("<title>"))

    def test_provenance(self):
        page = export.render_html(self.RESULT, self.PROVENANCE)
        self.assertIn("pyswisseph 2.10.3.2", page)
        self.assertIn("<td>Checksum list</td><td>SHA-256 " + "c" * 64 + "</td>", page)
        self.assertIn("1 files", page)
        # The data files are not listed one by one: the checksum list covers them.
        self.assertNotIn("Data files", page)
        self.assertNotIn("a" * 64, page)
        self.assertNotIn("b" * 64, page)


if __name__ == "__main__":
    unittest.main()
