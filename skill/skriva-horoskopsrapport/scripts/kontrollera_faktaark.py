"""Kontrollerar ett faktaark från AstroNatal och, om den anges, beställningen.

    python kontrollera_faktaark.py <faktaark.md> [<bestallning.md>]

Fristående: bara standardbiblioteket. Skriptet läser filerna och skriver
fynden på standard ut; det använder inget nätverk, kör ingen kod ur indata
och skriver inget till disk. Se README.md i samma mapp.
"""
import re
import sys
import unicodedata
from typing import Dict, List, NamedTuple, Optional, Sequence, Tuple

FÖRVÄNTAD_REGELVERSION = 1
FÖRVÄNTADE_REGLER = 22

AVSNITT = ("## 1. Huvud", "## 2. Regler", "## 3. Horoskopets struktur", "## 4. Faktorer",
           "## 5. Asteroidkontakter", "## 6. Bilaga")
HUVUDFALT = ("Alias", "Lokal tid", "UTC", "Ort", "Koordinater", "Tidszon", "Hussystem",
             "Regelversion", "App")
UNDERAVSNITT = ("Tyngdpunkter", "Figurer", "Stellium", "Härskare", "Hus",
                "Element, modalitet och polaritet", "Hemisfärer", "Sekt", "ASC/MC-mittpunkten")
STORA_ASTEROIDER = ("Ceres", "Pallas", "Juno", "Vesta")
FAKTORER = ("Solen", "Månen", "Merkurius", "Venus", "Mars", "Jupiter", "Saturnus", "Uranus",
            "Neptunus", "Pluto", "Nordnoden", "Lilith", "Chiron") + STORA_ASTEROIDER + (
            "Lyckopunkten", "Vertex", "ASC", "MC")
AXLAR = ("ASC", "MC")
TECKEN = ("Väduren", "Oxen", "Tvillingarna", "Kräftan", "Lejonet", "Jungfrun", "Vågen",
          "Skorpionen", "Skytten", "Stenbocken", "Vattumannen", "Fiskarna")

BESTALLNINGSFALT = ("Alias", "Leveranstyp", "Delar", "Språk", "Längd", "Tilltal", "Fokus",
                    "Frågor", "Tillägg")
LISTFALT = ("Delar", "Frågor", "Tillägg")
LEVERANSTYPER = ("hel rapport", "enskilda texter")
SPRAK = ("svenska", "engelska (brittisk)", "engelska (amerikansk)")
TILLTAL = ("du", "tredje person")
DELAR = ("Helhetsbilden", "Solen", "Månen", "Merkurius", "Venus", "Mars", "Jupiter", "Saturnus",
         "Uranus", "Neptunus", "Pluto", "Ascendenten", "Descendenten", "MC", "IC", "Husen",
         "Månens noder", "Lilith", "Vertex", "Lyckopunkten", "Chiron", "De främsta asteroiderna",
         "Helheten")

FEL, GRANSKA = "FEL", "GRANSKA"

_POSITION = re.compile(r"- Position: \d{1,2}°\d\d′ (?:" + "|".join(TECKEN) + r")(, hus \d{1,2})? "
                       r"\(beräknat\)")


class Fynd(NamedTuple):
    rad: int
    niva: str
    kategori: str
    text: str

    def __str__(self) -> str:
        return f"rad {self.rad}: {self.niva} [{self.kategori}] {self.text}"


class Anvandningsfel(Exception):
    """Fel argument eller en fil som inte går att läsa: exitkod 2."""


# --- gemensamt för båda skripten ----------------------------------------------------

def visa(text: str, langst: int = 60) -> str:
    """Text ur en fil, på en rad och utan styrtecken, för ett meddelande."""
    text = "".join(ch if ch.isprintable() else "?" for ch in " ".join(text.split()))
    return f"”{text if len(text) <= langst else text[:langst] + '…'}”"


def las_rader(sokvag: str) -> List[str]:
    try:
        with open(sokvag, encoding="utf-8-sig") as fh:
            text = fh.read()
    except OSError as fel:
        raise Anvandningsfel(f"filen går inte att läsa: {sokvag} ({type(fel).__name__})")
    except UnicodeDecodeError:
        raise Anvandningsfel(f"filen är inte UTF-8: {sokvag}")
    return unicodedata.normalize("NFC", text).split("\n")


def avmarkera(text: str) -> str:
    """Tar bort de omvända snedstreck som faktaarket skyddar text med."""
    return re.sub(r"\\([\\`*_\[\]<>&|#!~])", r"\1", text)


def skriv_fynd(fynd: Sequence[Fynd], tillagg: str = "", fler: Sequence[str] = ()) -> int:
    """Fynden i radordning, eventuella fler rader och en sammanfattning; ger exitkoden."""
    for f in sorted(fynd, key=lambda f: f.rad):
        print(f)
    for rad in fler:
        print(rad)
    antal_fel = sum(f.niva == FEL for f in fynd)
    print(f"Sammanfattning: {antal_fel} FEL, {len(fynd) - antal_fel} GRANSKA.{tillagg}")
    return 1 if antal_fel else 0


def utf8_ut() -> None:
    for strom in (sys.stdout, sys.stderr):
        if hasattr(strom, "reconfigure"):
            strom.reconfigure(encoding="utf-8", errors="replace")


def avsnittsrader(rader: Sequence[str], nummer: int) -> Tuple[int, int]:
    """(första, sista + 1) index för raderna i ett avsnitt, utan rubriken."""
    try:
        start = rader.index(AVSNITT[nummer - 1]) + 1
    except ValueError:
        return 0, 0
    slut = next((i for i in range(start, len(rader)) if rader[i].startswith("## ")), len(rader))
    return start, slut


def underavsnitt(rader: Sequence[str], nummer: int) -> List[Tuple[str, int, int]]:
    """[(namn, index för rubriken, slutindex)] för "### "-rubrikerna i ett avsnitt."""
    start, slut = avsnittsrader(rader, nummer)
    starter = [i for i in range(start, slut) if rader[i].startswith("### ")]
    return [(rader[i][4:], i, j) for i, j in zip(starter, starter[1:] + [slut])]


# --- A: faktaarket --------------------------------------------------------------------

def _ordningsfel(funna: Sequence[str], vantade: Sequence[str]) -> str:
    """Vad som skiljer två listor med namn."""
    delar = []
    saknas = [n for n in vantade if n not in funna]
    okanda = [n for n in dict.fromkeys(funna) if n not in vantade]
    dubbla = [n for n in dict.fromkeys(funna) if n in vantade and funna.count(n) > 1]
    if saknas:
        delar.append("saknas: " + ", ".join(saknas))
    if okanda:
        delar.append("okända: " + ", ".join(visa(n) for n in okanda))
    if dubbla:
        delar.append("förekommer flera gånger: " + ", ".join(dubbla))
    return "; ".join(delar) or "fel ordning"


def huvudfalt(rader: Sequence[str]) -> Dict[str, List[Tuple[int, str]]]:
    """Fält i huvudet: [(radnummer, värde)] per fältnamn."""
    start, slut = avsnittsrader(rader, 1)
    falt: Dict[str, List[Tuple[int, str]]] = {}
    for i in range(start, slut):
        m = re.match(r"- ([^:]+):(.*)", rader[i])
        if m:
            falt.setdefault(m[1], []).append((i + 1, m[2].strip()))
    return falt


def kontrollera_faktaark(rader: Sequence[str]) -> List[Fynd]:
    """Kontroll A1–A7."""
    fynd: List[Fynd] = []

    def fel(rad: int, kategori: str, text: str) -> None:
        fynd.append(Fynd(rad, FEL, kategori, text))

    def rubrikrad(nummer: int) -> int:
        return rader.index(AVSNITT[nummer - 1]) + 1 if AVSNITT[nummer - 1] in rader else 1

    # A1. Med ett alias skriver AstroNatal "# Faktaark: <alias>".
    if not rader or not re.fullmatch(r"# Faktaark(: .+)?", rader[0]):
        fel(1, "avsnitt", "första raden är inte ”# Faktaark”")
    rubriker = [r for r in rader if r.startswith("## ")]
    if rubriker != list(AVSNITT):
        fel(1, "avsnitt", "avsnitten 1–6 stämmer inte: " + _ordningsfel(rubriker, AVSNITT))

    # A2 och A3
    falt = huvudfalt(rader)
    for namn in HUVUDFALT:
        traffar = falt.get(namn, [])
        if len(traffar) != 1:
            fel(rubrikrad(1), "huvud", f"fältet {namn} " + ("saknas" if not traffar else
                                                            "förekommer flera gånger"))
        elif not traffar[0][1]:
            fel(traffar[0][0], "huvud", f"fältet {namn} är tomt")
    for rad, varde in falt.get("Regelversion", [])[:1]:
        if varde != str(FÖRVÄNTAD_REGELVERSION):
            fel(rad, "regelversion", f"regelversionen är {visa(varde)}, skriptet är gjort för "
                                     f"{FÖRVÄNTAD_REGELVERSION}")

    # A4
    start, slut = avsnittsrader(rader, 2)
    regler = [m[1] for r in rader[start:slut] if (m := re.match(r"- (R\d+) \S", r))]
    vantade = [f"R{n}" for n in range(1, FÖRVÄNTADE_REGLER + 1)]
    if regler != vantade:
        fel(rubrikrad(2), "regler", f"regelraderna R1–R{FÖRVÄNTADE_REGLER} stämmer inte: "
            + _ordningsfel(regler, vantade))

    # A5
    delar = underavsnitt(rader, 3)
    namn3 = [n for n, _, _ in delar]
    if namn3 != list(UNDERAVSNITT):
        fel(rubrikrad(3), "struktur", "underavsnitten i avsnitt 3 stämmer inte: "
            + _ordningsfel(namn3, UNDERAVSNITT))
    for namn, i, j in delar:
        if namn == "Hus":
            hus = [int(m[1]) for r in rader[i:j] if (m := re.match(r"- Hus (\d+) \(kusp ", r))]
            if hus != list(range(1, 13)):
                fel(i + 1, "hus", f"underavsnittet Hus har inte husraderna 1–12 i ordning "
                                  f"({len(hus)} husrader)")

    # A6
    block = underavsnitt(rader, 4)
    namn4 = [n for n, _, _ in block]
    if namn4 != list(FAKTORER):
        fel(rubrikrad(4), "faktorer", f"de {len(FAKTORER)} faktorblocken stämmer inte: "
            + _ordningsfel(namn4, FAKTORER))
    for namn, i, j in block:
        if namn not in FAKTORER:
            continue
        positioner = [k for k in range(i, j) if rader[k].startswith("- Position:")]
        if len(positioner) != 1:
            fel(i + 1, "faktorer", f"blocket {namn} har {len(positioner) or 'ingen'} "
                                   f"”- Position:”-rad{'er' if positioner else ''}")
            continue
        k = positioner[0]
        if rader[k].startswith("- Position: ingen") and namn in STORA_ASTEROIDER:
            fynd.append(Fynd(k + 1, GRANSKA, "faktorer", f"{namn} har ingen position"))
            continue
        m = _POSITION.fullmatch(rader[k])
        if not m or bool(m[1]) == (namn in AXLAR):
            fel(k + 1, "faktorer", f"positionen för {namn} går inte att läsa: {visa(rader[k])}")

    # A7
    for i, rad in enumerate(rader, 1):
        if "inte prövad" in rad.lower():
            fel(i, "oprövad regel", f"en regel är inte prövad: {visa(rad)}")
    return fynd


# --- B: beställningen ------------------------------------------------------------------

def _mallrader(rader: Sequence[str]) -> List[Tuple[int, str]]:
    """De ifyllda raderna: kodblocket under "## Mall" om den rubriken finns
    (hela bestallning.md ifylld), annars hela filen."""
    if "## Mall" in rader:
        i = rader.index("## Mall") + 1
        block: List[Tuple[int, str]] = []
        inne = False
        for n in range(i, len(rader)):
            if rader[n].startswith("```"):
                if inne:
                    break
                inne = True
            elif not inne and rader[n].startswith("#"):
                break
            elif inne:
                block.append((n + 1, rader[n]))
        return block
    return [(n, r) for n, r in enumerate(rader, 1) if not r.startswith(("#", "```"))]


def kontrollera_bestallning(rader: Sequence[str], alias: Optional[str]) -> List[Fynd]:
    """Kontroll B; alias är faktaarkets, None om det saknas där."""
    fynd: List[Fynd] = []

    def fel(rad: int, text: str) -> None:
        fynd.append(Fynd(rad, FEL, "beställning", text))

    varden: Dict[str, Tuple[int, str, List[Tuple[int, str]]]] = {}
    aktuellt: Optional[str] = None
    for n, rad in _mallrader(rader):
        if not rad.strip():
            continue
        if rad.startswith("- "):
            if aktuellt in LISTFALT:
                varden[aktuellt][2].append((n, rad[2:].strip()))
            else:
                fel(n, f"en listrad hör till Delar, Frågor eller Tillägg: {visa(rad)}")
            continue
        namn, kolon, varde = rad.partition(":")
        if not kolon or namn not in BESTALLNINGSFALT:
            fel(n, f"okänd rad: {visa(rad)}")
            aktuellt = None
            continue
        if namn in varden:
            fel(n, f"fältet {namn} förekommer flera gånger")
            aktuellt = None
            continue
        varden[namn] = (n, varde.strip(), [])
        aktuellt = namn

    for namn in BESTALLNINGSFALT:
        if namn not in varden:
            fel(1, f"fältet {namn} saknas")
            continue
        n, varde, lista = varden[namn]
        if not varde and not lista:
            fel(n, f"fältet {namn} har inget värde")
        elif namn in LISTFALT:
            if varde and lista:
                fel(n, f"fältet {namn} har både ett värde och en lista")
            elif varde and varde != "inga":
                fel(n, f"fältet {namn} ska vara ”inga” eller en lista under fältet, inte {visa(varde)}")
            for m, post in lista:
                if not post:
                    fel(m, f"tom listrad under {namn}")

    def enkelt(namn: str) -> Tuple[int, str]:
        n, varde, _ = varden.get(namn, (1, "", []))
        return n, varde

    n, varde = enkelt("Alias")
    if varde and (alias is None or varde not in (alias, avmarkera(alias))):
        fel(n, f"Alias {visa(varde)} är inte lika med faktaarkets "
               + (visa(avmarkera(alias)) if alias is not None else "(saknas)"))
    for namn, giltiga in (("Leveranstyp", LEVERANSTYPER), ("Språk", SPRAK), ("Tilltal", TILLTAL)):
        n, varde = enkelt(namn)
        if varde and varde not in giltiga:
            fel(n, f"{namn} {visa(varde)} är ogiltigt; giltiga värden: {', '.join(giltiga)}")
    n, varde = enkelt("Längd")
    if varde and varde != "standard" and not re.search(r"\b[1-9]\d* ord\b", varde):
        fel(n, f"Längd {visa(varde)} är ogiltigt; skriv ”standard” eller ett antal ord")

    typ = enkelt("Leveranstyp")[1]
    if "Delar" in varden:
        n, varde, lista = varden["Delar"]
        if typ == "hel rapport" and (lista or (varde and varde != "inga")):
            fel(n, "Leveranstyp ”hel rapport” ska ha Delar ”inga”")
        if typ == "enskilda texter" and not lista and varde == "inga":
            fel(n, "Leveranstyp ”enskilda texter” saknar Delar")
        for m, post in lista:
            if post and post not in DELAR:
                fel(m, f"{visa(post)} finns inte i listan över Delar")
    return fynd


# --- start -------------------------------------------------------------------------------

ANVANDNING = "Användning: python kontrollera_faktaark.py <faktaark.md> [<bestallning.md>]"


def main(argv: Sequence[str]) -> int:
    utf8_ut()
    try:
        if not 1 <= len(argv) <= 2 or any(a.startswith("-") for a in argv):
            raise Anvandningsfel(ANVANDNING)
        rader = las_rader(argv[0])
        bestallning = las_rader(argv[1]) if len(argv) == 2 else None
    except Anvandningsfel as fel:
        print(fel, file=sys.stderr)
        return 2
    print("Faktaarket:")
    kod = skriv_fynd(kontrollera_faktaark(rader))
    if bestallning is not None:
        alias = huvudfalt(rader).get("Alias", [])
        print("Beställningen:")
        kod = max(kod, skriv_fynd(kontrollera_bestallning(
            bestallning, alias[0][1] if alias else None)))
    return kod


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
