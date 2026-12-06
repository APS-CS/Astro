"""Validation and the two computing endpoints (sections 7.3, 12.4, 12.6)."""
import datetime as dt
import os
import unittest
from unittest import mock

from astrocal.core import ephemeris as eph
from astrocal.core import timezones
from astrocal.natal import api, asteroids

from .test_places import SAMPLE, make, row

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
PACKAGE_DIR = os.path.dirname(os.path.abspath(eph.__file__))
STOCKHOLM = 2673730
KIRUNA = 605155
PROVENANCE = api.Provenance("0.1.0", "2.10.3.2", {"ephe/seas_18.se1": "a" * 64}, "c" * 64)


def setUpModule():
    if not (os.path.isdir(os.path.join(DATA, "zoneinfo")) and os.path.isdir(os.path.join(DATA, "ephe"))):
        raise unittest.SkipTest("natal data files not present")
    timezones.use_catalogue(os.path.join(DATA, "zoneinfo"))
    eph.set_ephemeris_dir(os.path.join(DATA, "ephe"))


def tearDownModule():
    eph.set_ephemeris_dir(PACKAGE_DIR)


PLACES = make(SAMPLE + [
    row(STOCKHOLM, "Stockholm", "Stockholm", "", 59.32938, 18.06871, "SE", "26", 1515017, "Europe/Stockholm"),
    row(KIRUNA, "Kiruna", "Kiruna", "", 67.85572, 20.22513, "SE", "14", 22841, "Europe/Stockholm"),
])


def body(**changes):
    b = {"date": "1970-01-01", "time": "00:00", "geonameid": STOCKHOLM}
    b.update(changes)
    return {k: v for k, v in b.items() if v is not None}


class ParseTest(unittest.TestCase):
    def test_rejects_what_is_not_a_plain_object(self):
        nested = b"[" * 2000 + b"]" * 2000  # fits in 4 kB; deeper than the parser's recursion limit
        for raw in (b"[]", b"1", b"nul", b'{"a": NaN}', b'{"a": 1, "a": 2}', b"\xff", b"", nested):
            with self.assertRaises(api.InputError, msg=raw):
                api.parse_json(raw)
        self.assertEqual(api.parse_json(b'{"a": 1}'), {"a": 1})


class ValidationTest(unittest.TestCase):
    def bad(self, **changes):
        with self.assertRaises(api.InputError) as cm:
            api.resolve(body(**changes), PLACES)
        return str(cm.exception)

    def test_date(self):
        for value in ("1899-12-31", "2100-01-01", "1970-02-30", "70-01-01", "1970-1-1", 19700101, None,
                      "١٩٧٠-٠١-٠١"):  # Arabic-Indic digits
            self.bad(date=value) if value is not None else self.bad(date="")
        self.assertEqual(api.resolve(body(date="1900-01-01"), PLACES)["status"], "ok")
        self.assertEqual(api.resolve(body(date="2099-12-31"), PLACES)["status"], "ok")

    def test_time_is_required(self):
        for value in ("", "24:00", "12:60", "7:30", "07:30:00", 730, "１２:００"):
            self.bad(time=value)
        self.assertIn("time of birth", self.bad(time=""))

    def test_place_must_be_in_the_index(self):
        for value in (1, "2673730", True, None, 2.5):
            self.bad(geonameid=value)

    def test_unknown_fields_are_rejected(self):
        self.bad(extra=1)
        with self.assertRaises(api.InputError):
            api.compute(body(extra=1), PLACES, PROVENANCE)

    def test_alias(self):
        for value in ("x" * 61, "a\nb", "a\x00", "a\u202eb", "a\u2028b", "a\u2029b", 5,
                      "a\ufffeb", "a\ue000b", "a\U0010ffffb"):  # noncharacters and private use
            with self.assertRaises(api.InputError, msg=repr(value)):
                api.compute(body(alias=value), PLACES, PROVENANCE)
        self.assertEqual(api.compute(body(alias="x" * 60), PLACES, PROVENANCE)["alias"], "x" * 60)
        self.assertEqual(api.compute(body(alias="<b>Ö</b> & 😀"), PLACES, PROVENANCE)["alias"], "<b>Ö</b> & 😀")


class ClockChangeTest(unittest.TestCase):
    AUTUMN = {"date": "1980-09-28", "time": "02:30"}

    def test_ambiguous_time_offers_both_readings(self):
        answer = api.resolve(body(**self.AUTUMN), PLACES)
        self.assertEqual(answer, {"status": "ambiguous", "options": [
            {"fold": 0, "label": "02:30 CEST (UTC+2), before the change"},
            {"fold": 1, "label": "02:30 CET (UTC+1), after the change"}]})

    def test_chosen_reading(self):
        first = api.resolve(body(fold=0, **self.AUTUMN), PLACES)["summary"]
        second = api.resolve(body(fold=1, **self.AUTUMN), PLACES)["summary"]
        self.assertEqual((first["utc"], first["dst"]), ("1980-09-28 00:30 UTC", True))
        self.assertEqual((second["utc"], second["dst"]), ("1980-09-28 01:30 UTC", False))

    def test_fold_only_when_ambiguous(self):
        for fold in (0, 1):
            with self.assertRaises(api.InputError):
                api.resolve(body(fold=fold), PLACES)
        for fold in (2, -1, True, False, "0", 1.0, 0.0):
            with self.assertRaises(api.InputError):
                api.resolve(body(fold=fold, **self.AUTUMN), PLACES)

    def test_time_that_did_not_exist(self):
        with self.assertRaises(api.InputError) as cm:
            api.resolve(body(date="1980-04-06", time="02:30"), PLACES)
        self.assertIn("did not exist", str(cm.exception))

    def test_unusable_zone_gives_a_plain_message(self):
        with mock.patch.object(timezones, "get_zone",
                               side_effect=timezones.TimeZoneError("time zone file changed")):
            with self.assertRaises(api.InputError) as cm:
                api.resolve(body(), PLACES)
        self.assertIn("time zone data for Europe/Stockholm could not be used", str(cm.exception))

    def test_chart_also_asks_when_ambiguous(self):
        self.assertEqual(api.compute(body(**self.AUTUMN), PLACES, PROVENANCE)["status"], "ambiguous")


class ResultTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(DATA, "asteroids.csv"), "rb") as fh:
            cls.asteroid_list = asteroids.parse(fh.read())
        cls.result = api.compute(body(alias="Test"), PLACES, PROVENANCE, today=dt.date(2026, 10, 25),
                                 asteroid_list=cls.asteroid_list)

    def test_summary(self):
        self.assertEqual(self.result["summary"], {
            "local": "1970-01-01 00:00", "abbreviation": "CET", "offset": "UTC+1", "dst": False,
            "utc": "1969-12-31 23:00 UTC", "place": "Stockholm, Sweden", "timezone": "Europe/Stockholm",
            "coordinates": "59°19′45″ N, 18°04′07″ E", "house_system": "Placidus"})

    def test_positions_and_houses(self):
        sun = self.result["positions"][0]
        self.assertEqual((sun["body"], sun["sign"], sun["house"], sun["speed"]), ("Sun", "Capricorn", 3, "1°01′09″"))
        self.assertRegex(sun["longitude"], r"^\d+\.\d{4}$")
        self.assertEqual([h["angle"] for h in self.result["houses"]],
                         ["ASC", "", "", "IC", "", "", "DSC", "", "", "MC", "", ""])
        self.assertEqual(self.result["moon_phase"]["name"], "Last Quarter")

    def test_exports_and_names(self):
        e = self.result["export"]
        self.assertEqual((e["html_name"], e["text_name"]), ("natal_Test_20261025.html", "natal_Test_20261025.txt"))
        self.assertTrue(e["text"].startswith("Alias: Test\r\n"))
        self.assertIn("<h1>Natal chart – Test</h1>", e["html"])

    def test_factsheet(self):
        e = self.result["export"]
        self.assertEqual(e["markdown_name"], "natal_Test_20261025.md")
        sheet = e["markdown"]
        self.assertTrue(sheet.startswith("# Faktaark: Test\n"))
        for line in ("- Lokal tid: 1970-01-01 00:00 CET (UTC+1)", "- UTC: 1969-12-31 23:00 UTC",
                     "- Ort: Stockholm, Sweden", "- Koordinater: 59°19′45″ N, 18°04′07″ E",
                     "- Tidszon: Europe/Stockholm", "- Hussystem: Placidus", "- Regelversion: 1",
                     "- App: AstroNatal 0.1.0"):
            self.assertIn(line + "\n", sheet)
        # PROVENANCE pins seas_18.se1 only: Pallas (28°03′ Stenbocken) is there.
        self.assertIn("Pallas (MPC 2) konjunktion Merkurius", sheet)
        self.assertIn("| 6 | Group 1 | Eros | 433 | – | – |  | fil saknas |", sheet)
        self.assertNotIn("\r", sheet)

    def test_factsheet_without_an_asteroid_list(self):
        r = api.compute(body(), PLACES, PROVENANCE)
        self.assertIn("- Asteroidlistan saknas; inga kontakter prövade (R2)", r["export"]["markdown"])
        self.assertEqual(r["export"]["markdown_name"][-3:], ".md")

    def test_aspects(self):
        a = self.result["aspects"]
        self.assertEqual(a["planet"][0], {"a": "Sun", "aspect": "Square", "b": "Moon", "orb": "0°03′",
                                          "applying": False})
        self.assertEqual(len(a["planet"]) + len(a["other"]), 64)
        self.assertIn("Planet aspects:\r\nSun Square Moon (Orb: 0°03’, Separating)", self.result["export"]["text"])

    def test_asteroids_only_from_pinned_files(self):
        # PROVENANCE pins seas_18.se1 only: the five asteroids in it are
        # computed, every other row says why it is not.
        groups = self.result["asteroids"]
        self.assertEqual(len(groups), 14)
        self.assertEqual((groups[8]["name"], groups[10]["name"]), ("Health", "Negative"))
        rows = [r for g in groups for r in g["rows"]]
        self.assertEqual(len(rows), 196)
        self.assertEqual(rows[0], {"name": "Ceres", "sign": "Aquarius", "degree": "21°06′", "retrograde": False,
                                   "house": 5, "status": "ok", "status_text": ""})
        self.assertEqual(sum(r["status"] == "ok" for r in rows), 5)
        lysithea = [r for r in rows if r["name"] == "Lysithea"][0]
        self.assertEqual((lysithea["status"], lysithea["sign"]), ("not computed", None))
        self.assertIn("\r\nAsteroids:\r\nCeres,Aquarius,21°06’\r\n", self.result["export"]["text"])
        self.assertIn("\r\nEros,file missing\r\n", self.result["export"]["text"])

    def test_without_an_asteroid_list(self):
        r = api.compute(body(), PLACES, PROVENANCE)
        self.assertEqual(r["asteroids"], [])
        self.assertNotIn("Asteroids:", r["export"]["text"])

    def test_notes(self):
        self.assertEqual(self.result["notes"], [api.UT_NOTE, api.PLACE_NOTE])

    def test_polar_circle_summary_and_note(self):
        self.assertEqual(api.resolve(body(geonameid=KIRUNA, date="1980-07-01", time="12:00"),
                                     PLACES)["summary"]["house_system"], "Porphyry")
        r = api.compute(body(geonameid=KIRUNA, date="1980-07-01", time="12:00"), PLACES, PROVENANCE)
        self.assertEqual(r["notes"][0], "Placidus is undefined at this latitude; Porphyry used.")

    def test_coordinates_format(self):
        self.assertEqual(api.coordinates(-33.86785, -151.20732), "33°52′04″ S, 151°12′26″ W")

    def test_exact_coordinates_show_exactly(self):
        # 18 + 4/60 is 18.0666…66 in binary; without the margin it showed 18°03′59″.
        self.assertEqual(api.coordinates(59 + 20 / 60, 18 + 4 / 60), "59°20′00″ N, 18°04′00″ E")
        self.assertEqual(api.coordinates(-(10 + 30 / 60 + 15 / 3600), 0.0), "10°30′15″ S, 0°00′00″ E")
        # The margin is far below an arcsecond: a real value just under a
        # second boundary is still truncated.
        self.assertEqual(api.coordinates(10 + 59.9 / 3600, 0.0), "10°00′59″ N, 0°00′00″ E")


if __name__ == "__main__":
    unittest.main()
