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
och lägg dem i `data\naturalearth\`:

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
  --countries data\naturalearth\ne_10m_admin_0_countries.geojson `
  --marine data\naturalearth\ne_10m_geography_marine_polys.geojson `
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
  --countries data\naturalearth\ne_10m_admin_0_countries.geojson `
  --marine data\naturalearth\ne_10m_geography_marine_polys.geojson --out output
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

De breda prövningarna i `tools\verify\` körs för hand när sökningen eller
förmörkelserna ändras; varje skript beskriver sina argument överst:

| Skript | Prövar |
|---|---|
| `wide.py 1900 2100` | Strukturella kontroller för varje år, tangentvakten och etiketterna vid årsskiftet |
| `brute.py 1900 2026 2100` | Alla händelser mot en oberoende genomsökning timme för timme |
| `eclipse_scan.py` | Förmörkelser 1900–2100: antal per typ och inbördes rimlighet |
| `capitals.py COUNTRIES MARINE` | Månförmörkelsernas länder mot huvudstäder med Swiss Ephemeris egen modell |
| `snapshot.py OUT COUNTRIES MARINE` | Utdata med fast klocka, för jämförelse byte för byte före och efter en ändring |
| `browser_flow.py --out MAPP [--app-dir dist\AstroNatal]` | Natalappens hela flöde i Chrome utan fönster, med skärmbilder: anrop från annat ursprung, ortsförslag, dubbelt klockslag, bekräftelse, aspekter, asteroider, faktaark, export, felmeddelande och Quit (kräver Google Chrome) |
| `places_index.py data` | Ortsindexets inläsningstid, minne och söktider (Windows) |

## Bygga natalappen AstroNatal

Byggskriptet körs med Python 3.14 eller senare och hämtar ingenting från nätet.
Alla indata är lokala filer som kontrolleras mot fästa kontrollsummor:

```powershell
py -3.15 -I tools\build_release.py `
  --python-zip vendor\python-3.11.9-embed-amd64.zip `
  --wheel vendor\pyswisseph-2.10.3.2-cp311-cp311-win_amd64.whl `
  --tzdata-deb vendor\tzdata_2026e-0ubuntu0.24.04.1_all.deb `
  --data data --out dist\AstroNatal
```

Mappen i `--out` får inte finnas. Efter bygget körs självtesterna i den färdiga
mappen med dess egen Python, och bygget misslyckas om de inte går igenom.
`Start.bat` och `README.txt` för användaren ligger i `packaging\`, och
licensnotiserna i `LICENSES\`.

### Starta AstroNatal från projektmappen

Dubbelklicka på `Start AstroNatal.bat` i projektmappen. Filen startar den byggda
appen i `dist\AstroNatal` om den finns, annars källkoden med `.venv`. Den hämtar
ingenting. Saknas `.venv`, `data\geonames\` eller `data\zoneinfo\` visar den vad
som fattas, eftersom de inte ingår i repot.

### Datafiler för AstroNatal

Datamappen `data\` innehåller `geonames\` och `zoneinfo\`, som hämtas för
hand, och de versionshanterade `ephe\`, `checksums.sha256` och
`asteroids.csv`. Varje fil fästs med SHA-256 i `checksums.sha256`. Skriv om
listan när filer har lagts till eller bytts ut:

```powershell
python -I tools\checksums.py data data\checksums.sha256.new
```

Granska den nya listan innan den ersätter den gamla.

**Asteroiderna.** `data\asteroids.csv` listar Astro-Seeks 196 asteroidrader i
14 grupper med MPC-nummer och fil. Ceres, Pallas, Juno, Vesta och Pholus
räknas ur `ephe\seas_18.se1`. Övriga asteroider har var sin kort fil i
`ephe\astN\`, sammanlagt 177 filer i 23 mappar och 17 MB. Den exakta listan
med kontrollsummor finns i bilaga B i `docs\natal-steg-2-3.md`.

- **Efemeridfilerna versionshanteras** i `data\ephe\` och hämtas inte igen:
  `seas_18.se1` (fäst version, GitHub aloistr/swisseph commit `cae9ecd4`),
  fixstjärnekatalogen `sefstars.txt` och de 177 asteroidfilerna, inga andra. De kommer från
  `https://ephe.scryr.io/ephe/`, den källa Astrodienst själva hänvisar till
  sedan astro.com lade ned sin ftp-katalog. Licensen och ursprunget står i
  `LICENSES\AGPL-3.0.txt`.
- En fil byts bara medvetet: den nya filen ska klara acceptanstestet mot
  Astro-Seek, och bilaga B och `checksums.sha256` uppdateras samtidigt.
- Saknas en asteroidfil ändå stoppar det inte appen. Raden visas som "file
  missing", och en fil som inte står i `checksums.sha256` öppnas aldrig.

**Fixstjärnorna.** `data\ephe\sefstars.txt` är Swiss Ephemeris
fixstjärnekatalog, som faktaarkets R23 läser. Den kommer från GitHub
aloistr/swisseph, `ephe/sefstars.txt` i commit
`e28c26536716e03c4530c93d08996e8d1fbb6a23`, med SHA-256
`a9e3fbc1ac121f36458e2829848b41913d5d13b90c2b8c905bfb3811cea55599`. Filen
lagras byte för byte med sina CRLF-radslut (`-text` i `.gitattributes`). Den
är obligatorisk: till skillnad från asteroidfilerna stoppar självtestet
appen om den saknas eller har en annan kontrollsumma.

`asteroids.csv` skrivs med ett verktyg som läser Swiss Ephemeris namnlista
`seasnam.txt` från en lokal fil och kontrollerar dess SHA-256:

```powershell
python -I tools\asteroid_list.py --seasnam vendor\seasnam.txt `
  --sha256 6b2fce23dc3005169d9e38e6e230f2aad126adcf8a4c60863cd11d7a98200e99 `
  --astroseek tests\natal\fixtures\astroseek_1970_asteroids.csv `
  --out data\asteroids.csv.new
```

Gruppnamnen kan sedan ändras direkt i `data\asteroids.csv`. Kör därefter
`tools\checksums.py` igen.

## Struktur

```
astrocal\
  __main__.py      startar kalendern (python -m astrocal)
  core\            gemensamt för kalendern och den kommande natalappen
    ephemeris.py   enda modulen som använder Swiss Ephemeris; fäster sökvägen
    timeutil.py    juliansk dag, UTC och avrundning till minut
    angles.py      tecken och positionsformat
    aspects.py     aspekterna, deras namn och Astro-Seeks orbar
    asteroid_files.py  filnamnen för Swiss Ephemeris asteroidfiler
    datafiles.py   läsning av datafiler med kontroll av SHA-256
    text.py        reducering av namn till säkra tecken
    timezones.py   lokal tid till UTC med en egen tidszonskatalog
  calendar\        händelsekalendern
    cli.py         kommandoraden och felkoderna
    grid.py, search.py, events.py, checks.py
    geo.py, eclipse_geo.py
    output_md.py, output_html.py, output_ics.py
  natal_app.py     startar natalappen (python -I -m astrocal.natal_app --data DATA)
  natal\           natalappen AstroNatal (under arbete)
    app.py         start: självtester, ortsindex, server, webbläsare
    server.py      lokal webbserver på 127.0.0.1 med nyckel och härdning
    api.py         validering och beräkning bakom slutpunkterna
    places.py      ortssökning i GeoNames
    chart.py       positioner, hus och punkter
    aspects.py     aspekter: orb, applicerande eller separerande, Astro-Seeks ordning och namn
    asteroids.py   asteroider ur data\asteroids.csv, med status för rader utan position
    export.py      nedladdning som HTML och som text i astro-seeks format
    rules.py       faktaarkets regler (R1–R23) som namngivna konstanter, RULES_VERSION
    stations.py    närmaste station för Merkurius–Pluto och Chiron (R5)
    factsheet.py   faktaarket i Markdown: reglerna tillämpade på en beräkning
    selftest.py    självtester vid start
    static\        index.html, app.js, app.css, icon.png (flik- och sidhuvudikon)
tests\
  core\, calendar\, natal\   tester per del
  natal\fixtures\            referensfiler från astro-seek (versionshanteras)
  natal\astroseek.py         jämförelseregeln mot astro-seek, med gränsfall
  skill\                     kontrollskripten i skill\, med påhittade texter i fixtures\
  test_security.py           regler för hela paketet
skill\skriva-horoskopsrapport\   underlag till en skill utanför appen; importerar inte astrocal
  SKILL.md, reference\, examples\   skillens text
  bestallning.md     mallen för en beställning
  scripts\           kontroll av faktaark, beställning och färdig text (egen README.md)
tools\
  verify\            breda prövningar som körs för hand
  extract_zoneinfo.py  packar upp tidszonskatalogen ur Ubuntus tzdata-paket (Python 3.14 eller senare)
  checksums.py       skriver kontrollsummelistan för natalappens datafiler till en ny fil
  asteroid_list.py   skriver data\asteroids.csv ur seasnam.txt och astro-seeks lista
docs\
  natal-steg-2-3.md  specifikationen för aspekter och asteroider
  natal-faktaark.md  specifikationen för faktaarket (regelversion 1)
data\              datafiler; geonames\ och zoneinfo\ hämtas för hand och versionshanteras
                   inte, medan ephe\, checksums.sha256 och asteroids.csv versionshanteras
```

Beroenden får bara gå nedåt: `core` använder ingenting från `calendar` eller
den kommande `natal`, och de två programmen använder aldrig varandra. Kod flyttas
till `core` först när båda programmen behöver den.

## Säkerhet

- Programmen ansluter aldrig till nätverket. Ett test går igenom varje fil i
  paketet och kontrollerar att ingen nätverkskod finns, att bara natalappens
  servermodul får använda `http.server`, att bara `core\ephemeris.py`
  använder Swiss Ephemeris och att beroendena mellan delarna går åt rätt håll.
- Det enda beroendet är fäst med kontrollsumma.
- Kalenderns datafiler kontrolleras mot sina kontrollsummor och tolkas bara med
  `json`. Natalappens datafiler kontrolleras mot `data\checksums.sha256` och
  tolkas ur exakt de byte som kontrollerades. Namn ur datafilerna reduceras
  till säkra tecken innan de når utdata.
- Natalappens server lyssnar bara på 127.0.0.1. Varje start ger en ny slumpad
  nyckel på 256 bitar, som måste stå först i adressen. Servern kontrollerar
  `Host`, `Origin`, `Content-Type` och `Sec-Fetch-Site` (anrop från andra
  webbplatser eller andra lokala servrar avvisas även med rätt nyckel), tar
  emot högst 4 kB per anrop och högst 32 anslutningar samtidigt, och loggar
  aldrig det användaren matar in.
- Att nyckeln står i adressen strider mot ASVS 5.0 krav 14.2.1. Det är ett
  medvetet val i specifikationen: nyckeln gäller bara så länge appen körs, och
  `Referrer-Policy: no-referrer` hindrar att den skickas vidare.
- Swiss Ephemeris läser annars filen `swe_deltat.txt` från sin sökväg, vilket i
  tysthet kan ändra alla tider. Sökvägen fästs därför vid paketets egen katalog,
  och miljövariabeln `SE_EPHE_PATH` ignoreras.
- Kör alltid från projektmappen och se till att bara du kan skriva i den, eftersom
  Python söker moduler i den aktuella katalogen först.
- Webbsidan har en säkerhetspolicy som bara tillåter sidans egen stil och skript
  och stoppar all nätverkstrafik. Natalappens policy kräver dessutom Trusted
  Types, så att webbläsare som stöder det vägrar all kod som tolkar text som HTML.

### Komponenter i AstroNatal

| Komponent | Version | Fäst med |
|---|---|---|
| Python, inbäddningsbart paket för Windows | 3.11.9, amd64 | SHA-256 i `tools\build_release.py` |
| pyswisseph med Swiss Ephemeris | 2.10.3.2, cp311 win_amd64 | SHA-256 i `requirements.txt` |
| Tidszonsdata, Ubuntus paket | tzdata 2026e-0ubuntu0.24.04.1 | SHA-256 i `tools\extract_zoneinfo.py` |
| GeoNames | `cities1000.zip`, `admin1CodesASCII.txt`, `countryInfo.txt` | `data\checksums.sha256` |
| Efemeridfil för Chiron, Ceres, Pallas, Juno, Vesta och Pholus | `seas_18.se1`, Astrodienst 2026-05-26 (DE441), GitHub aloistr/swisseph commit `cae9ecd4` | `data\checksums.sha256` |
| Fixstjärnekatalog (faktaarket R23) | `sefstars.txt`, GitHub aloistr/swisseph commit `e28c2653`, SHA-256 a9e3fbc1… | `data\checksums.sha256` och `astrocal\natal\selftest.py` |
| Asteroidfiler | 177 korta filer `ephe\astN\…s.se1` från ephe.scryr.io (bilaga B i `docs\natal-steg-2-3.md`), versionshanterade | `data\checksums.sha256` |
| Asteroidlistan | `data\asteroids.csv`, skriven av `tools\asteroid_list.py` | `data\checksums.sha256` |
| Swiss Ephemeris namnlista (bara för verktyget) | `seasnam.txt`, SHA-256 6b2fce23… | argument till `tools\asteroid_list.py` |

Python 3.11.9 får inga fler rättningar som färdigt Windowspaket; se
`packaging\README.txt`.

## Kända begränsningar

- Länder vid solförmörkelser bestäms bara av centrumlinjen. Länder som bara nås av
  totalitetsbandets kant listas inte; centrumlinjen 2026‑08‑12 passerar till
  exempel ungefär 34 km väster om Island.
- Korta glapp med öppet hav vid kusterna (under 25 km) visas inte i banan; de beror
  på att landsgränserna och havsområdena inte möts exakt.
- Gränserna är noggranna till ungefär 1 km, och skillnaden mellan geodetisk och
  geocentrisk latitud ignoreras vid månförmörkelser.
- Vändningar för de yttre planeterna kan skilja några minuter mellan olika efemerider.
- AstroNatal mot Astro-Seek: asteroiden Enterprise (9777) i referensdiagrammet
  ligger 0,1″ över en minutgräns och visas som 28°54′ i stället för Astro-Seeks
  28°53′. Lysithea har ingen numrerad småplanet som motsvarar Astro-Seeks
  position och visas som "not computed".

## Licenser

- pyswisseph och Swiss Ephemeris, även efemeridfilerna i `data\ephe\` från
  Astrodienst AG: GNU Affero General Public License v3 (`LICENSES\AGPL-3.0.txt`).
  Villkoren gäller om programmet sprids vidare eller används som nättjänst.
- Natural Earth: allmän egendom.
# Astro
# Astro
