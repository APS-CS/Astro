"""Markdown rendering."""
import datetime as dt
import unittest

from astrocal.core.timeutil import datetime_to_jd
from astrocal.calendar.events import EclipseInfo, Event
from astrocal.calendar.output_md import publish_by, render

UTC = dt.timezone.utc


def event(when, kind="Lunation", text="Full Moon", position="23°41′ Virgo"):
    return Event(datetime_to_jd(when), kind, text, position, ("Moon", "Sun"), text)


class MarkdownTest(unittest.TestCase):
    def test_publish_by(self):
        e = event(dt.datetime(2027, 3, 14, 9, 23, tzinfo=UTC))
        self.assertEqual(publish_by(e, 7), "2027-03-07")
        # Minute rounding can move an event to the next day.
        e = event(dt.datetime(2027, 3, 14, 23, 59, 45, tzinfo=UTC))
        self.assertEqual(publish_by(e, 7), "2027-03-08")

    def test_row(self):
        e = event(dt.datetime(2027, 3, 14, 9, 23, tzinfo=UTC))
        text = render(2027, [e], dt.datetime(2026, 10, 24, 12, 0, tzinfo=UTC), 7, "x")
        self.assertIn("| 2027-03-14 09:23 UTC | Full Moon | 23°41′ Virgo "
                      "| Lunation | 2027-03-07 |", text)
        self.assertIn("- Events: 1 (Lunation 1)", text)
        self.assertNotIn("## Eclipses", text)
        self.assertTrue(text.endswith("outer planets.\n"))   # the last note ends the file

    def test_eclipses_section(self):
        jd = lambda *t: datetime_to_jd(dt.datetime(*t, tzinfo=UTC))
        lunar = Event(jd(2026, 3, 3, 11, 33, 42), "Eclipse", "Total Lunar Eclipse",
                      "12°54′ Virgo, see Eclipses", ("Sun", "Moon"), "Total Lunar Eclipse",
                      EclipseInfo(False, "12°54′ Virgo",
                                  totality=(jd(2026, 3, 3, 11, 4, 34), jd(2026, 3, 3, 12, 2, 51))))
        solar = Event(jd(2026, 8, 12, 17, 45, 57), "Eclipse", "Total Solar Eclipse",
                      "19°24′ Leo, see Eclipses", ("Sun", "Moon"), "Total Solar Eclipse",
                      EclipseInfo(True, "19°24′ Leo",
                                  central_line=(jd(2026, 8, 12, 17, 0, 6), jd(2026, 8, 12, 18, 32, 1))))
        hidden = Event(jd(2043, 4, 9, 18, 57), "Eclipse", "Total Solar Eclipse", "x", ("Sun", "Moon"),
                       "Total Solar Eclipse", EclipseInfo(True, "19°50′ Aries", non_central=True))
        ring = Event(jd(2043, 10, 3, 3, 1), "Eclipse", "Annular Solar Eclipse", "x", ("Sun", "Moon"),
                     "Annular Solar Eclipse", EclipseInfo(True, "9°50′ Libra", non_central=True))
        text = render(2026, [lunar, solar, hidden, ring],
                      dt.datetime(2026, 10, 24, 12, 0, tzinfo=UTC), 7, "x")
        tail = text.split("## Eclipses\n", 1)[1].split("\n## Early", 1)[0]
        self.assertEqual(tail, "\n".join([
            "",
            "### Total Lunar Eclipse — 2026-03-03 11:34 UTC",
            "- Position: 12°54′ Virgo (Moon)",
            "- Totality: 11:05–12:03 UTC (58 min)",
            "",
            "### Total Solar Eclipse — 2026-08-12 17:46 UTC",
            "- Position: 19°24′ Leo (Sun)",
            "- Central line: 17:00–18:32 UTC",
            "",
            "### Total Solar Eclipse — 2043-04-09 18:57 UTC",
            "- Position: 19°50′ Aries (Sun)",
            "- Non-central total eclipse: the central line misses the Earth",
            "",
            "### Annular Solar Eclipse — 2043-10-03 03:01 UTC",
            "- Position: 9°50′ Libra (Sun)",
            "- Non-central annular eclipse: the central line misses the Earth",
        ]) + "\n")

    def test_layout_and_carry_over(self):
        main =[event(dt.datetime(2026, 12, 30, 10, 0, tzinfo=UTC))]
        carry = [event(dt.datetime(2027, 1, 3, 9, 0, tzinfo=UTC), text="New Moon"),
                 event(dt.datetime(2027, 1, 7, 23, 59, tzinfo=UTC), text="Last before cut"),
                 event(dt.datetime(2027, 1, 8, 0, 0, tzinfo=UTC), text="Exactly at cut")]
        text = render(2026, main, dt.datetime(2026, 10, 24, 12, 0, tzinfo=UTC), 7, "x",
                      carry=carry)
        headings = [line for line in text.split("\n") if line.startswith("## ")]
        self.assertEqual(headings, ["## Metadata", "## Events",
                                    "## Early 2027 (publish within 2026)", "## Notes"])
        early = text.split("## Early 2027 (publish within 2026)\n", 1)[1].split("\n\n## Notes")[0]
        self.assertEqual(early.split("\n")[2:], [
            "| 2027-01-03 09:00 UTC | New Moon | 23°41′ Virgo | Lunation | 2026-12-27 |",
            "| 2027-01-07 23:59 UTC | Last before cut | 23°41′ Virgo | Lunation | 2026-12-31 |",
        ])
        self.assertIn("- Events: 1 (Lunation 1)", text)              # main table only
        empty = render(2026, main, dt.datetime(2026, 10, 24, 12, 0, tzinfo=UTC), 0, "x",
                       carry=carry)
        self.assertIn("## Early 2027 (publish within 2026)\n\nNo events.\n", empty)

    def test_notes(self):
        plain = render(2026, [], dt.datetime(2026, 10, 24, 12, 0, tzinfo=UTC), 7, "x")
        geo = render(2026, [], dt.datetime(2026, 10, 24, 12, 0, tzinfo=UTC), 7, "x",
                     geo_used=True)
        notes = lambda text: [l for l in text.split("## Notes\n")[1].split("\n") if l]
        self.assertEqual(len(notes(plain)), 3)
        self.assertEqual(len(notes(geo)), 7)
        self.assertTrue(notes(geo)[0].startswith("- † Names"))
        self.assertTrue(notes(geo)[2].startswith("- Times are Universal Time"))
        self.assertEqual(len(set(notes(geo))), 7)                    # each once


if __name__ == "__main__":
    unittest.main()
