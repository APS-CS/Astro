"""iCalendar output (RFC 5545): structure, folding, escaping, UIDs, reminders."""
import datetime as dt
import unittest

from astrocal.calendar import output_ics
from astrocal.core.timeutil import datetime_to_jd
from astrocal.calendar.events import EclipseInfo, Event

UTC = dt.timezone.utc


def event(when, text="Full Moon", kind="Lunation", position="23°41′ Virgo",
          bodies=("Moon", "Sun"), detail="Full Moon", eclipse=None):
    return Event(datetime_to_jd(when), kind, text, position, bodies, detail, eclipse)


def unfold(text):
    return text.replace("\r\n ", "")


class FoldingTest(unittest.TestCase):
    def test_short_line_unchanged(self):
        self.assertEqual(output_ics.fold("SUMMARY:Full Moon"), "SUMMARY:Full Moon")

    def test_lines_are_at_most_75_octets(self):
        line = "DESCRIPTION:" + "x" * 300
        physical = output_ics.fold(line).split("\r\n")
        self.assertTrue(all(len(p.encode("utf-8")) <= 75 for p in physical))
        self.assertTrue(all(p.startswith(" ") for p in physical[1:]))
        self.assertEqual(unfold(output_ics.fold(line)), line)

    def test_multibyte_character_at_the_boundary_is_not_split(self):
        # 74 one-octet characters, then '°' (2 octets) would straddle octet 75.
        for prefix in (73, 74, 75):
            line = "x" * prefix + "°′″" * 40
            folded = output_ics.fold(line)
            for part in folded.split("\r\n"):
                part.encode("utf-8")                       # decodable on its own
                self.assertLessEqual(len(part.encode("utf-8")), 75)
            self.assertEqual(unfold(folded), line)


class EscapingTest(unittest.TestCase):
    def test_text_escaping(self):
        self.assertEqual(output_ics.escape_text("a\\b;c,d\ne"), "a\\\\b\\;c\\,d\\ne")

    def test_control_characters_are_dropped(self):
        self.assertEqual(output_ics.escape_text("a\rb\tc" + chr(0x7F) + "d"), "abcd")


class CalendarTest(unittest.TestCase):
    def setUp(self):
        self.full = event(dt.datetime(2027, 3, 14, 9, 23, 40, tzinfo=UTC))
        self.aspect = event(dt.datetime(2027, 4, 3, 12, 59, tzinfo=UTC),
                            text="Jupiter trine Saturn (pass 2 of 3)", kind="Aspect",
                            position="Jupiter 17°08′ Leo, Saturn 17°08′ Aries",
                            bodies=("Jupiter", "Saturn"), detail="trine")
        info = EclipseInfo(True, "9°55′ Leo", central_line=(datetime_to_jd(dt.datetime(2027, 8, 2, 8, 25, tzinfo=UTC)),
                                                            datetime_to_jd(dt.datetime(2027, 8, 2, 11, 48, tzinfo=UTC))))
        self.eclipse = event(dt.datetime(2027, 8, 2, 10, 7, tzinfo=UTC), text="Total Solar Eclipse",
                             kind="Eclipse", position="9°55′ Leo, see Eclipses",
                             bodies=("Sun", "Moon"), detail="Total Solar Eclipse", eclipse=info)
        self.text = output_ics.render(2027, [self.full, self.aspect, self.eclipse], 7)

    def test_crlf_and_envelope(self):
        self.assertTrue(self.text.endswith("END:VCALENDAR\r\n"))
        self.assertNotIn("\n", self.text.replace("\r\n", ""))
        lines = unfold(self.text).split("\r\n")
        self.assertEqual(lines[:5], ["BEGIN:VCALENDAR", "VERSION:2.0",
                                     "PRODID:-//astro-calendar//2027//EN",
                                     "CALSCALE:GREGORIAN", "METHOD:PUBLISH"])
        self.assertEqual(lines.count("BEGIN:VEVENT"), 3)
        self.assertEqual(lines.count("BEGIN:VALARM"), 3)

    def test_event_fields(self):
        lines = unfold(self.text).split("\r\n")
        self.assertIn("DTSTAMP:20270101T000000Z", lines)
        self.assertIn("DTSTART:20270314T092400Z", lines)        # 09:23:40 rounds to 09:24
        self.assertIn("SUMMARY:Jupiter trine Saturn (pass 2 of 3)", lines)
        self.assertIn("DESCRIPTION:Jupiter 17°08′ Leo\\, Saturn 17°08′ Aries", lines)
        self.assertIn("CATEGORIES:Aspect", lines)
        self.assertIn("TRIGGER:-P7D", lines)
        self.assertIn("DESCRIPTION:Publish: Full Moon", lines)
        self.assertIn("DESCRIPTION:Position: 9°55′ Leo (Sun)\\nCentral line: 08:25–11:48 UTC", lines)
        self.assertNotIn("DTEND", self.text)
        self.assertNotIn("DURATION", self.text)

    def test_uids_are_stable_and_ignore_the_label(self):
        first = output_ics.uid(self.aspect)
        relabelled = Event(self.aspect.jd, "Aspect", "Jupiter trine Saturn (pass 2)",
                           self.aspect.position, self.aspect.bodies, "trine")
        self.assertEqual(output_ics.uid(relabelled), first)
        self.assertRegex(first, r"^[0-9a-f]{32}@astro-calendar\.local$")
        self.assertNotEqual(output_ics.uid(self.full), first)

    def test_deterministic(self):
        self.assertEqual(self.text, output_ics.render(2027, [self.full, self.aspect, self.eclipse], 7))

    def test_duplicate_uids_are_refused(self):
        with self.assertRaises(ValueError):
            output_ics.render(2027, [self.full, self.full], 7)

    def test_zero_lead_days(self):
        self.assertIn("TRIGGER:-P0D", output_ics.render(2027, [self.full], 0))


if __name__ == "__main__":
    unittest.main()
