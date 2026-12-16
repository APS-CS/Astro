# Kontrollskripten

Två fristående skript för skillen skriva-horoskopsrapport. De kräver Python 3.11 eller senare och bara standardbiblioteket. De läser filerna de får, skriver fynden på standard ut, anropar inget nätverk och skriver inget till disk. `kontrollera_text.py` behöver `kontrollera_faktaark.py` i samma mapp.

## Anrop

```
python kontrollera_faktaark.py <faktaark.md> [<bestallning.md>]
python kontrollera_text.py <faktaark.md> <text.md> --sprak sv|en [--faktorer Solen,Nordnoden] [--ingen-tackning]
```

| Flagga | Betyder |
|---|---|
| `--sprak sv` eller `--sprak en` | Textens språk. Krävs |
| `--faktorer Solen,Nordnoden` | Faktorerna som täckningskontrollen gäller, i stället för dem som rubriken anger. Namnen är faktaarkets, samt Ascendenten, Descendenten, "Månens noder" och Helhetsbilden |
| `--ingen-tackning` | Stänger av täckningskontrollen |

| Exitkod | Betyder |
|---|---|
| 0 | Inga FEL. GRANSKA kan finnas |
| 1 | Minst ett FEL |
| 2 | Användningsfel: fel argument, eller en fil som saknas eller inte är UTF-8 |

Varje fynd är en rad, `rad <N>: FEL [<kategori>] <beskrivning>` eller `rad <N>: GRANSKA [<kategori>] <beskrivning>`, och sist kommer en sammanfattning. FEL ska rättas. GRANSKA ska läsas och bedömas: det kan vara rätt.

## kontrollera_faktaark.py

Kontrollerar att faktaarket är helt och har den form skillen är skriven för. `FÖRVÄNTAD_REGELVERSION` och `FÖRVÄNTADE_REGLER` i skriptet höjs när AstroNatals regler ändras.

| Kategori | FEL när |
|---|---|
| avsnitt | första raden eller avsnitten 1–6 inte stämmer. Med ett alias är första raden `# Faktaark: <alias>` |
| huvud | ett fält i huvudet saknas, är tomt eller förekommer flera gånger |
| regelversion | regelversionen är en annan än den förväntade |
| regler | regelraderna R1–R23 inte finns en gång var, i ordning |
| struktur | underavsnitten i avsnitt 3 inte stämmer |
| hus | underavsnittet Hus inte har husraderna 1–12 |
| faktorer | de 21 faktorblocken eller deras positioner inte stämmer. Ceres–Vesta utan position ger GRANSKA |
| oprövad regel | en rad innehåller "inte prövad" |
| beställning | ett fält saknas eller är ogiltigt, Alias skiljer sig från faktaarkets, eller Delar inte passar Leveranstyp |

Beställningen kan vara hela `bestallning.md` med mallen ifylld, och då läses bara kodblocket under "## Mall", eller bara de ifyllda fälten.

## kontrollera_text.py

Kör först kontrollen av faktaarket och stannar med exitkod 1 om den ger FEL. Sedan kontrolleras texten, rubrikerna inräknade, en mening i taget.

| Kategori | FEL när | GRANSKA när |
|---|---|---|
| tecken, hus | "faktor i tecken" eller "faktor i hus", högst fyra ord emellan, inte stämmer | det är osäkert vilken faktor som avses: en uppräkning ("Solen och Månen i Vågen"), härskarskap, ett aspektord, "med" eller "mot" emellan, en nekad mening, en allmän eller tänkt mening (se nedan), eller en annan faktor som stämmer, efteråt eller på andra sidan ett aspektord |
| aspekt | två faktorer runt ett aspektord, eller "kvadraten mellan X och Y", inte har den aspekten | en annan faktor i meningen har den, aspektordet följs av "och" eller ett skiljetecken, aspekten saknar första faktor i satsen ("Sextilen till Neptunus och trigonen till Pluto"), eller faktorn står längre bort i en uppräkning |
| rörelse | "retrograd" står högst tre ord från en direkt faktor | en retrograd faktor står också nära, eller meningen är nekad |
| gradtal | talet inte finns i faktaarket som position, orb, kusp eller grad i tecknet, eller inte hör till faktorn strax före, och inte är ett tal som hör till sin plats (se nedan) | varje annat gradtal |
| streck | "–" eller "—"; på svenska också " - " | |
| form | en rad är en lista eller tabell | |
| friskrivning | texten nämner vetenskapligt stöd, grund eller belägg | |
| begrepp | "T-kvadrat" eller "T-square" | |
| ordningstal | "9e", "2a" | |
| kommatering | | ", och" eller ", men" (svenska) |
| versal | | "solen" eller "månen" med gemen (svenska) |
| hus med ord | | "hus 9" (svenska) |
| precision | | "några bågminuter", "a few arcminutes" |
| fixstjärna | en stjärna ur R23 nämns men står inte i någon fixstjärnerad i faktaarket | stjärnan står i faktaarket, men vid en annan faktor än dem som nämns i meningen |

Faktorerna är de i faktaarkets avsnitt 4, Sydnoden, DSC och IC, samt asteroiderna i bilagan. "Sol" och "Måne" räknas som Solen och Månen ("din Måne står i Vågen"). Axlarna räknas som husen 1, 4, 7 och 10. Asteroidnamn som också är vanliga ord (Karma, Lust, Union med flera), och "solen", "månen", "din sol", "din måne" och "vertex" med gemen, ger högst GRANSKA.

### Allmänna och tänkta meningar

Tecken och hus ger GRANSKA i stället för FEL i hela meningen när den innehåller en markör:

- svenska: traditionellt, anses, räknas, brukar, trivs, generellt, i allmänhet, hade, skulle, och "om" först i meningen;
- engelska: traditionally, is/are considered, is/are regarded, tends to, generally, would, if, had.

Ett verkligt fel i en sådan mening ger alltså också bara GRANSKA.

### Gradtal som hör till en viss plats

De här talen ger GRANSKA där de hör hemma och annars FEL:

| Tal | Hör till |
|---|---|
| avståndet till Solen (R21) | Merkurius respektive Venus, var och en med sitt eget tal |
| månfasens vinkel (R20) | Solen, Månen, eller orden månfas, nymåne och fullmåne |
| husets storlek (R19) | det huset, högst fyra ord från talet |
| aspektvinklarna 0°, 30°, 45°, 60°, 72°, 90°, 120°, 135°, 144°, 150° och 180° | ett aspektord, eller två faktorer ("90° från varandra"). "Neptunus på 90°" är FEL |

Väderstrecket och vilken aspekt en vinkel hör till kontrolleras inte: "18°53′ väster om Solen" för Merkurius ger GRANSKA.

### Täckning: det som saknas i texten

Den övriga kontrollen ser bara det som står i texten. Täckningskontrollen går åt andra hållet och visar de rader i faktaarket som texten inte nämner, till exempel `GRANSKA [täckning] Uranus konjunktion ASC, orb 0°22′ (R18), nämns inte`. Fynden står sist och utan radnummer, eftersom de inte hör till någon rad i texten. De räknas på en egen rad ("Täckning: 5 rader nämns inte."), inte i sammanfattningens antal GRANSKA, och de ändrar aldrig exitkoden. En rad får utelämnas, men det ska vara ett val.

Faktorerna bestäms av `--faktorer`, annars av textens första rubrik på nivå 2: "Solen i …" ger Solen, "Månens noder" ger Nordnoden och Sydnoden och "Helhetsbilden" ger helhetsläget. På engelska fungerar "The Sun in …" och "The lunar nodes"; helhetsläget kräver `--faktorer Helhetsbilden`. Anger rubriken ingen faktor görs ingen täckningskontroll, och det står i utskriften.

För en faktor, ur dess block:

| Rad i blocket | Räknas som nämnd när texten innehåller |
|---|---|
| Aspekt (beräknat), aspekt mot Ceres, Pallas, Juno eller Vesta (R16) eller mindre aspekt (R17), med orb högst 1°00′ | båda faktorernas namn i samma mening |
| Asteroidkontakt (R2), alla | asteroidens namn |
| Fixstjärna (R23), alla | stjärnans namn |
| Värdighet (R6), när den inte är "ingen" | "eget tecken", "hemma", "exil", "upphöjd", "upphöjelse" eller "fall" |
| Solnärhet (R4), när den inte är "ingen" | "förbränd", "cazimi" eller "under strålarna" |
| Hastighet (R5), när klassen är "nära station" eller "långsam" | "långsam", "station", "stillastående" eller "vänder" |
| Närmaste station (R5), högst 7 dygn från födelsen | "station", "stillastående" eller "vänder" |
| Sekt (R11) | "sekt", "dagfödd", "nattfödd", "dagfödsel" eller "nattfödsel" |
| Månfas (R20) | fasens namn, till exempel "sista kvarteret" |
| Morgon- eller aftonstjärna (R21) | "morgonstjärna" eller "aftonstjärna" |
| Grad 0° eller 29° (R22) | "första grad", "sista grad", "0°", "29°" eller faktorns position |
| Axel- och husgräns (R3), när den inte är "ingen" | axelns namn eller "kusp" |
| Härskar över (R8), varje hus för sig | huset: "elfte huset", "11:e huset" eller "hus 11" |

I helhetsläget, ur avsnitt 3:

| Rad | Räknas som nämnd när texten innehåller |
|---|---|
| Aspekter i Tyngdpunkter med orb högst 1°00′, stora och mindre | båda faktorernas namn i samma mening |
| Planeter i hörnhus, en i taget | planeten och huset, eller husets axel, i samma mening |
| Saknat element | elementet och "saknas", "utan" eller liknande i samma mening |
| Figur (R1) | figurens namn; "spänningsfigur" för T-kvadrat |
| Stellium (R1) | "stellium", eller alla planeterna i samma mening |
| Slutdispositor eller sluten krets (R8) | begreppet och planeterna i samma mening |
| Månfas (R20) | fasens namn |

Böjda former räknas. På engelska används motsvarande ord ("own sign", "combust", "sect", "last quarter" och så vidare). Gränserna står som konstanter överst i skriptet: `TACKNING_ORB_MINUTER` (60) och `TACKNING_STATION_DYGN` (7, ett antagande). En aspekt mot DSC eller IC slås ihop med samma aspekt mot ASC eller MC, och det räcker att en av dem, eller speglingen mot Sydnoden, nämns.

Täckningen är också bara mönster:

- två faktorer i samma mening räknas som en nämnd aspekt, även om meningen handlar om något annat;
- ett tillstånd räknas som nämnt även om ordet gäller en annan planet, och en figur när dess typ nämns, även om horoskopet har två av samma typ;
- en omskrivning ("punkten för lycka", "himlens djupaste punkt") räknas inte.

## Gränser

Skripten följer mönster och förstår inte texten. Exitkod 0 betyder att inget mönster slog till, inte att texten är rätt.

De missar bland annat:

- omskrivningar: "vågmånen", "din måne finns i luftens kardinala tecken", "hon" eller "planeten" som syftar på en faktor i en tidigare mening;
- tecknet eller huset före faktorn: "I Lejonet står Månen", och fler än fyra ord emellan;
- en aspekt utan faktorer på båda sidor: "Mars och Saturnus står i kvadrat", "spänningen mellan Mars och Saturnus";
- härskarskap, värdighet, element, figurer och tolkningen i sig;
- fel gradtal som råkar vara ett annat värde för samma faktor, till exempel en orb.

De kan ge FEL på korrekt text, till exempel:

- en allmän eller tänkt mening utan någon av markörerna: "Månen är hemma i Kräftan";
- ett annat led än faktorn som står i tecknet eller huset: "Solen lyser på Lejonet i elfte huset";
- andra tal i faktaarket, till exempel farten per dygn och avståndet till en axel eller kusp (R3);
- ben i en figur (R1) vars orb är för stor för aspektlistorna, till exempel en sextil på 4°30′;
- transiter och andra horoskop än faktaarkets.

Skriv om meningen så att den blir entydig, eller bedöm fyndet för hand. Ändra inte faktaarket.
