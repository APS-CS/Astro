# Kontrollskripten

Två fristående skript för skillen skriva-horoskopsrapport. De kräver Python 3.11 eller senare och bara standardbiblioteket. De läser filerna de får, skriver fynden på standard ut, anropar inget nätverk och skriver inget till disk. `kontrollera_text.py` behöver `kontrollera_faktaark.py` i samma mapp.

## Anrop

```
python kontrollera_faktaark.py <faktaark.md> [<bestallning.md>]
python kontrollera_text.py <faktaark.md> <text.md> --sprak sv|en
```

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
| regler | regelraderna R1–R22 inte finns en gång var, i ordning |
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
| tecken, hus | "faktor i tecken" eller "faktor i hus", högst fyra ord emellan, inte stämmer | det är osäkert vilken faktor som avses: en uppräkning ("Solen och Månen i Vågen"), härskarskap, ett aspektord, "med" eller "mot" emellan, en nekad mening, eller en annan faktor som stämmer, efteråt eller på andra sidan ett aspektord |
| aspekt | två faktorer runt ett aspektord, eller "kvadraten mellan X och Y", inte har den aspekten | en annan faktor i meningen har den, aspektordet följs av "och" eller ett skiljetecken, eller faktorn står längre bort i en uppräkning |
| rörelse | "retrograd" står högst tre ord från en direkt faktor | en retrograd faktor står också nära, eller meningen är nekad |
| gradtal | talet inte finns i faktaarket som position, orb, kusp eller grad i tecknet, eller inte hör till faktorn strax före | varje annat gradtal |
| streck | "–" eller "—"; på svenska också " - " | |
| form | en rad är en lista eller tabell | |
| friskrivning | texten nämner vetenskapligt stöd, grund eller belägg | |
| begrepp | "T-kvadrat" eller "T-square" | |
| ordningstal | "9e", "2a" | |
| kommatering | | ", och" eller ", men" (svenska) |
| versal | | "solen" eller "månen" med gemen (svenska) |
| hus med ord | | "hus 9" (svenska) |
| precision | | "några bågminuter", "a few arcminutes" |

Faktorerna är de i faktaarkets avsnitt 4, Sydnoden, DSC och IC, samt asteroiderna i bilagan. Axlarna räknas som husen 1, 4, 7 och 10. Asteroidnamn som också är vanliga ord (Karma, Lust, Union med flera), och "solen", "månen" och "vertex" med gemen, ger högst GRANSKA.

## Gränser

Skripten följer mönster och förstår inte texten. Exitkod 0 betyder att inget mönster slog till, inte att texten är rätt.

De missar bland annat:

- omskrivningar: "vågmånen", "din måne finns i luftens kardinala tecken", "hon" eller "planeten" som syftar på en faktor i en tidigare mening;
- tecknet eller huset före faktorn: "I Lejonet står Månen", och fler än fyra ord emellan;
- en aspekt utan faktorer på båda sidor: "Mars och Saturnus står i kvadrat", "spänningen mellan Mars och Saturnus";
- härskarskap, värdighet, element, figurer och tolkningen i sig;
- fel gradtal som råkar vara ett annat värde för samma faktor, till exempel en orb.

De kan ge FEL på korrekt text, till exempel:

- en allmän eller tänkt mening: "Månen trivs i Kräftan", "hade Månen stått i Lejonet";
- ett annat led än faktorn som står i tecknet eller huset: "Solen lyser på Lejonet i elfte huset";
- ett tal i faktaarket som inte är position, orb, kusp eller grad i tecknet: husens storlek, månfasens vinkel, avståndet till Solen, farten och aspekternas vinklar (90°);
- ben i en figur (R1) vars orb är för stor för aspektlistorna, till exempel en sextil på 4°30′;
- transiter och andra horoskop än faktaarkets.

Skriv om meningen så att den blir entydig, eller bedöm fyndet för hand. Ändra inte faktaarket.
