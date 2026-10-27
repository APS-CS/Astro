"""HTML page: security properties and parity with the Markdown file.

The page's script is not run here (that needs a browser); instead the tests
check the data and policy it relies on, and recompute the copied text the way
the script does.
"""
import base64
import datetime as dt
import hashlib
import json
import re
import unittest

from astrocal.calendar import events as ev
from astrocal.core.timeutil import datetime_to_jd
from astrocal.calendar.events import Event
from astrocal.calendar.output_html import render_page
from astrocal.calendar.output_md import render

UTC = dt.timezone.utc
GENERATED = dt.datetime(2026, 10, 25, 12, 0, tzinfo=UTC)
DATA_ELEMENT = re.compile(r'<script id="calendar-data" type="application/json">(.*?)</script>', re.S)


def event(when, text, kind="Lunation", position="23°41′ Virgo"):
    return Event(datetime_to_jd(when), kind, text, position, ("Moon",), text)


def parts(page):
    """The policy, the inline style and script, the parsed data, and the page
    with its data element emptied (the markup that is not data)."""
    csp = re.search(r'http-equiv="Content-Security-Policy" content="([^"]*)"', page).group(1)
    style = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    script = re.search(r"<script>(.*?)</script>", page, re.S).group(1)
    data = json.loads(DATA_ELEMENT.search(page).group(1))
    markup = DATA_ELEMENT.sub("", page)
    return csp, style, script, data, markup


def copied_text(data, year, lead):
    """The text the copy button produces, computed the way the script does."""
    entry = data["years"][str(year)]

    def lines(rows):
        out = []
        for utc, kind, text, position in rows:
            day = dt.date.fromisoformat(utc[:10]) - dt.timedelta(days=lead)
            out.append("| " + " | ".join([utc, text, position, data["types"][kind],
                                          day.isoformat()]) + " |")
        return out

    cutoff = (dt.date(year + 1, 1, 1) + dt.timedelta(days=lead)).isoformat()
    carry = [row for row in entry["carry"] if row[0][:10] < cutoff]
    carry_part = entry["carryHeading"] + (entry["header"][-2:] + lines(carry) if carry
                                          else ["", data["noCarryOver"]])
    return "\n".join(entry["header"] + lines(entry["events"]) + entry["eclipses"]
                     + carry_part + entry["notes"]) + "\n"


class PageSecurityTest(unittest.TestCase):
    HOSTILE = "</script><script>alert(1)</script><!-- & more"

    @classmethod
    def setUpClass(cls):
        cls.events = [
            event(dt.datetime(2026, 3, 3, 11, 34, tzinfo=UTC), "Full Moon"),
            event(dt.datetime(2026, 6, 1, 8, 0, tzinfo=UTC), cls.HOSTILE, kind="Aspect",
                  position='<img src="x" onerror="alert(1)">'),
        ]
        cls.page = render_page({2026: (cls.events, [])}, GENERATED, "2.10.3.2", 7, 365)

    def test_policy_pins_inline_style_and_script_by_hash(self):
        csp, style, script, _, _ = parts(self.page)
        for text in (style, script):
            digest = base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode()
            self.assertIn(f"'sha256-{digest}'", csp)
        self.assertIn("default-src 'none'", csp)
        self.assertNotIn("unsafe", csp)

    def test_markup_refers_to_nothing_outside_the_page(self):
        _, style, _, _, markup = parts(self.page)
        self.assertNotRegex(markup, r"(?i)\bhttps?:")
        self.assertNotRegex(markup, r"(?i)\b(src|href|action|srcset|poster|formaction)\s*=")
        self.assertNotIn("url(", style)
        self.assertNotIn("@import", style)

    def test_data_cannot_break_out_of_its_element(self):
        self.assertEqual(self.page.count("<script"), 2)
        self.assertEqual(self.page.count("</script>"), 2)
        self.assertNotIn("<!--", self.page)
        _, _, _, data, _ = parts(self.page)
        rows = data["years"]["2026"]["events"]
        self.assertEqual([r[2] for r in rows], ["Full Moon", self.HOSTILE])
        self.assertEqual(rows[1][3], '<img src="x" onerror="alert(1)">')

    def test_deterministic(self):
        self.assertEqual(self.page, render_page({2026: (self.events, [])}, GENERATED,
                                                "2.10.3.2", 7, 365))

    def test_years_must_be_consecutive(self):
        for years in ({}, {2025: ([], []), 2027: ([], [])}):
            with self.assertRaises(ValueError):
                render_page(years, GENERATED, "2.10.3.2", 7, 365)


class MarkdownParityTest(unittest.TestCase):
    """The copied text must equal the command line's Markdown file."""

    @classmethod
    def setUpClass(cls):
        window = ev.all_events(ev.build_grid(2026), 2026)
        cls.events, cls.carry = ev.in_year(window, 2026), ev.carry_over(window, 2026)
        cls.page = render_page({2025: ([], []), 2026: (cls.events, cls.carry)}, GENERATED,
                               "2.10.3.2", 7, 365)

    def test_copied_text_equals_markdown_file(self):
        _, _, _, data, _ = parts(self.page)
        self.assertIn("## Eclipses", data["years"]["2026"]["eclipses"])
        for lead in (0, 7, 40, 365):
            self.assertEqual(copied_text(data, 2026, lead),
                             render(2026, self.events, GENERATED, lead, "2.10.3.2", carry=self.carry))
        self.assertEqual(copied_text(data, 2025, 7), render(2025, [], GENERATED, 7, "2.10.3.2"))

    def test_settings_for_the_script(self):
        _, _, _, data, _ = parts(self.page)
        self.assertEqual((data["first"], data["last"], data["leadDays"], data["maxLeadDays"]),
                         (2025, 2026, 7, 365))
        self.assertEqual(data["types"], list(ev.TYPE_ORDER))


if __name__ == "__main__":
    unittest.main()
