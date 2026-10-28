"""Text made safe for output and for the console."""
import unittest

from astrocal.core.text import console_safe


class ConsoleSafeTest(unittest.TestCase):
    def test_control_format_and_separator_characters_are_escaped(self):
        self.assertEqual(console_safe("a\x1b[31mb\r\nc\u202ed\u2028e\x00"),
                         "a\\x1b[31mb\\r\\nc\\u202ed\\u2028e\\x00")

    def test_ordinary_text_is_unchanged(self):
        for text in ("Self-test passed (509 data files, 0.41 s).", "Malmö, Skåne", "Sun 10°06′ “x” – y"):
            self.assertEqual(console_safe(text), text)


if __name__ == "__main__":
    unittest.main()
