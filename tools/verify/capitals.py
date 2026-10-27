"""Independent check of lunar visibility with Swiss Ephemeris' topocentric
positions and refraction model, for capital cities.

    python tools/verify/capitals.py COUNTRIES.geojson MARINE.geojson
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the project root
import math, sys
import swisseph as swe
from astrocal.calendar import eclipse_geo, geo, events as ev
from astrocal.core.timeutil import format_utc, jd_to_minute, year_start_jd
CAPITALS = {"CHE": (7.45, 46.95), "SWZ": (31.13, -26.32), "LUX": (6.13, 49.61), "ESP": (-3.70, 40.42),
            "JPN": (139.69, 35.69), "USA": (-77.04, 38.90), "AUS": (149.13, -35.28), "BRA": (-47.88, -15.79),
            "RUS": (37.62, 55.75), "CHN": (116.40, 39.90), "EGY": (31.24, 30.04), "IND": (77.21, 28.61),
            "MEX": (-99.13, 19.43), "KEN": (36.82, -1.29), "PER": (-77.04, -12.05), "CAN": (-75.70, 45.42),
            "SWE": (18.07, 59.33), "ISL": (-21.90, 64.15), "NZL": (174.78, -41.29), "ZAF": (28.19, -25.75),
            "ARG": (-58.38, -34.60), "GBR": (-0.13, 51.51), "FRA": (2.35, 48.86), "IDN": (106.85, -6.21),
            "NGA": (7.49, 9.06), "CHL": (-70.67, -33.45), "THA": (100.50, 13.75), "TUR": (32.86, 39.93)}
g = geo.load(sys.argv[1], sys.argv[2])
def sees(lon, lat, times):
    swe.set_topo(lon, lat, 0)
    best = -90.0
    for t in times:
        xx, _ = swe.calc_ut(t, swe.MOON, swe.FLG_MOSEPH | swe.FLG_EQUATORIAL | swe.FLG_TOPOCTR)
        az, true_alt, app_alt = swe.azalt(t, swe.EQU2HOR, (lon, lat, 0), 1013.25, 10.0, (xx[0], xx[1], xx[2]))
        semi = math.degrees(math.asin(1737.4 / (xx[2] * 149597870.7)))
        best = max(best, app_alt + semi)
    return best
problems = 0
for y in (2025, 2026, 2028, 2029):
    for e in ev.eclipses(year_start_jd(y), year_start_jd(y + 1)):
        if not e.eclipse.totality: continue
        times = eclipse_geo.sample_times(*e.eclipse.totality)
        listed = dict(eclipse_geo.lunar_visibility(g.countries, *e.eclipse.totality))
        visible_caps = 0
        for code, (lon, lat) in CAPITALS.items():
            alt = sees(lon, lat, times)
            text = listed.get(code)
            if alt > 0.3 and text is None:
                problems += 1; print(f"  PROBLEM {format_utc(jd_to_minute(e.jd))} {code}: capital sees it (upper limb {alt:.2f}°) but country not listed")
            if text is not None and "partly" not in text and alt < -0.3:
                problems += 1; print(f"  PROBLEM {format_utc(jd_to_minute(e.jd))} {code}: listed as fully visible but capital limb at {alt:.2f}°")
            visible_caps += alt > 0
        print(f"{format_utc(jd_to_minute(e.jd))}: {len(listed)} countries listed, {visible_caps}/{len(CAPITALS)} capitals see totality")
print("problems:", problems)
