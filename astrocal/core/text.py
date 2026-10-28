"""Text from untrusted data, made safe before it reaches any output or the console."""
from __future__ import annotations

import unicodedata

# Characters allowed in names besides letters, combining marks and digits.
# Markup characters (< > | * _ ` [ ] \ # ;) are deliberately absent.
_NAME_PUNCTUATION = frozenset(" .,'‘’()-&/")


def safe_name(value) -> str:
    """A name reduced to letters, marks, digits, spaces and plain punctuation.

    Anything else, including markup and control characters, becomes "?".
    """
    if not isinstance(value, str):
        return ""
    out = []
    for ch in unicodedata.normalize("NFC", value):
        category = unicodedata.category(ch)
        if category[0] in "LMN" or ch in _NAME_PUNCTUATION:
            out.append(ch)
        elif category[0] == "Z":
            out.append(" ")
        else:
            out.append("?")
    return " ".join("".join(out).split())


_CONSOLE_UNSAFE = frozenset({"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"})


def console_safe(text: str) -> str:
    """text for a console line: control, format and separator characters are
    shown as escapes (\\x1b, \\u202e), so a file name in a message cannot
    move the cursor, change colours, reorder the line or start a new one."""
    return "".join(ascii(ch)[1:-1] if unicodedata.category(ch) in _CONSOLE_UNSAFE else ch
                   for ch in text)
