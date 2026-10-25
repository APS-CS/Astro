# Astrologisk händelsekalender (astrocal)

Programmet räknar fram ett kalenderårs astrologiska händelser och skriver dem till
en Markdown-fil och en iCalendar-fil. Det kan också skapa en fristående webbsida
där en användare väljer år och förvarning och kopierar resultatet.

Kalendern är ett planeringsunderlag för innehållsproduktion: den anger **vad**
som händer och **när**, men ger inga tolkningar. Allt räknas lokalt, utan
nätverk, och samma indata ger alltid samma resultat.

## Vad kalendern innehåller

- Nymåne och fullmåne
- Sol- och månförmörkelser, med typ, tider, och med geodata även bana, länder och hav
- Planeternas vändningar (Merkurius till Pluto)
- Teckenbyten för Solen och planeterna, med återinträden vid retrograd rörelse
- Exakta aspekter mellan Jupiter, Saturnus, Uranus, Neptunus och Pluto, med passnummer

Alla tider anges i UTC. Svensk tid är UTC + 1 timme på vintern och UTC + 2 timmar
på sommaren.

## Krav

- Windows med **Python 3.11**. pyswisseph 2.10.3.2, det enda beroendet, har färdiga
  Windows-paket bara till och med Python 3.11. Stödet för Python 3.11 upphör i
  oktober 2027.
- En virtuell miljö i projektmappen. Inga systempaket behövs, och programmet ska
  inte köras som administratör.

## Installation (en gång)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.txt
```

`--require-hashes` gör att pip vägrar installera något vars kontrollsumma inte
stämmer med den som är fäst i `requirements.txt`.

## Datafiler

Programmet använder Natural Earths gränser och havsområden. Hämta GeoJSON-versionerna
från [natural-earth-vector/geojson](https://github.com/nvkelso/natural-earth-vector/tree/master/geojson)
och lägg dem i `data\`:

| Fil | Storlek | SHA-256 |
|---|---|---|
| `ne_10m_admin_0_countries.geojson` | 13 287 234 byte | `239eec57ac17f100a11e2536cffc56752c318b50ae765b0918ff7aab4ce8f255` |
| `ne_10m_geography_marine_polys.geojson` | 1 692 635 byte | `53f865e8ffa966cdd402145c82c5cd14ee7ce974cd0eb9a3f59f03a4cfd2d66c` |

Filerna versionshanteras inte. Ange kontrollsummorna när du kör programmet, så
avbryts körningen om filerna har ändrats.

## Köra programmet

Ett år med geodata:

```powershell
.\.venv\Scripts\python.exe -m astrocal --year 2027 `
  --countries data\ne_10m_admin_0_countries.geojson `
  --marine data\ne_10m_geography_marine_polys.geojson `
  --countries-sha256 239eec57ac17f100a11e2536cffc56752c318b50ae765b0918ff7aab4ce8f255 `
  --marine-sha256 53f865e8ffa966cdd402145c82c5cd14ee7ce974cd0eb9a3f59f03a4cfd2d66c `
  --out output
```

| Flagga | Betydelse |
|---|---|
| `--year` | Kalenderåret, 1900–2100 |
| `--out` | Katalog för utdata; skapas om den saknas |
| `--lead-days` | Förvarning i dygn, 0–365, standard 7 |
| `--countries`, `--marine` | Datafilerna från Natural Earth |
| `--countries-sha256`, `--marine-sha256` | Förväntade kontrollsummor (valfria men rekommenderade) |
| `--no-geo` | Hoppa över all geodata; förmörkelser listas då utan länder och hav |

Resultatet blir två filer med körningens tid i UTC i namnet:
`astro-calendar-2027_<tidsstämpel>.md` och `.ics`. Befintliga filer skrivs aldrig
över, och de två filerna skrivs alltid som ett par.

### Webbsidan

```powershell
.\.venv\Scripts\python.exe -m astrocal --webpage --from-year 2027 --to-year 2027 `
  --countries data\ne_10m_admin_0_countries.geojson `
  --marine data\ne_10m_geography_marine_polys.geojson --out output
```

Sidan är en enda HTML-fil som öppnas med dubbelklick och fungerar utan
uppkoppling. Användaren väljer år och förvarning, klickar **Create calendar** och
sedan **Copy all text**. Ett år tar några sekunder; alla år 1900–2100 tar flera
minuter, så ange hellre de år som behövs.

## Utdata

Markdown-filen har avsnitten Metadata, Events, Eclipses, `Early <nästa år>`
(händelser i början av nästa år som ska publiceras inom året) och Notes.
iCalendar-filen innehåller en händelse per tabellrad, med en påminnelse
`Publish: …` det antal dagar före som förvarningen anger. En ny import
uppdaterar händelserna i stället för att dubblera dem.

## Felkoder

| Kod | Betydelse |
|---|---|
| 0 | Lyckad körning |
| 1 | Indatafel: ogiltigt argument, saknad eller ändrad datafil, utdata som inte kan skrivas |
| 2 | En strukturell självkontroll misslyckades. Inga filer skrivs; förklaringen visas |
| 3 | Fel i efemeriden eller internt fel. Inga filer skrivs; förklaringen visas |

Självkontrollerna stoppar körningen vid omöjliga resultat (missade eller dubbla
teckenbyten, vändningar eller lunationer, fel riktning, förmörkelse långt från
nymåne eller fullmåne). Ovanliga antal ger bara en varning.

## Tester

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

Acceptanstesterna mot de verkliga datafilerna hoppas över om filerna saknas.

## Säkerhet

- Programmet ansluter aldrig till nätverket. Ett test kontrollerar att ingen
  nätverkskod finns, och att bara den kommande appens servermodul får använda
  `http.server`.
- Det enda beroendet är fäst med kontrollsumma.
- Datafilerna kontrolleras mot sina kontrollsummor, tolkas bara med `json` och
  innehållet reduceras till säkra tecken innan det når utdata.
- Swiss Ephemeris läser annars filen `swe_deltat.txt` från sin sökväg, vilket i
  tysthet kan ändra alla tider. Sökvägen fästs därför vid paketets egen katalog,
  och miljövariabeln `SE_EPHE_PATH` ignoreras.
- Kör alltid från projektmappen och se till att bara du kan skriva i den, eftersom
  Python söker moduler i den aktuella katalogen först.
- Webbsidan har en säkerhetspolicy som bara tillåter sidans egen stil och skript
  och stoppar all nätverkstrafik.

## Kända begränsningar

- Länder vid solförmörkelser bestäms bara av centrumlinjen. Länder som bara nås av
  totalitetsbandets kant listas inte; centrumlinjen 2026‑08‑12 passerar till
  exempel ungefär 34 km väster om Island.
- Korta glapp med öppet hav vid kusterna (under 25 km) visas inte i banan; de beror
  på att landsgränserna och havsområdena inte möts exakt.
- Gränserna är noggranna till ungefär 1 km, och skillnaden mellan geodetisk och
  geocentrisk latitud ignoreras vid månförmörkelser.
- Vändningar för de yttre planeterna kan skilja några minuter mellan olika efemerider.

## Licenser

- pyswisseph och Swiss Ephemeris: GNU Affero General Public License v3. Villkoren
  gäller om programmet sprids vidare eller används som nättjänst.
- Natural Earth: allmän egendom.
# Astro
