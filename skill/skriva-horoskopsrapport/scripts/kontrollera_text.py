"""Kontrollerar en horoskopstext mot faktaarket och mot stilreglerna.

    python kontrollera_text.py <faktaark.md> <text.md> --sprak sv|en

Fristående: bara standardbiblioteket och kontrollera_faktaark.py i samma
mapp. Skriptet läser filerna och skriver fynden på standard ut; det använder
inget nätverk, kör ingen kod ur indata och skriver inget till disk.

Kontrollen följer mönster och förstår inte texten: se README.md för vad den
missar och när den ger utslag på korrekt text.
"""
import os
import re
import sys
from bisect import bisect_right
from typing import Dict, FrozenSet, Iterable, List, NamedTuple, Optional, Sequence, Set, Tuple

sys.dont_write_bytecode = True          # importen nedan ska inte skriva __pycache__
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kontrollera_faktaark import (  # noqa: E402
    FEL, GRANSKA, TECKEN, Anvandningsfel, Fynd, avmarkera, avsnittsrader, kontrollera_faktaark,
    las_rader, skriv_fynd, underavsnitt, utf8_ut, visa)

MAX_ORD_PLACERING = 4        # ord mellan faktor och tecken, hus eller gradtal
MAX_ORD_RORELSE = 3          # ord mellan faktor och "retrograd"
MAX_ORD_EFTER_I = 3          # ord mellan "i" och tecknet eller huset

# --- faktaarket som data --------------------------------------------------------------------

ASPEKTER = ("konjunktion", "opposition", "kvadrat", "trigon", "sextil", "halvsextil",
            "halvkvadrat", "kvintil", "sesquikvadrat", "bikvintil", "kvinkunx")
_ASPEKTRAD = re.compile(r"(.+?)(?: \(MPC (\d+)\))? (" + "|".join(ASPEKTER)
                        + r") (.+?)(?: \(MPC (\d+)\))?, orb (\d+)°(\d\d)′")
_TILLAGG = re.compile(r"; alltså (\S+) (" + "|".join(ASPEKTER) + r") (\S+) \(R(?:15|18)\)")
_GRAD = r"(\d+)°(\d\d)′"
_POSITION = re.compile(_GRAD + " (" + "|".join(TECKEN) + r")(?:, hus (\d+))?")
# Axlarna är kusparna 1, 4, 7 och 10 (R3); faktaarket skriver inget hus för dem.
AXELHUS = {"ASC": 1, "IC": 4, "DSC": 7, "MC": 10}
GRUNDFAKTORER = ("Solen", "Månen", "Merkurius", "Venus", "Mars", "Jupiter", "Saturnus", "Uranus",
                 "Neptunus", "Pluto", "Nordnoden", "Sydnoden", "Lilith", "Chiron", "Ceres",
                 "Pallas", "Juno", "Vesta", "Lyckopunkten", "Vertex", "ASC", "DSC", "MC", "IC")

Grad = Tuple[int, int]


class Fakta:
    """Det faktaarket säger om faktorerna och om asteroiderna i bilagan."""

    def __init__(self, rader: Sequence[str]):
        self.tecken: Dict[str, str] = {}
        self.hus: Dict[str, int] = dict(AXELHUS)
        self.retrograd: Dict[str, bool] = {}
        self.position: Dict[str, str] = {}
        self.aspekter: Dict[FrozenSet[str], Set[str]] = {}
        self.egna_grader: Dict[str, Set[Grad]] = {}
        self.alla_grader: Set[Grad] = set()
        # Tal som bara gäller för det de hör till: R21, R20 och R19.
        self.solavstand: Dict[str, Set[Grad]] = {}
        self.manfas: Set[Grad] = set()
        self.husstorlek: Dict[str, Set[Grad]] = {}
        self.asteroider: List[str] = []
        self._las_block(rader)
        self._las_bilaga(rader)
        self._las_aspekter(rader)
        for namn, i, j in underavsnitt(rader, 3):
            for rad in rader[i:j]:
                if namn == "Figurer":      # benens orbar
                    self.alla_grader.update(_grader(_GRAD, rad))
                self.alla_grader.update(_grader(_POSITION, rad))
                m = re.match(r"- Hus (\d+) \(kusp [^,]+, " + _GRAD + r"\)", rad)
                if namn == "Hus" and m:
                    self.husstorlek[m[1]] = {(int(m[2]), int(m[3]))}

    def _placera(self, namn: str, m: "re.Match[str]", hus: Optional[str] = None) -> None:
        self.tecken[namn] = m[3]
        self.position[namn] = f"{m[1]}°{m[2]}′ {m[3]}"
        if hus or m[4]:
            self.hus[namn] = int(hus or m[4])
        self._grad(int(m[1]), int(m[2]), namn)

    def _grad(self, d: int, minut: int, *namn: str) -> None:
        self.alla_grader.add((d, minut))
        for n in namn:
            self.egna_grader.setdefault(n, set()).add((d, minut))

    def _las_block(self, rader: Sequence[str]) -> None:
        for namn, i, j in underavsnitt(rader, 4):
            foljare = {"ASC": ("DSC",), "MC": ("IC",), "Nordnoden": ("Sydnoden",)}.get(namn, ())
            for rad in rader[i:j]:
                falt, _, varde = rad[2:].partition(": ")
                if not rad.startswith("- "):
                    continue
                m = _POSITION.match(varde)
                if m and (falt == "Position" or falt in foljare):
                    self._placera(namn if falt == "Position" else falt, m)
                elif falt == "Morgon- eller aftonstjärna":
                    self.solavstand[namn] = _grader(_GRAD, varde)
                elif falt == "Månfas":
                    self.manfas |= _grader(_GRAD, varde)
                elif falt == "Rörelse":
                    for n in (namn,) + (foljare if namn == "Nordnoden" else ()):
                        self.retrograd[n] = varde.startswith("retrograd")

    def _las_bilaga(self, rader: Sequence[str]) -> None:
        for rubrik, i, j in underavsnitt(rader, 6):
            for rad in rader[i:j]:
                if not rad.startswith("| "):
                    continue
                celler = [c.strip() for c in re.split(r"(?<!\\)\|", rad)[1:-1]]
                if not rubrik.startswith("Asteroider"):       # position och longitud
                    self.alla_grader.update(_grader(_GRAD, rad))
                elif len(celler) == 8 and (m := _POSITION.fullmatch(celler[4])):
                    self.alla_grader.add((int(m[1]), int(m[2])))
                    namn = avmarkera(celler[2])
                    if namn in GRUNDFAKTORER or namn in self.tecken:
                        continue          # "Lilith" i texten är punkten, inte asteroiden
                    self.asteroider.append(namn)
                    self._placera(namn, m, celler[5])
                    self.retrograd[namn] = celler[6] == "R"

    def _las_aspekter(self, rader: Sequence[str]) -> None:
        for nummer in (3, 4, 5):
            start, slut = avsnittsrader(rader, nummer)
            for rad in rader[start:slut]:
                m = _ASPEKTRAD.match(rad[4:]) if rad.startswith("  - ") else None
                if not m:
                    continue
                a, b = _asteroidnamn(m[1], m[2]), _asteroidnamn(m[4], m[5])
                self._aspekt(a, m[3], b)
                self._grad(int(m[6]), int(m[7]), a, b)
                for t in _TILLAGG.finditer(rad):
                    self._aspekt(t[1], t[2], t[3])
                    self._grad(int(m[6]), int(m[7]), t[1], t[3])

    def _aspekt(self, a: str, aspekt: str, b: str) -> None:
        self.aspekter.setdefault(frozenset((a, b)), set()).add(aspekt)

    def aspekter_mellan(self, a: str, b: str) -> Set[str]:
        return self.aspekter.get(frozenset((a, b)), set())


def _grader(monster, rad: str) -> Set[Grad]:
    return {(int(m[1]), int(m[2])) for m in re.finditer(monster, rad)}


def _asteroidnamn(namn: str, nummer: Optional[str]) -> str:
    """Asteroiden Lilith (MPC 1181) får inte blandas ihop med punkten Lilith."""
    namn = avmarkera(namn)
    if nummer and int(nummer) > 4 and namn in GRUNDFAKTORER:
        return f"{namn} (MPC {nummer})"
    return namn


# --- namnen i texten ------------------------------------------------------------------------

_AP = "['’]"
_G_SV = f"(?:s|{_AP}s?)?"
_G_EN = f"(?:{_AP}s?)?"
# Axlarna heter likadant i båda språken när de förkortas.
_FORKORTADE = {"ASC": "(?:ASC|Asc|AC)", "DSC": "(?:DSC|Dsc|DC)", "MC": "MC", "IC": "IC"}

FAKTORNAMN = {
    "sv": {
        "Solen": "[Ss]olen", "Månen": "[Mm]ånen", "Merkurius": "Merkurius", "Venus": "Venus",
        "Mars": "Mars", "Jupiter": "Jupiter", "Saturnus": "Saturnus", "Uranus": "Uranus",
        "Neptunus": "Neptunus", "Pluto": "Pluto",
        "Nordnoden": "(?i:(?:månens )?(?:norra (?:mån)?nod(?:en)?|nordnod(?:en)?))",
        "Sydnoden": "(?i:(?:månens )?(?:södra (?:mån)?nod(?:en)?|sydnod(?:en)?))",
        "Lilith": "(?:(?i:svarta månen) )?Lilith|(?i:svarta månen)", "Chiron": "[CK]h?iron",
        "Ceres": "Ceres", "Pallas": "Pallas(?: Athena| Athene)?", "Juno": "Juno", "Vesta": "Vesta",
        "Lyckopunkten": "(?i:lyckopunkten)|Pars Fortunae", "Vertex": "[Vv]ertex",
        "ASC": "(?i:ascendent(?:en)?)", "DSC": "(?i:descendent(?:en)?)",
        "MC": "(?i:medium coeli|himmelsmitt(?:en)?)", "IC": "(?i:imum coeli)",
    },
    "en": {
        "Solen": "[Ss]un", "Månen": "[Mm]oon", "Merkurius": "Mercury", "Venus": "Venus",
        "Mars": "Mars", "Jupiter": "Jupiter", "Saturnus": "Saturn", "Uranus": "Uranus",
        "Neptunus": "Neptune", "Pluto": "Pluto",
        "Nordnoden": "(?i:(?:moon['’]s )?north(?:ern)? (?:lunar )?node(?: of the moon)?)",
        "Sydnoden": "(?i:(?:moon['’]s )?south(?:ern)? (?:lunar )?node(?: of the moon)?)",
        "Lilith": "(?:(?i:black moon) )?Lilith|(?i:black moon)", "Chiron": "Chiron",
        "Ceres": "Ceres", "Pallas": "Pallas(?: Athena| Athene)?", "Juno": "Juno", "Vesta": "Vesta",
        "Lyckopunkten": "(?i:(?:part|lot) of fortune)|Pars Fortunae", "Vertex": "[Vv]ertex",
        "ASC": "(?i:ascendant)", "DSC": "(?i:descendant)",
        "MC": "(?i:midheaven|medium coeli)", "IC": "(?i:imum coeli)",
    },
}
# "Månens noder" är varken Månen eller en av noderna.
INTE_FAKTOR = {"sv": "(?i:månens nod(?:er(?:na)?|axel)s?)",
               "en": "(?i:moon['’]s nod(?:es|al axis)|nodes of the moon)"}
# Gemen form: kan vara den vardagliga betydelsen, ger aldrig FEL.
VARDAGLIGA = re.compile("[a-zåäö]")
VARDAGLIGA_FAKTORER = ("Solen", "Månen", "Vertex")
# Asteroidnamn som också är vanliga ord eller namn: ger aldrig FEL.
VARDAGLIGA_ASTEROIDER = frozenset((
    "Academia", "Amor", "Angel", "Ate", "Banks", "Bella", "Boda", "Bounty", "Child", "Diana",
    "Echo", "Enterprise", "Flora", "Fortuna", "Gold", "Groom", "Industria", "Irene", "Iris",
    "Karma", "Lust", "Michel", "Opportunity", "Silver", "Talent", "Union", "Valentine",
    "Victoria", "Virginia"))

TECKENNAMN = {
    "sv": dict(zip(TECKEN, TECKEN)),
    "en": dict(zip(TECKEN, ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
                            "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"))),
}

_BOJ = "(?:en|er|erna)?s?"
ASPEKTNAMN = {
    "sv": {
        "konjunktion": "konjunktion" + _BOJ, "opposition": "opposition" + _BOJ,
        "kvadrat": "kvadrat" + _BOJ, "trigon": "trigon" + _BOJ, "sextil": "sextil" + _BOJ,
        "halvsextil": "(?:halv|semi)-?sextil" + _BOJ,
        "halvkvadrat": "(?:halv|semi)-?kvadrat" + _BOJ, "kvintil": "kvintil" + _BOJ,
        "sesquikvadrat": "(?:sesqui|seskvi)-?kvadrat" + _BOJ, "bikvintil": "bi-?kvintil" + _BOJ,
        "kvinkunx": "kvinkunx" + _BOJ,
    },
    "en": {
        "konjunktion": "conjunct(?:ions?)?",
        "opposition": "oppositions?|oppos(?:es|ed|ing)|opposite",
        "kvadrat": "squar(?:es?|ed|ing)", "trigon": "trin(?:es?|ed|ing)", "sextil": "sextiles?",
        "halvsextil": "semi-?sextiles?", "halvkvadrat": "semi-?squares?", "kvintil": "quintiles?",
        "sesquikvadrat": "sesqui-?(?:quadrates?|squares?)", "bikvintil": "bi-?quintiles?",
        "kvinkunx": "quincunx(?:es)?|inconjuncts?",
    },
}
# Figurnamn som innehåller ett aspektord ("grand trine").
_FIGUR = {"sv": r"(?i:\b(?:stora?|små|liten|lilla) )$", "en": r"(?i:\b(?:grand|small|minor) )$"}

_ORDNING = {
    "sv": ("första", "andra", "tredje", "fjärde", "femte", "sjätte", "sjunde", "åttonde",
           "nionde", "tionde", "elfte", "tolfte"),
    "en": ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth",
           "tenth", "eleventh", "twelfth"),
}
_GRUNDTAL = {
    "sv": ("ett", "två", "tre", "fyra", "fem", "sex", "sju", "åtta", "nio", "tio", "elva", "tolv"),
    "en": ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
           "eleven", "twelve"),
}
_HUSMONSTER = {
    "sv": re.compile(r"(?i)(?<![\w-])(?:(?:(" + "|".join(_ORDNING["sv"])
                     + r")|(\d+):?[ea]) hus(?:et)?s?|hus (?:(\d+)|(" + "|".join(_GRUNDTAL["sv"])
                     + r")))(?![\w-])"),
    "en": re.compile(r"(?i)(?<![\w-])(?:(?:(" + "|".join(_ORDNING["en"])
                     + r")|(\d+)(?:st|nd|rd|th))[ -]house|house (?:(\d+)|("
                     + "|".join(_GRUNDTAL["en"]) + r")))(?![\w-])"),
}

_ORD = re.compile(r"\d+(?:[.,]\d+)?\s?°(?:\s?\d+\s?[′'’])?(?:\s?\d+\s?[″\"”])?"
                  r"|[^\W_]+(?:[-:'’\u2011][^\W_]+)*")
_GRADTAL = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s?°(?:\s?(\d{1,2})\s?[′'’])?")
_GRADER_MED_ORD = re.compile(r"\b\d+ (?:grad(?:er)?|degrees?)\b")
_RETROGRAD = re.compile(r"(?i)(?<![\w-])retrograd[aet]?(?![\w-])")

I_ORD = {"i", "in"}
OCH_ORD = {"och", "and", "samt"}
NEKANDE = {"inte", "ej", "icke", "aldrig", "varken", "not", "never", "neither", "isn't", "isn’t"}
# En allmän eller tänkt utsaga: placeringen gäller inte säkert det här horoskopet.
# "Om" räknas bara först i meningen; annars är det oftast en preposition.
ALLMAN = {
    "sv": re.compile(r"(?i)^[\s*_\"”'’(]*om\b|\b(?:traditionellt|anses|räknas|brukar|trivs|generellt|"
                     r"i\s+allmänhet|hade|skulle)\b"),
    "en": re.compile(r"(?i)\b(?:traditionally|(?:is|are)\s+(?:considered|regarded)|tends?\s+to|"
                     r"generally|would|if|had)\b"),
}
# Aspekternas vinklar, i hela grader.
ASPEKTVINKLAR = (0, 30, 45, 60, 72, 90, 120, 135, 144, 150, 180)
_MANFAS = re.compile(r"(?i)\b(?:månfas|nymån|fullmån)\w*|\b(?:moon|lunar)\s+phase|"
                     r"\b(?:new|full)\s+moon\b")
_FRAN = re.compile(r"(?i)\s*(?:bort\s+|away\s+)?(?:från|ifrån|mellan|from|apart|between)\b")
_SOLAVSTAND = re.compile(r"(?i)\s*(?:(?:bort|away)\s+)?(?:öster\s+om|väster\s+om|från|ifrån|east\s+of|"
                         r"west\s+of|from)\s+(?:the\s+)?(?:solen|sun)\b")
# Ord som gör att det inte är faktorn själv som står i tecknet eller huset.
ANNAT_LED = {"med", "mot", "till", "från", "mellan", "with", "to", "from", "between", "against"}
_HARSKAR = re.compile(r"(?i)\b(?:härsk|styr|disposit|rul(?:e|ing))")
_HARSKARE_EFTER = re.compile(r"(?i)\s*(?:\w+ )?(?:härskar|dispositor|ruler)")
_HARSKARE_FORE = re.compile(r"(?i)\b(?:härskare\w*|dispositor\w*|rulers?)\s+"
                            r"(?:till|över|för|av|of)\s+(?:the\s+|your\s+|din\s+)?$")
_KUSP_ELLER_HUS = re.compile(r"(?i)\b(?:(?:hus)?kusp|cusp|hus|house)")
_SAMORDNAT = re.compile(r"(?i)[\s*_]*(?:,|/|&|(?:,\s*)?\b(?:och|and|samt)\b)[\s*_]*"
                        r"(?:(?:mot|till|med|to|with)\s+)?(?:the\s+)?[*_]*")
_BRYTER = re.compile(r"(?i)[\s*_]*(?:[,;:.(]|\b(?:och|men|samt|and|but|while|medan)\b)")


class Omnamnande(NamedTuple):
    """En faktor, ett tecken, ett hus eller en aspekt i en mening."""
    namn: str
    start: int
    slut: int
    saker: bool = True          # False: kan betyda något annat, ger högst GRANSKA


class Sprak:
    """Mönstren för ett språk, med faktaarkets asteroidnamn."""

    def __init__(self, sprak: str, fakta: Fakta):
        self.sprak = sprak
        genitiv = _G_SV if sprak == "sv" else _G_EN
        delar = [("", INTE_FAKTOR[sprak])]
        for namn, monster in FAKTORNAMN[sprak].items():
            delar.append((namn, f"(?:{monster}){genitiv}"))
            if namn in _FORKORTADE:
                delar.append((namn, f"{_FORKORTADE[namn]}(?::s|{_AP}s)?"))
        upptagna = {n for n in GRUNDFAKTORER} | {"Moon", "Sun"}
        for namn in sorted(set(fakta.asteroider) - upptagna, key=lambda n: (-len(n), n)):
            delar.append((namn, re.escape(namn) + genitiv))
        self._namn = [n for n, _ in delar]
        self._faktor = re.compile(r"(?<![\w-])(?:"
                                  + "|".join(f"(?P<f{i}>{m})" for i, (_, m) in enumerate(delar))
                                  + r")(?![\w-])")
        self._tecken = {t: re.compile(rf"(?<![\w-]){n}{genitiv}(?![\w-])")
                        for t, n in TECKENNAMN[sprak].items()}
        self._aspekt = {a: re.compile(rf"(?i)(?<![\w-])(?:{m})(?![\w-])")
                        for a, m in ASPEKTNAMN[sprak].items()}

    def faktorer(self, text: str) -> List[Omnamnande]:
        funna = []
        for m in self._faktor.finditer(text):
            namn = self._namn[int(m.lastgroup[1:])]
            if not namn:
                continue
            vardaglig = (namn in VARDAGLIGA_FAKTORER and VARDAGLIGA.match(m[0])
                         or namn in VARDAGLIGA_ASTEROIDER)
            funna.append(Omnamnande(namn, m.start(), m.end(), not vardaglig))
        return funna

    def tecken(self, text: str) -> List[Omnamnande]:
        return sorted((Omnamnande(t, m.start(), m.end()) for t, monster in self._tecken.items()
                       for m in monster.finditer(text)), key=lambda o: o.start)

    def aspekter(self, text: str) -> List[Omnamnande]:
        return sorted((Omnamnande(a, m.start(), m.end(), m[0].lower() != "opposite")
                       for a, monster in self._aspekt.items() for m in monster.finditer(text)
                       if not re.search(_FIGUR[self.sprak], text[:m.start()])),
                      key=lambda o: o.start)

    def hus(self, text: str) -> List[Omnamnande]:
        funna = []
        for m in _HUSMONSTER[self.sprak].finditer(text):
            if m[1]:
                nummer = _ORDNING[self.sprak].index(m[1].lower()) + 1
            elif m[4]:
                nummer = _GRUNDTAL[self.sprak].index(m[4].lower()) + 1
            else:
                nummer = int(m[2] or m[3])
            funna.append(Omnamnande(str(nummer), m.start(), m.end()))
        return funna


# --- meningar ---------------------------------------------------------------------------------

_FORKORTNINGAR = re.compile(r"(?i)(?:\b(?:t\.ex|bl\.a|d\.v\.s|dvs|s\.k|f\.d|ca|kl|"
                            r"e\.g|i\.e|vs|dr|mr|mrs|ms|st)|\b[a-z])\.$")
_MENINGSSLUT = re.compile(r"[.!?…][\"”’')*_]*\s+(?=[\"“”'‘(*_]*[A-ZÅÄÖ0-9])")


class Stycke:
    """Sammanhängande rader som en text, med radnumret för varje plats."""

    def __init__(self, rader: Sequence[Tuple[int, str]]):
        self.text = "\n".join(r for _, r in rader)
        self._nummer = [n for n, _ in rader]
        self._starter = [0]
        for _, r in rader[:-1]:
            self._starter.append(self._starter[-1] + len(r) + 1)

    def rad(self, plats: int) -> int:
        return self._nummer[bisect_right(self._starter, plats) - 1]

    def meningar(self) -> Iterable[Tuple[int, str]]:
        """(plats i stycket, mening)."""
        start = 0
        for m in _MENINGSSLUT.finditer(self.text):
            if _FORKORTNINGAR.search(self.text[start:m.start() + 1]):
                continue
            yield start, self.text[start:m.end()]
            start = m.end()
        yield start, self.text[start:]


def stycken(rader: Sequence[str]) -> List[Stycke]:
    """Stycken skilda av tomma rader; en rubrik, listrad eller tabellrad för sig."""
    funna: List[Stycke] = []
    oppet: List[Tuple[int, str]] = []
    for n, rad in enumerate(list(rader) + [""], 1):
        egen = re.match(r"\s*(?:#|\||[-*] |\d{1,2}\. )", rad)
        if (egen or not rad.strip()) and oppet:
            funna.append(Stycke(oppet))
            oppet = []
        if egen and rad.lstrip().startswith(("#", "|")):
            funna.append(Stycke([(n, rad)]))
        elif rad.strip():
            oppet.append((n, rad))
    return funna


# --- del A: fakta --------------------------------------------------------------------------------

class Mening:
    def __init__(self, text: str, sprak: Sprak, fakta: Fakta):
        self.text, self.fakta = text, fakta
        self.allman = bool(ALLMAN[sprak.sprak].search(text))
        self.ord = [(m.start(), m.end()) for m in _ORD.finditer(text)]
        self.faktorer = sprak.faktorer(text)
        self.tecken = sprak.tecken(text)
        self.hus = sprak.hus(text)
        self.aspekter = sprak.aspekter(text)
        self.fynd: List[Tuple[int, str, str, str]] = []

    def _lagg(self, plats: int, saker: bool, kategori: str, text: str) -> None:
        self.fynd.append((plats, FEL if saker else GRANSKA, kategori, text))

    def _mellan(self, a: int, b: int) -> List[Tuple[int, int]]:
        """Orden som ligger helt mellan två platser."""
        return [(s, e) for s, e in self.ord if s >= a and e <= b]

    def _ordlista(self, a: int, b: int) -> List[str]:
        return [self.text[s:e].lower() for s, e in self._mellan(a, b)]

    def _fore(self, plats: int) -> Optional[Omnamnande]:
        return next((f for f in reversed(self.faktorer) if f.slut <= plats), None)

    def _samordnade(self, f: Omnamnande, steg: int) -> List[Omnamnande]:
        """Faktorerna i samma uppräkning ("Solen, Månen och Mars"), bakåt (-1)
        eller framåt (1) från f."""
        funna, i = [], self.faktorer.index(f)
        while 0 <= i + steg < len(self.faktorer):
            a, b = sorted((self.faktorer[i], self.faktorer[i + steg]), key=lambda o: o.start)
            if not _SAMORDNAT.fullmatch(self.text[a.slut:b.start]):
                break
            i += steg
            funna.append(self.faktorer[i])
        return funna

    def kontrollera(self) -> List[Tuple[int, str, str, str]]:
        for t in self.tecken:
            self._placering(t, "tecken", self.fakta.tecken, "i {}")
        for h in self.hus:
            self._placering(h, "hus", {n: str(v) for n, v in self.fakta.hus.items()}, "i hus {}")
        for a in self.aspekter:
            self._aspekt(a)
        for m in _RETROGRAD.finditer(self.text):
            self._rorelse(m.start(), m.end())
        self._gradtal()
        return self.fynd

    # tecken och hus

    def _placering(self, mal: Omnamnande, kategori: str, ratt: Dict[str, str], form: str) -> None:
        f = self._fore(mal.start)
        if f is None:
            return
        emellan = self._ordlista(f.slut, mal.start)
        if len(emellan) > MAX_ORD_PLACERING:
            return
        mellantext = self.text[f.slut:mal.start]
        harskar = bool(_HARSKAR.search(mellantext))
        if not harskar and not self._star_i(f.slut, mal.start):
            return
        fel = ratt.get(f.namn) != mal.namn
        saker = (f.saker and not self.allman and not harskar and not NEKANDE & set(emellan)
                 and not ANNAT_LED & set(emellan)
                 and not any(f.slut <= a.start < mal.start for a in self.aspekter)
                 and not _HARSKARE_EFTER.match(self.text, mal.slut)
                 and not _HARSKARE_FORE.search(self.text[:f.start])
                 and not self._hor_bakat(f, mal, ratt) and not self._hor_framat(mal, ratt))
        bakat = self._samordnade(f, -1)
        if fel and harskar:
            self._lagg(mal.start, False, kategori, f"{f.namn} och {form.format(mal.namn)[2:]}: "
                       "härskarskap kontrolleras inte, jämför med raden Härskar över")
        elif fel:
            self._lagg(mal.start, saker and not bakat, kategori,
                       f"{f.namn} {form.format(mal.namn)}; i faktaarket: "
                       + (form.format(ratt[f.namn]) if f.namn in ratt else "uppgift saknas"))
        for g in bakat:
            if not harskar and ratt.get(g.namn) != mal.namn:
                self._lagg(mal.start, False, kategori,
                           f"{g.namn} {form.format(mal.namn)}, om uppräkningen hör ihop; i "
                           "faktaarket: " + (form.format(ratt[g.namn]) if g.namn in ratt
                                             else "uppgift saknas"))

    def _star_i(self, a: int, b: int) -> bool:
        """True när "i" leder till målet: ett gradtal närmast före, eller "i" med
        högst några ord efter, där andra placeringar ("i Vågen och …") inte räknas."""
        ord_ = self._mellan(a, b)
        if ord_ and "°" in self.text[slice(*ord_[-1])]:
            return True
        efter = 0
        for s, e in reversed(ord_):
            w = self.text[s:e].lower()
            if w in I_ORD:
                return efter <= MAX_ORD_EFTER_I
            if w not in OCH_ORD and not any(o.start <= s < o.slut for o in self.tecken + self.hus):
                efter += 1
        return False

    def _hor_bakat(self, f: Omnamnande, mal: Omnamnande, ratt: Dict[str, str]) -> bool:
        """"Månen, i kvadrat mot Solen, står i Vågen": f hör till ett aspektord, och
        en faktor före aspektordet stämmer."""
        return any(g.slut <= a.start and a.slut <= f.start and ratt.get(g.namn) == mal.namn
                   for a in self.aspekter for g in self.faktorer)

    def _hor_framat(self, mal: Omnamnande, ratt: Dict[str, str]) -> bool:
        """"… i Stenbocken står Solen": en faktor efter målet som stämmer."""
        for f in self.faktorer:
            if f.start >= mal.slut:
                mellantext = self.text[mal.slut:f.start]
                return (not re.search(r"(?i)[,;:.()]|\b(?:och|and|men|but|samt)\b", mellantext)
                        and len(self._mellan(mal.slut, f.start)) <= MAX_ORD_PLACERING
                        and ratt.get(f.namn) == mal.namn)
        return False

    # aspekter

    def _aspekt(self, a: Omnamnande) -> None:
        efter = [f for f in self.faktorer if f.start >= a.slut]
        m = re.compile(r"(?i)[\s*_]*(?:mellan|between|av|of)\b").match(self.text, a.slut)
        if m and len(efter) >= 2 and efter[1] in self._samordnade(efter[0], 1):
            x, y, osaker = efter[0], efter[1], False
            fler_x, fler_y = [], []
        elif m and re.search(r"(?i)mellan|between", m[0]):
            return
        else:
            vanster = self._fore(a.start)
            if vanster is None or not efter:
                return
            x, y = vanster, efter[0]
            osaker = bool(_BRYTER.match(self.text, a.slut)
                          or any(a.slut <= b.start < y.start for b in self.aspekter))
            # "X och Y i kvadrat mot Z och W": uppräkningarna runt aspektordet.
            fler_y = [f for f in self._samordnade(y, 1) if self._utan_egen_aspekt(f)]
            tidigare = [b for b in self.aspekter if b.start < x.start]
            fler_x = [] if tidigare else self._samordnade(x, -1)
        if x.namn == y.namn:
            return
        fakta = self.fakta
        if a.namn not in fakta.aspekter_mellan(x.namn, y.namn):
            mening_ord = set(self._ordlista(min(x.start, a.start), y.start))
            annan = [f for f in self.faktorer if f.slut <= a.start and f.namn != y.namn
                     and a.namn in fakta.aspekter_mellan(f.namn, y.namn)]
            saker = (a.saker and x.saker and y.saker and not osaker and not annan
                     and not NEKANDE & mening_ord
                     and not _HARSKARE_EFTER.match(self.text, x.slut)
                     and not _HARSKARE_EFTER.match(self.text, y.slut))
            text = self._aspekttext(x.namn, a.namn, y.namn)
            if annan:
                text += f"; {annan[0].namn} {a.namn} {y.namn} finns"
            self._lagg(a.start, saker, "aspekt", text)
        for f, g in [(x, f) for f in fler_y] + [(f, y) for f in fler_x]:
            if f.namn != g.namn and a.namn not in fakta.aspekter_mellan(f.namn, g.namn):
                self._lagg(a.start, False, "aspekt",
                           self._aspekttext(f.namn, a.namn, g.namn) + ", om uppräkningen hör ihop")

    def _utan_egen_aspekt(self, f: Omnamnande) -> bool:
        """False när f är vänsterled till ett senare aspektord."""
        return not any(b.start >= f.slut and self._fore(b.start) == f for b in self.aspekter)

    def _aspekttext(self, x: str, aspekt: str, y: str) -> str:
        finns = sorted(self.fakta.aspekter_mellan(x, y))
        return (f"{x} {aspekt} {y}; i faktaarket: "
                + (" och ".join(finns) if finns else "ingen aspekt mellan dem"))

    # rörelse

    def _rorelse(self, start: int, slut: int) -> None:
        nara = []
        for f in self.faktorer:
            if f.namn not in self.fakta.retrograd:
                continue
            a, b = (f.slut, start) if f.slut <= start else (slut, f.start)
            avstand = len(self._mellan(a, b))
            if avstand <= MAX_ORD_RORELSE:
                nara.append((avstand, f))
        if not nara:
            return
        minst = min(d for d, _ in nara)
        narmast = [f for d, f in nara if d == minst]
        # "den retrograda Venus": bestämningen hör till namnet direkt efter.
        direkt = next((f for d, f in nara if d == 0 and f.start >= slut), None)
        if direkt:
            narmast = [direkt]
        elif any(self.fakta.retrograd[f.namn] for f in narmast):
            narmast = [g for f in narmast if self.fakta.retrograd[f.namn] and f.slut <= start
                       for g in self._samordnade(f, -1) if g.namn in self.fakta.retrograd]
            direkt = None
        bara_direkta = direkt is not None or not any(self.fakta.retrograd[f.namn] for _, f in nara)
        for f in narmast:
            if not self.fakta.retrograd[f.namn]:
                a, b = min(f.start, start), max(f.slut, slut)
                saker = f.saker and bara_direkta and not NEKANDE & set(self._ordlista(a, b))
                self._lagg(start, saker, "rörelse",
                           f"{f.namn} retrograd; i faktaarket: direkt")

    # gradtal

    def _gradtal(self) -> None:
        for m in _GRADER_MED_ORD.finditer(self.text):
            self._lagg(m.start(), False, "gradtal", f"{visa(m[0])}: jämför med faktaarket")
        for m in _GRADTAL.finditer(self.text):
            finns = _finns(m, self.fakta.alla_grader)
            f = self._fore(m.start())
            if f and f.saker and f.namn in self.fakta.tecken:
                mellantext = self.text[f.slut:m.start()]
                if (len(self._mellan(f.slut, m.start())) > MAX_ORD_PLACERING
                        or _KUSP_ELLER_HUS.search(mellantext) or _HARSKAR.search(mellantext)):
                    f = None
            else:
                f = None
            eget = self._eget_tal(m, f)
            if eget:
                self._lagg(m.start(), eget[0], "gradtal", f"{visa(m[0])} {eget[1]}")
            elif not finns:
                self._lagg(m.start(), True, "gradtal",
                           f"{visa(m[0])} finns inte i faktaarket som position, orb, kusp eller "
                           "grad i tecknet" + self._ratt_position(f))
            elif f and not _finns(m, self.fakta.egna_grader[f.namn]):
                andra = any(_finns(m, self.fakta.egna_grader.get(g.namn, set()))
                            for g in self.faktorer)
                self._lagg(m.start(), not andra, "gradtal",
                           f"{visa(m[0])} hör inte till {f.namn} i faktaarket"
                           + self._ratt_position(f))
            else:
                self._lagg(m.start(), False, "gradtal",
                           f"{visa(m[0])} finns i faktaarket; kontrollera att det är rätt värde")

    def _eget_tal(self, m: "re.Match[str]", f: Optional[Omnamnande]) -> Optional[Tuple[bool, str]]:
        """(är det FEL, beskrivning) för ett tal som faktaarket ger för en viss faktor,
        ett visst hus eller en aspekttyp; None när talet inte är ett sådant."""
        fakta, start, slut = self.fakta, m.start(), m.end()
        if any(not self.text[slut:t.start].strip(" \n*_") for t in self.tecken if t.start >= slut):
            return None                     # "18°53′ Stenbocken" är en position

        # Avståndet till Solen: planeten, inte Solen, är den som talet hör till.
        planet = f
        if f and f.namn == "Solen":
            andra = [g for g in self.faktorer if g.namn != "Solen"]
            planet = next((g for g in reversed(andra) if g.slut <= f.start),
                          next((g for g in andra if g.start >= slut), None))
        elif f is None:
            planet = next((g for g in self.faktorer if g.namn in fakta.solavstand), None)
        if planet and planet.namn in fakta.solavstand:
            if _finns(m, fakta.solavstand[planet.namn]):
                return False, f"är avståndet till Solen för {planet.namn} (R21)"
            if _SOLAVSTAND.match(self.text, slut):
                ratt = ", ".join(f"{d}°{n:02d}′" for d, n in fakta.solavstand[planet.namn])
                return True, (f"är inte avståndet till Solen för {planet.namn}; i faktaarket: "
                              + (ratt or "0°00′"))

        def ord_till(a: int, b: int) -> int:
            return len(self._mellan(b, start) if b <= start else self._mellan(slut, a))

        if _finns(m, fakta.manfas):
            fasord = [ord_till(*p.span()) for p in _MANFAS.finditer(self.text)]
            if (f and f.namn in ("Solen", "Månen") or fasord and f is None
                    or any(n <= MAX_ORD_PLACERING for n in fasord)):
                return False, "är månfasens vinkel (R20)"
        if f is None:
            nara = sorted((ord_till(h.start, h.slut), h.start > start, h.namn) for h in self.hus)
            if (nara and nara[0][0] <= MAX_ORD_PLACERING
                    and _finns(m, fakta.husstorlek.get(nara[0][2], set()))):
                return False, f"är storleken på hus {nara[0][2]} (R19)"
        if m[1].isdigit() and int(m[1]) in ASPEKTVINKLAR and int(m[2] or 0) == 0:
            aspektnara = any(ord_till(a.start, a.slut) <= MAX_ORD_PLACERING for a in self.aspekter)
            position = f and self._ordlista(f.slut, start)[-1:] in (["på"], ["at"]) and not any(
                f.slut <= a.start < start for a in self.aspekter)
            if f is None or not position and (aspektnara or _FRAN.match(self.text, slut)):
                return False, "är en aspektvinkel; kontrollera att den hör till rätt aspekt"
        return None

    def _ratt_position(self, f: Optional[Omnamnande]) -> str:
        return f"; {f.namn} står på {self.fakta.position[f.namn]}" if f else ""


def _finns(m: "re.Match[str]", grader: Set[Grad]) -> bool:
    if not m[1].isdigit():
        return False               # decimalgrader finns inte i faktaarket
    if m[2] is None:
        return any(d == int(m[1]) for d, _ in grader)
    return (int(m[1]), int(m[2])) in grader


# --- del B: stil ------------------------------------------------------------------------------------

# (språk, mönster, nivå, kategori, beskrivning); söks i hela stycket, varje förekomst.
STILREGLER = (
    ("sv", r"(?i)vetenskaplig\w*\s+(?:stöd|grund|belägg)", FEL, "friskrivning",
     "mening om vetenskapligt stöd"),
    ("en", r"(?i)scientific\s+(?:support|basis|evidence)", FEL, "friskrivning",
     "mening om vetenskapligt stöd"),
    ("sv", "(?i)\\bT[-\u2011]kvadrat", FEL, "begrepp", "skriv ”spänningsfigur”"),
    ("en", "(?i)\\bT[-\u2011]square", FEL, "begrepp",
     "använd inte termen (på svenska: ”spänningsfigur”)"),
    ("sv en", r"\b\d+[ea]\b", FEL, "ordningstal", "ordningstal utan kolon"),
    ("sv", r",\s+(?:och|men)\s", GRANSKA, "kommatering",
     "inget kommatecken mellan huvudsatser; kan vara rätt efter en inskjuten bisats"),
    ("sv", r"\b(?:solen|månen)s?\b", GRANSKA, "versal", "himlakroppen skrivs med versal"),
    ("sv", r"(?i)\bhus\s+\d+", GRANSKA, "hus med ord", "skriv husets nummer med ord"),
    ("sv", r"(?i)några\s+bågminuter", GRANSKA, "precision", "ungefärlig uppgift"),
    ("en", r"(?i)\ba\s+few\s+arc-?minutes", GRANSKA, "precision", "ungefärlig uppgift"),
)
STRECK = {"sv": re.compile("\u2013|\u2014| - "), "en": re.compile("\u2013|\u2014")}
_FORM = re.compile(r"\s*(?:\||[-*] |\d{1,2}\. )")


def kontrollera_stil(rader: Sequence[str], sprak: str) -> List[Fynd]:
    fynd = []
    for n, rad in enumerate(rader, 1):
        if STRECK[sprak].search(rad.lstrip()):
            fynd.append(Fynd(n, FEL, "streck", f"tankstreck i {visa(rad)}"))
        if _FORM.match(rad):
            fynd.append(Fynd(n, FEL, "form", f"tabell eller lista i löptext: {visa(rad)}"))
    for s in stycken(rader):
        for for_sprak, monster, niva, kategori, text in STILREGLER:
            if sprak in for_sprak.split():
                fynd += [Fynd(s.rad(m.start()), niva, kategori, f"{visa(m[0])}: {text}")
                         for m in re.finditer(monster, s.text)]
    return fynd


def kontrollera_fakta(rader: Sequence[str], fakta: Fakta, sprak: str) -> List[Fynd]:
    monster = Sprak(sprak, fakta)
    fynd = []
    for s in stycken(rader):
        for plats, text in s.meningar():
            fynd += [Fynd(s.rad(plats + p), niva, kategori, beskrivning) for p, niva, kategori,
                     beskrivning in Mening(text, monster, fakta).kontrollera()]
    return fynd


# --- start ---------------------------------------------------------------------------------------------

ANVANDNING = "Användning: python kontrollera_text.py <faktaark.md> <text.md> --sprak sv|en"


def _argument(argv: Sequence[str]) -> Tuple[str, str, str]:
    filer: List[str] = []
    sprak = None
    kvar = list(argv)
    while kvar:
        a = kvar.pop(0)
        if a == "--sprak" and kvar and sprak is None:
            sprak = kvar.pop(0)
        elif a.startswith("--sprak=") and sprak is None:
            sprak = a.partition("=")[2]
        elif a.startswith("-"):
            raise Anvandningsfel(ANVANDNING)
        else:
            filer.append(a)
    if len(filer) != 2 or sprak not in ("sv", "en"):
        raise Anvandningsfel(ANVANDNING)
    return filer[0], filer[1], sprak


def main(argv: Sequence[str]) -> int:
    utf8_ut()
    try:
        faktaark, text, sprak = _argument(argv)
        faktarader, textrader = las_rader(faktaark), las_rader(text)
    except Anvandningsfel as fel:
        print(fel, file=sys.stderr)
        return 2
    fore = kontrollera_faktaark(faktarader)
    if any(f.niva == FEL for f in fore):
        print("Faktaarket går inte igenom; texten är inte kontrollerad. Raderna gäller faktaarket:")
        return skriv_fynd(fore)
    fynd = kontrollera_fakta(textrader, Fakta(faktarader), sprak) + kontrollera_stil(textrader, sprak)
    return skriv_fynd(fynd, f" Faktaarket har {len(fore)} GRANSKA, se kontrollera_faktaark.py."
                      if fore else "")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
