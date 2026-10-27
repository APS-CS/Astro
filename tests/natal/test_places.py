"""Place search: normalization, prefix search, country filter (section 8)."""
import io
import os
import unittest
import zipfile

from astrocal.core.datafiles import DataFileError, files_under, sha256_of
from astrocal.natal import places
from astrocal.natal.places import Places, normalize

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GEONAMES = os.path.join(ROOT, "data", "geonames")


def row(gid, name, ascii_name, alternates, lat, lon, country, admin1, population, zone):
    f = [str(gid), name, ascii_name, alternates, str(lat), str(lon), "P", "PPL", country, "",
         admin1, "", "", "", str(population), "", "", zone, "2024-01-01"]
    return "\t".join(f) + "\n"


def make(rows):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(places.CITIES_MEMBER, "".join(rows))
    admin1 = "SE.27\tSkåne\tSkane\t3337385\nNO.20\tTroms\tTroms\t1\nDE.07\tNorth Rhine-Westphalia\tx\t1\n"
    countries = ("#ISO\tISO3\tnum\tfips\tCountry\n"
                 "SE\tSWE\t752\tSW\tSweden\nNO\tNOR\t578\tNO\tNorway\n"
                 "DE\tDEU\t276\tGM\tGermany\nUS\tUSA\t840\tUS\tUnited States\n")
    return Places(buf.getvalue(), admin1.encode(), countries.encode())


SAMPLE = [
    row(2692969, "Malmö", "Malmo", "Malmoe,Мальмё", 55.6, 13.0, "SE", "27", 301706, "Europe/Stockholm"),
    row(2693678, "Lund", "Lund", "", 55.7, 13.19, "SE", "27", 91940, "Europe/Stockholm"),
    row(4996248, "Lund", "Lund", "", 42.8, -83.4, "US", "MI", 1500, "America/Detroit"),
    row(3133880, "Tromsø", "Tromso", "", 69.65, 18.96, "NO", "20", 38980, "Europe/Oslo"),
    row(2886242, "Köln", "Koeln", "Cologne,Colonia,Кёльн,ケルン", 50.9, 6.95, "DE", "07", 963395, "Europe/Berlin"),
    row(9999999, "Lundby", "Lundby", "", 55.0, 12.0, "SE", "99", 2000, "Europe/Stockholm"),
]


class NormalizeTest(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(normalize("Malmö"), "malmo")
        self.assertEqual(normalize("Göteborg"), "goteborg")
        self.assertEqual(normalize("Tromsø"), "tromso")
        self.assertEqual(normalize("Köln"), "koln")
        self.assertEqual(normalize("  Æbeltoft  Straße "), "aebeltoft strasse")
        self.assertEqual(normalize("Łódź"), "lodz")
        self.assertEqual(normalize("Þórshöfn"), "thorshofn")

    def test_latin_filter(self):
        self.assertTrue(places.is_latin("Malmö"))
        self.assertTrue(places.is_latin("Saint-Jean d'Acre"))
        self.assertFalse(places.is_latin("Мальмё"))
        self.assertFalse(places.is_latin("ケルン"))


class SearchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = make(SAMPLE)

    def ids(self, query):
        return [s.geonameid for s in self.p.search(query)]

    def test_accents_are_optional(self):
        self.assertEqual(self.ids("Malmo"), [2692969])
        self.assertEqual(self.ids("malmö"), [2692969])
        self.assertEqual(self.ids("Tromso"), [3133880])
        self.assertEqual(self.ids("Koln"), [2886242])

    def test_alternate_names_show_the_main_name(self):
        (s,) = self.p.search("Cologne")
        self.assertEqual(s.label, "Köln, North Rhine-Westphalia, Germany")

    def test_only_latin_alternate_names_are_indexed(self):
        self.assertEqual(self.ids("Мальмё"), [])
        self.assertNotIn("кельн", self.p.keys)

    def test_order_by_population_and_one_entry_per_place(self):
        self.assertEqual(self.ids("Lund"), [2693678, 9999999, 4996248])

    def test_country_filter(self):
        self.assertEqual(self.ids("Lund, Sweden"), [2693678, 9999999])
        self.assertEqual(self.ids("Lund, Swe"), [2693678, 9999999])
        self.assertEqual(self.ids("Lund, united"), [4996248])
        self.assertEqual(self.ids("Lund, Atlantis"), [])
        self.assertEqual(self.ids("Lund,"), [2693678, 9999999, 4996248])

    def test_minimum_length_and_limit(self):
        self.assertEqual(self.ids("L"), [])
        self.assertEqual(self.ids(" l "), [])
        self.assertEqual(len(self.p.search("Lu", limit=2)), 2)

    def test_label_without_known_region(self):
        self.assertEqual(self.p.place(9999999).label, "Lundby, Sweden")
        self.assertEqual(self.p.place(2693678).label, "Lund, Skåne, Sweden")

    def test_place_lookup(self):
        p = self.p.place(2693678)
        self.assertEqual((p.lat, p.lon, p.timezone), (55.7, 13.19, "Europe/Stockholm"))
        self.assertIsNone(self.p.place(1))


class LoadTest(unittest.TestCase):
    def test_rows_without_zone_are_skipped(self):
        p = make(SAMPLE + [row(1, "Nowhere", "Nowhere", "", 1.0, 1.0, "SE", "", 5, "")])
        self.assertEqual((len(p), p.skipped_without_zone), (len(SAMPLE), 1))
        self.assertIsNone(p.place(1))

    def test_malformed_rows_are_rejected(self):
        for bad in ("1\tonly three\tfields\n",
                    row(1, "X", "X", "", 91.0, 0.0, "SE", "", 0, "Europe/Stockholm"),
                    row("x", "X", "X", "", 1.0, 0.0, "SE", "", 0, "Europe/Stockholm"),
                    SAMPLE[0]):  # duplicate id
            with self.assertRaises(DataFileError, msg=bad[:30]):
                make(SAMPLE + [bad])

    def test_unreadable_archive_content_is_a_data_error(self):
        admin1, countries = b"SE.27\tx\tx\t1\n", b"SE\tSWE\t752\tSW\tSweden\n"
        # A decoding error appears while reading, after the archive was opened.
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(places.CITIES_MEMBER, SAMPLE[0].encode() + b"\xff\xfe broken\n")
        with self.assertRaises(DataFileError):
            Places(buf.getvalue(), admin1, countries)
        # So does damage inside the compressed data.
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr(places.CITIES_MEMBER, "".join(SAMPLE) * 50)
        corrupt = bytearray(buf.getvalue())
        corrupt[60:70] = bytes(10)
        with self.assertRaises(DataFileError):
            Places(bytes(corrupt), admin1, countries)

    def test_markup_in_names_is_neutralized(self):
        p = make([row(5, "<b>Evil</b>", "Evil", "", 1.0, 1.0, "SE", "", 5, "Europe/Stockholm")])
        self.assertEqual(p.place(5).name, "?b?Evil?/b?")

    def test_checksum_is_required(self):
        with self.assertRaises(DataFileError):
            places.load(GEONAMES, {})


@unittest.skipUnless(os.path.isfile(os.path.join(GEONAMES, "cities1000.zip")), "GeoNames files not present")
class RealDataTest(unittest.TestCase):
    """The examples of section 17 against the real GeoNames files."""

    @classmethod
    def setUpClass(cls):
        sums = {rel: sha256_of(os.path.join(ROOT, "data", rel))
                for rel in files_under(os.path.join(ROOT, "data"), "geonames")}
        cls.p = places.load(GEONAMES, sums)

    def first(self, query):
        return self.p.search(query)[0]

    def test_examples(self):
        self.assertEqual(self.first("Malmo").label, "Malmö, Skåne, Sweden")
        self.assertEqual(self.first("Goteborg").geonameid, 2711537)   # main name Gothenburg
        self.assertEqual(self.first("Tromso").label, "Tromsø, Troms, Norway")
        self.assertEqual(self.first("Koln").label, "Köln, North Rhine-Westphalia, Germany")

    def test_country_filter(self):
        found = self.p.search("Lund, Sweden")
        self.assertTrue(found)
        self.assertTrue(all(s.label.endswith(", Sweden") for s in found))

    def test_stockholm_zone(self):
        s = self.first("Stockholm")
        self.assertEqual(self.p.place(s.geonameid).timezone, "Europe/Stockholm")


if __name__ == "__main__":
    unittest.main()
