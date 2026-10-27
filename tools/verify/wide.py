"""Structural checks over a range of years, plus the tangent guard and
carry-over labels.

    python tools/verify/wide.py 1900 2100
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the project root
import math, re, sys, time
from collections import Counter
import swisseph as swe
import astrocal.calendar.search as search
from astrocal.calendar import events as ev
from astrocal.calendar.search import unwrap
from astrocal.core.ephemeris import BODY_NAMES, PLANETS, body_position
from astrocal.core.timeutil import format_utc, jd_to_minute, year_start_jd

hidden = []
orig = search._hidden_turns
def counting(s, tol):
    r = orig(s, tol); hidden.extend(r); return r
search._hidden_turns = counting

y0, y1 = int(sys.argv[1]), int(sys.argv[2])
problems = []; counts = Counter(); carry = {}
nm_gap = [99, 0]
t0 = time.time()
for year in range(y0, y1 + 1):
    grid = ev.build_grid(year)
    lun = sorted(ev.lunations(grid), key=lambda e: e.jd)
    ing = ev.ingresses_and_stations(grid)
    asp = ev.aspects(grid)
    for a, b in zip(lun, lun[1:]):
        if a.text == b.text: problems.append((year, "lunation repeat", format_utc(jd_to_minute(b.jd))))
    new = [e.jd for e in lun if e.text == "New Moon"]
    for a, b in zip(new, new[1:]):
        nm_gap[0] = min(nm_gap[0], b - a); nm_gap[1] = max(nm_gap[1], b - a)
    y = ev.in_year(lun, year)
    for name in ("New Moon", "Full Moon"):
        c = sum(e.text == name for e in y); counts[(name, c)] += 1
        if c not in (12, 13): problems.append((year, name, c))
    sun = [e for e in ev.in_year(ing, year) if e.bodies == ("Sun",) and e.kind == "Ingress"]
    if len(sun) != 12: problems.append((year, "sun ingresses", len(sun)))
    for body in (swe.SUN,) + PLANETS:
        name = BODY_NAMES[body]
        st = sorted((e for e in ing if e.kind == "Station" and e.bodies == (name,)), key=lambda e: e.jd)
        for a, b in zip(st, st[1:]):
            if a.detail == b.detail: problems.append((year, name, "station repeat"))
        mi = [e for e in ev.in_year(st, year)] if name == "Mercury" else None
        if mi is not None:
            counts[("Mercury stations", len(mi))] += 1
            if not 6 <= len(mi) <= 8: problems.append((year, "mercury stations", len(mi)))
        ins = [e for e in ing if e.kind == "Ingress" and e.bodies == (name,)]
        back = sum(e.text.endswith("(retrograde)") for e in ins)
        lon = unwrap(grid.lon[body])
        if (len(ins) - 2 * back) != math.floor(lon[-1] / 30) - math.floor(lon[0] / 30):
            problems.append((year, name, "ingress balance"))
        for e in ins:
            v = body_position(e.jd, body)[1]
            if (v < 0) != e.text.endswith("(retrograde)"): problems.append((year, e.text, "speed sign"))
    # G1: aspect hits in the first 7 days of next year
    ny = year_start_jd(year + 1)
    for e in asp:
        if ny <= e.jd < ny + 7:
            carry[(e.bodies, e.detail, round(e.jd, 4))] = [e.text]
    for e in asp:
        k = (e.bodies, e.detail, round(e.jd, 4))
        if jd_to_minute(e.jd).year == year and k in carry:
            carry[k].append(e.text)

print(f"years {y0}-{y1}: {len(problems)} structural problems ({time.time() - t0:.0f} s)")
for p in problems[:20]: print("  ", p)
print("new-moon spacing (days): min %.3f max %.3f" % tuple(nm_gap))
print("count distribution:", sorted(counts.items()))
print("tangent guard: hidden station pairs found:", len(hidden) // 2)
diff = [(k, v) for k, v in carry.items() if len(v) == 2 and v[0] != v[1]]
print(f"G1: {len(carry)} aspect hits within 7 days after New Year; label differs from next year's own run: {len(diff)}")
for k, v in diff[:10]: print("  ", format_utc(jd_to_minute(k[2])), v[0], "->", v[1])
