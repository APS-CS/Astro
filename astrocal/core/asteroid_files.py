"""File names of the Swiss Ephemeris asteroid files.

Kept apart from ephemeris.py so that tools/asteroid_list.py can use it
without pyswisseph. Swiss Ephemeris 2.10.03 (swephlib.c, swi_gen_filename,
and sweph.c, the file search) looks for asteroid N in the ephemeris folder as

    ast{N // 1000}/se{N:05d}.se1     long file (N up to 99 999)
    ast{N // 1000}/s{N:06d}.se1      long file (N above 99 999)
    the same with 's' before '.se1'  short file, tried when the long is absent
    the long name without ast{K}/    tried last, in the folder itself

The natal app uses the short files (1500 or 1800 to 2100, a fraction of the
size). Since the library tries several names, the app also checks which file
was actually read (ephemeris.file_body_source).
"""
from __future__ import annotations

EPHEMERIS_FOLDER = "ephe"


def relative_path(number: int) -> str:
    """'ephe/ast0/se00433s.se1' for 433 Eros, relative to the data folder."""
    if type(number) is not int or number < 1:
        raise ValueError(f"not an asteroid number: {number!r}")
    stem = f"s{number:06d}" if number > 99999 else f"se{number:05d}"
    return f"{EPHEMERIS_FOLDER}/ast{number // 1000}/{stem}s.se1"
