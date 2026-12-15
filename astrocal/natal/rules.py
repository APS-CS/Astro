"""The rules of the fact sheet (docs/natal-faktaark.md), version 1.

Every table, name list and limit that the fact sheet applies is a named
constant here, and nowhere else; the sheet's own "Regler" section is written
from these constants, so it always states the rules that were used.

Angle limits are whole arcminutes (an int), so that the text never shows a
limit rounded from a float; the comparison uses limit / 60 degrees.
"""
from __future__ import annotations

from fractions import Fraction

RULES_VERSION = 1

# --- names ---------------------------------------------------------------------

SIGNS = ("Väduren", "Oxen", "Tvillingarna", "Kräftan", "Lejonet", "Jungfrun", "Vågen",
         "Skorpionen", "Skytten", "Stenbocken", "Vattumannen", "Fiskarna")

PLANETS = ("Solen", "Månen", "Merkurius", "Venus", "Mars", "Jupiter", "Saturnus",
           "Uranus", "Neptunus", "Pluto")
CLASSICAL = PLANETS[:7]
NORTH_NODE, SOUTH_NODE, LILITH, CHIRON = "Nordnoden", "Sydnoden", "Lilith", "Chiron"
FORTUNE, VERTEX = "Lyckopunkten", "Vertex"
ASC, MC, DSC, IC = "ASC", "MC", "DSC", "IC"
CERES, PALLAS, JUNO, VESTA = "Ceres", "Pallas", "Juno", "Vesta"
# R16: the large asteroids, by MPC number in the asteroid list.
BIG_ASTEROIDS = {CERES: 1, PALLAS: 2, JUNO: 3, VESTA: 4}

# The factors, each with a block of its own, in this order.
FACTORS = PLANETS + (NORTH_NODE, LILITH, CHIRON) + tuple(BIG_ASTEROIDS) + (FORTUNE, VERTEX,
                                                                          ASC, MC)
# Every point, in the order used for ties and for group names.
POINT_ORDER = (PLANETS + (NORTH_NODE, SOUTH_NODE, LILITH, CHIRON) + tuple(BIG_ASTEROIDS)
               + (FORTUNE, VERTEX, ASC, MC, DSC, IC))
# Points reported in another factor's block.
COMPANIONS = {ASC: (DSC,), MC: (IC,), NORTH_NODE: (SOUTH_NODE,)}

# The chart's names (natal.chart) and the fact sheet's. Node (T) and
# Lilith (T) are not used.
CHART_NAMES = {
    "Sun": "Solen", "Moon": "Månen", "Mercury": "Merkurius", "Venus": "Venus",
    "Mars": "Mars", "Jupiter": "Jupiter", "Saturn": "Saturnus", "Uranus": "Uranus",
    "Neptune": "Neptunus", "Pluto": "Pluto", "Node (M)": NORTH_NODE,
    "Lilith (M)": LILITH, "Chiron": CHIRON, "Fortune": FORTUNE, "Vertex": VERTEX,
    "ASC": ASC, "MC": MC, "DSC": DSC, "IC": IC,
}

CONJUNCTION, SEXTILE, SQUARE, TRINE, OPPOSITION = 0, 60, 90, 120, 180
SEMISEXTILE, SEMISQUARE, QUINTILE = 30, 45, 72
SESQUIQUADRATE, BIQUINTILE, QUINCUNX = 135, 144, 150
MAJOR_ASPECTS = (CONJUNCTION, SEXTILE, SQUARE, TRINE, OPPOSITION)
MINOR_ASPECTS = (SEMISEXTILE, SEMISQUARE, QUINTILE, SESQUIQUADRATE, BIQUINTILE, QUINCUNX)
ASPECT_NAMES = {CONJUNCTION: "konjunktion", SEXTILE: "sextil", SQUARE: "kvadrat",
                TRINE: "trigon", OPPOSITION: "opposition",
                SEMISEXTILE: "halvsextil", SEMISQUARE: "halvkvadrat", QUINTILE: "kvintil",
                SESQUIQUADRATE: "sesquikvadrat", BIQUINTILE: "bikvintil", QUINCUNX: "kvinkunx"}
APPLYING, SEPARATING = "applicerande", "separerande"

# --- R1 figures ------------------------------------------------------------------

FIGURE_POINTS = PLANETS + (NORTH_NODE, LILITH, CHIRON, ASC, MC, DSC, IC)
FIGURE_ORB_ARCMIN = 300            # each leg at most 5°00′
FIGURE_GROUP_ARCMIN = 60           # A: points within 1°00′ form a group
FIGURE_GROUPED_ONLY = (DSC, IC)    # B: kept only in a group with another point
# C: no pair of these points (the axes among themselves) counts when a
# leg's orb is measured (decision G2, revised).
FIGURE_NO_LEG_POINTS = (ASC, MC, DSC, IC)
STELLIUM_MIN = 3                   # of PLANETS, in one sign or one house

GRAND_CROSS, KITE, MYSTIC_RECTANGLE = "stort kors", "drake", "mystisk rektangel"
T_SQUARE, GRAND_TRINE, SMALL_GRAND_TRINE = "T-kvadrat", "stortrigon", "liten stortrigon"
YOD = "yod"
# The quincunxes of a yod: at most this, the orb of the minor aspects (R17);
# its sextile, like every other leg, at most FIGURE_ORB_ARCMIN.
FIGURE_QUINCUNX_ARCMIN = 150
# Reported in this order.
FIGURE_TYPES = (GRAND_CROSS, KITE, MYSTIC_RECTANGLE, T_SQUARE, GRAND_TRINE, SMALL_GRAND_TRINE,
                YOD)
# Figures whose third point is named: the apex.
FIGURE_APEX = (T_SQUARE, YOD)
FIGURE_DEFINITIONS = {
    T_SQUARE: "två punkter i opposition, båda i kvadrat mot en tredje (spets); tomt ben: punkten "
              "mittemot spetsen (spetsen + 180°), med grad, tecken och hus",
    GRAND_CROSS: "två oppositioner där alla fyra punkter står i kvadrat mot sina grannar",
    GRAND_TRINE: "tre punkter i trigon med varandra",
    SMALL_GRAND_TRINE: "två punkter i trigon och en tredje i sextil mot båda",
    KITE: "ett stortrigon plus en fjärde punkt i opposition mot en av dem och i sextil "
          "mot de två andra",
    MYSTIC_RECTANGLE: "två oppositioner där ändpunkterna binds samman av två sextiler och "
                      "två trigoner",
    YOD: "två punkter i sextil, båda i kvinkunx mot en tredje (spets)",
}
# The empty leg of a T-square opposite an axis lies on a cusp, so its house is given.
EMPTY_LEG_AXIS_HOUSE = {ASC: 7, MC: 4, DSC: 1, IC: 10}
# E: a figure inside a larger one of these types is not reported on its own.
FIGURE_CONTAINS = {GRAND_CROSS: (T_SQUARE,), KITE: (GRAND_TRINE, SMALL_GRAND_TRINE)}

# --- R2 asteroid contacts --------------------------------------------------------

ASTEROID_CONJUNCTION_ARCMIN = 120
ASTEROID_ASPECT_ARCMIN = 30        # sextile, square, trine and opposition
ASTEROID_TARGETS = {
    CONJUNCTION: (ASC, MC, DSC, IC) + PLANETS + (NORTH_NODE, SOUTH_NODE, LILITH, CHIRON,
                                                 FORTUNE, VERTEX),
    SEXTILE: (ASC, MC) + PLANETS + (NORTH_NODE, LILITH, CHIRON, FORTUNE, VERTEX),
    SQUARE: (ASC, MC) + PLANETS + (NORTH_NODE, LILITH, CHIRON, FORTUNE, VERTEX),
    TRINE: (ASC, MC) + PLANETS + (NORTH_NODE, LILITH, CHIRON, FORTUNE, VERTEX),
    OPPOSITION: PLANETS + (LILITH, CHIRON, FORTUNE, VERTEX),
}

# --- R3 axes and house cusps ---------------------------------------------------------

BOUNDARY_ARCMIN = 60
AXES = (ASC, MC, DSC, IC)
AXIS_CUSPS = {1: ASC, 4: IC, 7: DSC, 10: MC}     # reported once, as the axis
AXIS_EXEMPT = {ASC: (ASC, DSC), MC: (MC, IC)}    # an axis against itself and its opposite

# --- R4 nearness to the Sun ---------------------------------------------------------

SUN_PROXIMITY_PLANETS = ("Merkurius", "Venus", "Mars", "Jupiter", "Saturnus")
SUN_PROXIMITY = (("cazimi", 17), ("förbränd", 510), ("under strålarna", 1020))  # arcmin

# --- R5 speed and stations -------------------------------------------------------------

# Degrees per day, chosen so that the ratio of the speed as written (truncated
# to whole arcseconds, decision G1) reproduces astro-seek's ratios in the
# reference file to two decimals.
MEAN_SPEEDS = {
    "Merkurius": Fraction("1.383"), "Venus": Fraction("1.198"), "Mars": Fraction("0.524"),
    "Jupiter": Fraction("0.0828"), "Saturnus": Fraction("0.0335"),
    "Uranus": Fraction("0.0115"), "Neptunus": Fraction("0.0064"),
    "Pluto": Fraction("0.0038"),
}
SPEED_CLASSES = (("nära station", Fraction("0.1")), ("långsam", Fraction("0.5")))
STATION_BODIES = ("Merkurius", "Venus", "Mars", "Jupiter", "Saturnus", "Uranus",
                  "Neptunus", "Pluto", CHIRON)
STATION_SEARCH_DAYS = 400
STATION_PRECISION_HOURS = 1

# --- R6 dignity --------------------------------------------------------------------------

# Modern rulers, by sign.
RULERS = ("Mars", "Venus", "Merkurius", "Månen", "Solen", "Merkurius", "Venus",
          "Pluto", "Jupiter", "Saturnus", "Uranus", "Neptunus")
# Traditional exaltations, by planet (sign index).
EXALTATIONS = {"Solen": 0, "Månen": 1, "Merkurius": 5, "Venus": 11, "Mars": 9,
               "Jupiter": 3, "Saturnus": 6}
DOMICILE, DETRIMENT, EXALTATION, FALL = "eget tecken", "exil", "upphöjelse", "fall"

# --- R7 balance ------------------------------------------------------------------------------

ELEMENTS = ("eld", "jord", "luft", "vatten")          # Väduren, Oxen, Tvillingarna, Kräftan, ...
MODALITIES = ("kardinal", "fast", "rörlig")            # Väduren, Oxen, Tvillingarna, ...
POLARITY = {"eld": "maskulin", "luft": "maskulin", "jord": "feminin", "vatten": "feminin"}
HEMISPHERES = (("östra", (10, 11, 12, 1, 2, 3)), ("västra", (4, 5, 6, 7, 8, 9)),
               ("över horisonten", (7, 8, 9, 10, 11, 12)),
               ("under horisonten", (1, 2, 3, 4, 5, 6)))

# --- R9 ASC/MC midpoint -----------------------------------------------------------------------

MIDPOINT_ARCMIN = 90
# The factors except the large asteroids (R16), ASC and MC.
MIDPOINT_POINTS = PLANETS + (NORTH_NODE, LILITH, CHIRON, FORTUNE, VERTEX)

# --- R10 not in version 1 ---------------------------------------------------------------------

NOT_INCLUDED = ("Sol/Måne-mittpunkten",
                "kontakter mellan asteroider utöver aspekterna mellan Ceres, Pallas, Juno och "
                "Vesta (R16)", "asteroider på huskuspar")

# --- R11 sect --------------------------------------------------------------------------------

DAY_HOUSES = (7, 8, 9, 10, 11, 12)     # the Sun here: born by day
DAY_PLANETS = ("Solen", "Jupiter", "Saturnus")
NIGHT_PLANETS = ("Månen", "Venus", "Mars")
# Merkurius belongs to the day when it rises before the Sun:
# (Solen − Merkurius) mod 360 < MERCURY_DAY_BELOW.
MERCURY_DAY_BELOW = 180

# --- R12 joy, R13 house types ---------------------------------------------------------------

JOYS = {"Merkurius": 1, "Månen": 3, "Venus": 5, "Mars": 6, "Solen": 9, "Jupiter": 11,
        "Saturnus": 12}
HOUSE_TYPES = (("hörnhus", (1, 4, 7, 10)), ("följande hus", (2, 5, 8, 11)),
               ("fallande hus", (3, 6, 9, 12)))

# --- R14 aspect across a sign boundary ----------------------------------------------------

# Only aspects of a whole number of signs; the others are never flagged.
SIGN_DISTANCE = {CONJUNCTION: 0, SEMISEXTILE: 1, SEXTILE: 2, SQUARE: 3, TRINE: 4, QUINCUNX: 5,
                 OPPOSITION: 6}

# --- R15 south node ------------------------------------------------------------------------------

SOUTH_NODE_OFFSET = 180
# An aspect of angle v with the north node holds for the south node with the
# angle 180 − v: every aspect whose mirror is an aspect (not the quintile and
# the biquintile: 108° and 36° are none).
SOUTH_NODE_MIRROR = {v: 180 - v for v in (CONJUNCTION, SEMISEXTILE, SEMISQUARE, SEXTILE, SQUARE,
                                           TRINE, SESQUIQUADRATE, QUINCUNX, OPPOSITION)}

# --- R16 the large asteroids in the aspects, R17 minor aspects ---------------------------------

# Every point of the aspects in R16 and R17: the factors with DSC and IC.
ASPECT_POINTS = FACTORS + (DSC, IC)
# No two of these aspect each other (as in the aspect computation).
NO_ASPECT_POINTS = AXES
LUMINARIES = ("Solen", "Månen")
# astro-seek's orbs (core.aspects): (limit, limit when the Sun or the Moon takes part).
MAJOR_ORB_ARCMIN = {CONJUNCTION: (420, 600), SEXTILE: (240, 330), SQUARE: (420, 600),
                    TRINE: (420, 600), OPPOSITION: (420, 600)}
# The orb for the minor aspects, the same with the Sun or the Moon. Not in
# astro-seek's FAQ: derived from its lists for the reference chart, which
# include 2°28′ and leave out 2°34′ and 2°36′, also without the Sun or Moon.
MINOR_ORB_ARCMIN = 150
MINOR_ORB_SOURCE = ("härlett ur Astro-Seeks listor för referensdiagrammet: 2°28′ med, "
                    "2°34′ inte med")

# --- R18 focal points --------------------------------------------------------------------------

# A summary of what is already computed: no weights, no scores.
FOCUS_ORB_ARCMIN = 60                  # tight aspects: exact orb at most 1°00′
FOCUS_HOUSE_TYPE = "hörnhus"           # planets in these houses (R13)
# DSC and IC are written with ASC and MC: an aspect X–DSC beside X–ASC is an
# addition to the X–ASC line, by the mirror table of R15.
FOCUS_MERGED_AXES = {DSC: ASC, IC: MC}

# --- R19 houses --------------------------------------------------------------------------------

# Listed per house besides the planets ("övriga"), in point order.
HOUSE_OTHER_POINTS = (NORTH_NODE, SOUTH_NODE, LILITH, CHIRON) + tuple(BIG_ASTEROIDS) + (FORTUNE,
                                                                                       VERTEX)

# --- R20 moon phase ------------------------------------------------------------------------------

# natal.chart.PHASE_NAMES (sectors of 45° from PHASE_START) in Swedish.
MOON_PHASE_NAMES = {"New": "nymåne", "Crescent": "tilltagande skära",
                    "First Quarter": "första kvarteret", "Gibbous": "tilltagande gibbös måne",
                    "Full": "fullmåne", "Disseminating": "spridande fas",
                    "Last Quarter": "sista kvarteret", "Balsamic": "balsamisk fas"}
MOON_PHASE_BLOCKS = ("Solen", "Månen")

# --- R21 morning or evening star -----------------------------------------------------------------

STAR_PLANETS = ("Merkurius", "Venus")
MORNING_STAR, EVENING_STAR = "morgonstjärna", "aftonstjärna"
WITH_THE_SUN = "i konjunktion med Solen"

# --- R22 degree 0 or 29 --------------------------------------------------------------------------

EDGE_DEGREES = (0, 29)
EDGE_POINTS = PLANETS + (NORTH_NODE, SOUTH_NODE, LILITH, CHIRON, ASC, MC)

# --- R23 fixed stars -----------------------------------------------------------------------------

# (name, designation in sefstars.txt), in this order. The star is looked up by
# its designation: the catalogue lists several names for some stars.
FIXED_STARS = (
    ("Algol", ",bePer"), ("Alcyone", ",etTau"), ("Aldebaran", ",alTau"), ("Capella", ",alAur"),
    ("Sirius", ",alCMa"), ("Procyon", ",alCMi"), ("Regulus", ",alLeo"), ("Alkaid", ",etUMa"),
    ("Algorab", ",deCrv"), ("Spica", ",alVir"), ("Arcturus", ",alBoo"), ("Alphecca", ",alCrB"),
    ("Antares", ",alSco"), ("Vega", ",alLyr"), ("Deneb Algedi", ",deCap"), ("Fomalhaut", ",alPsA"),
)
# Conjunction only, on longitude only (no latitude, declination, parallel or
# paran); the limit is inclusive.
FIXED_STAR_ORB_ARCMIN = 60
FIXED_STAR_TARGETS = ASTEROID_TARGETS[CONJUNCTION]

# --- asteroid status, as written in the appendix -------------------------------------------------

STATUS_NAMES = {
    "ok": "ok", "file missing": "fil saknas", "not computed": "inte beräknad",
    "out of range": "filen täcker inte 1900–2099", "wrong file": "fel efemeridfil",
    "error": "kunde inte beräknas",
}
