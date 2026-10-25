"""Markdown rendering."""
import datetime as dt
import unittest

from astrocal.ephemeris import datetime_to_jd
from astrocal.events import Event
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


if __name__ == "__main__":
    unittest.main()
