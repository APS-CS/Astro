"""Eclipses 1900-2100: catalogue counts and internal consistency.

    python tools/verify/eclipse_scan.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the project root
from collections import Counter
import swisseph as swe
from astrocal.calendar import events as ev
from astrocal.core.ephemeris import body_position
from astrocal.core.timeutil import format_utc, jd_to_minute, year_start_jd

def hours_from_syzygy(e):
    # Independent of the lunation search: elongation divided by relative speed.
    (lm, vm), (ls, vs) = body_position(e.jd, swe.MOON), body_position(e.jd, swe.SUN)
    target = 0.0 if e.eclipse.solar else 180.0
    off = ((lm - ls - target + 180.0) % 360.0) - 180.0
    return abs(off / (vm - vs)) * 24.0

found = sorted(ev.eclipses(year_start_jd(1900), year_start_jd(2101)), key=lambda e: e.jd)
problems, worst, longest = [], 0.0, (0.0, None)
for a, b in zip(found, found[1:]):
    if a.eclipse.solar == b.eclipse.solar and b.jd - a.jd < 25:
        problems.append(("duplicate?", format_utc(jd_to_minute(b.jd))))
for e in found:
    h = hours_from_syzygy(e); worst = max(worst, h)
    if h >= 6: problems.append(("far from syzygy", e.text, format_utc(jd_to_minute(e.jd)), round(h, 2)))
    i = e.eclipse
    if i.totality:
        u2, u3 = i.totality
        if not u2 < e.jd < u3: problems.append(("max outside totality", format_utc(jd_to_minute(e.jd))))
        if (u3 - u2) * 1440 > longest[0]: longest = ((u3 - u2) * 1440, format_utc(jd_to_minute(e.jd)))
    if i.central_line and not i.central_line[0] < e.jd < i.central_line[1]:
        problems.append(("max outside central line", format_utc(jd_to_minute(e.jd))))
    if e.text == "Total Lunar Eclipse" and not i.totality: problems.append(("missing totality", e.jd))
    if e.text == "Total Solar Eclipse" and not (i.central_line or i.non_central): problems.append(("missing central", e.jd))

def counts(y0, y1):
    sel = [e for e in found if y0 <= jd_to_minute(e.jd).year <= y1]
    return Counter(e.text for e in sel)
for y0, y1 in ((1901, 2000), (2001, 2100)):
    c = counts(y0, y1)
    solar = {k.split()[0]: v for k, v in c.items() if "Solar" in k}
    lunar = {k.split()[0]: v for k, v in c.items() if "Lunar" in k}
    print(f"{y0}-{y1}: solar {sum(solar.values())} {dict(sorted(solar.items()))} | lunar {sum(lunar.values())} {dict(sorted(lunar.items()))}")
per_year = Counter(jd_to_minute(e.jd).year for e in found)
print("eclipses per year: min", min(per_year.values()), "max", max(per_year.values()))
print("non-central total solar eclipses:", [format_utc(jd_to_minute(e.jd))[:10] for e in found if e.eclipse.non_central])
print(f"largest distance to new/full moon: {worst:.2f} h; longest totality: {longest[0]:.1f} min ({longest[1]})")
print("problems:", len(problems)); [print("  ", p) for p in problems[:10]]
