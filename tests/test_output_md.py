"""Markdown rendering."""
import datetime as dt
import unittest

from astrocal.ephemeris import datetime_to_jd
from astrocal.events import EclipseInfo, Event
from astrocal.output_md import publish_by, render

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
        self.assertTrue(text.endswith("|\n"))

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
        tail = text.split("## Eclipses\n", 1)[1]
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


if __name__ == "__main__":
    unittest.main()
