"""Independent hourly brute force, compared with the program's events.

    python tools/verify/brute.py 2025 2026 2027

Uses swisseph directly on purpose: it must not share code with the search.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the project root
import math, sys, time
import swisseph as swe
from itertools import combinations
from astrocal.calendar import events as ev
from astrocal.calendar.grid import search_window
from astrocal.core.ephemeris import ALL_BODIES, BODY_NAMES, PLANETS
from astrocal.core.timeutil import format_utc, jd_to_minute

F = swe.FLG_MOSEPH | swe.FLG_SPEED
H = 1 / 24

def my_unwrap(xs):
    out, off = [xs[0]], 0.0
    for a, b in zip(xs, xs[1:]):
        d = b - a
        off += -360 if d > 180 else (360 if d < -180 else 0)
        out.append(b + off)
    return out

def brute_crossings(ts, u, step, offsets):
    res = []
    for i in range(len(ts) - 1):
        a, b = u[i], u[i + 1]
        lo, hi = min(a, b), max(a, b)
        for r in offsets:
            k = math.ceil((lo - r) / step)
            while step * k + r <= hi:
                m = step * k + r
                # half-open to avoid double counting: (a, b] for rising, [b, a) for falling
                if (b > a and a < m <= b) or (b < a and b <= m < a):
                    res.append((ts[i], ts[i + 1], m, 1 if b > a else -1))
                k += 1
    return res

def brute_stations(ts, v):
    return [(ts[i], ts[i + 1], 1 if v[i + 1] >= 0 else -1)
            for i in range(len(ts) - 1) if (v[i] >= 0) != (v[i + 1] >= 0)]

def match(prog, brute, label):
    # prog: list of (t, key); brute: list of (t1, t2, key)
    used = [False] * len(brute)
    missing_in_brute = []
    j0 = 0
    brute_sorted = sorted(range(len(brute)), key=lambda i: brute[i][0])
    for t, key in sorted(prog):
        hit = None
        for i in brute_sorted:
            t1, t2, k = brute[i]
            if t1 - 1e-5 <= t <= t2 + 1e-5 and k == key and not used[i]:
                hit = i; break
        if hit is None: missing_in_brute.append((t, key))
        else: used[hit] = True
    missing_in_prog = [brute[i] for i in range(len(brute)) if not used[i]]
    ok = not missing_in_brute and not missing_in_prog
    print(f"  {label:28s} program {len(prog):4d}  brute {len(brute):4d}  "
          f"{'OK' if ok else 'MISMATCH'}")
    for x in missing_in_brute[:5]: print("    only program:", format_utc(jd_to_minute(x[0])), x[1])
    for x in missing_in_prog[:5]: print("    only brute:  ", format_utc(jd_to_minute(x[0])), x[2:])
    return ok

all_ok = True
for year in map(int, sys.argv[1:]):
    t0 = time.time()
    start, end = search_window(year)
    grid = ev.build_grid(year)
    end = grid.end
    n = int(round((end - start) / H))
    ts = [start + i * H for i in range(n + 1)]
    lon, spd = {}, {}
    for b in ALL_BODIES:
        xs = [swe.calc_ut(t, b, F)[0] for t in ts]
        lon[b] = [x[0] for x in xs]; spd[b] = [x[3] for x in xs]
    print(f"=== {year} (hourly brute force, {len(ts)} samples per body)")
    evs = ev.lunations(grid) + ev.ingresses_and_stations(grid) + ev.aspects(grid)
    # lunations
    u = my_unwrap([m - s for m, s in zip(lon[swe.MOON], lon[swe.SUN])])
    br = [(a, b, "New Moon" if round(m) % 360 == 0 else "Full Moon")
          for a, b, m, d in brute_crossings(ts, u, 360, (0, 180))]
    all_ok &= match([(e.jd, e.text) for e in evs if e.kind == "Lunation"], br, "lunations")
    # ingresses and stations
    for b in (swe.SUN,) + PLANETS:
        name = BODY_NAMES[b]
        u = my_unwrap(lon[b])
        br = [(a, c, (ev.SIGNS[round(m / 30) % 12] if d > 0 else ev.SIGNS[(round(m / 30) - 1) % 12], d))
              for a, c, m, d in brute_crossings(ts, u, 30, (0,))]
        prog = [(e.jd, (e.detail, -1 if e.text.endswith("(retrograde)") else 1))
                for e in evs if e.kind == "Ingress" and e.bodies == (name,)]
        all_ok &= match(prog, br, f"{name} ingresses")
        if b != swe.SUN:
            br = [(a, c, "direct" if d > 0 else "retrograde") for a, c, d in brute_stations(ts, spd[b])]
            prog = [(e.jd, e.detail) for e in evs if e.kind == "Station" and e.bodies == (name,)]
            all_ok &= match(prog, br, f"{name} stations")
    # aspects (window part only; program extends backwards but returns window hits)
    names = {0: "conjunct", 60: "sextile", 90: "square", 120: "trine", 180: "opposite"}
    for a, b in combinations(ev.ASPECT_BODIES, 2):
        u = my_unwrap([x - y for x, y in zip(lon[a], lon[b])])
        br = [(t1, t2, names[min(round(m) % 360, 360 - round(m) % 360)])
              for t1, t2, m, d in brute_crossings(ts, u, 360, (0, 60, 90, 120, 180, 240, 270, 300))]
        prog = [(e.jd, e.detail) for e in evs if e.kind == "Aspect"
                and e.bodies == (BODY_NAMES[a], BODY_NAMES[b])]
        all_ok &= match(prog, br, f"{BODY_NAMES[a]}-{BODY_NAMES[b]}")
    # residuals in time units: |f(t) - target| / |f'(t)|
    worst = 0.0
    for e in evs:
        if e.kind == "Lunation":
            m, mv = swe.calc_ut(e.jd, swe.MOON, F)[0][0:4:3]
            s, sv = swe.calc_ut(e.jd, swe.SUN, F)[0][0:4:3]
            target = 0 if e.text == "New Moon" else 180
            res = abs(((m - s - target + 180) % 360) - 180) / abs(mv - sv)
            worst = max(worst, res)
    print(f"  worst lunation residual: {worst * 86400:.3f} s")
    print(f"  ({time.time() - t0:.0f} s)")
print("ALL OK" if all_ok else "MISMATCHES FOUND")
