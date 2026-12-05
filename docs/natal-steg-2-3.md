# AstroNatal, steg 2 och 3: aspekter och asteroider

Status: **frågorna F1–F7 är besvarade (avsnitt 6), och steg 2 och 3 är
byggda.** Öppet är bara det som härleds ur referensfilerna A och B (1.5):
var Fortune–Vertex står och Vertexblockets regler. Det görs när filerna
finns i repot.

Facit är Astro-Seeks export av referensdiagrammet 1970-01-01 00:00
Europe/Stockholm (`selftest.REFERENCE_UTC`, `REFERENCE_LAT`, `REFERENCE_LON`):

- `tests/natal/fixtures/astroseek_1970_natal.txt` (aspekterna),
- `tests/natal/fixtures/astroseek_1970_asteroids.csv` (asteroiderna).

För de delar av ordningen som referensdiagrammet inte visar (1.5) tillkommer
två exporter med påhittade födelsedata, som levereras och sparas exakt som de
kom:

- `tests/natal/fixtures/astroseek_2000a_natal.txt` (A): 2000-01-07 13:00
  Stockholm, dagfödd, Fortune trigon Vertex 0°13′;
- `tests/natal/fixtures/astroseek_2000b_natal.txt` (B): 2000-01-14 02:00
  Stockholm, nattfödd, Fortune sextil Vertex 0°04′.

Astro-Seeks Stockholm har samma koordinater som `selftest`: med dem gav
referensdiagrammet identiska axlar mot Astro-Seek (belagt). Med de
koordinaterna ger vår kod samma sak som uppgifterna ovan: A är dagfödd med
Fortune–Vertex 120,2312° (trigon, 0°13′), och B är nattfödd med 60,0829°
(sextil, 0°04′).

Allt nedan är härlett ur dessa två filer, ur koden i repot, ur Swiss
Ephemeris källkod (version 2.10.03, den som ingår i pyswisseph 2.10.3.2) och
ur kontrollräkningar som beskrivs i avsnitt 5. Där filerna inte visar ett
beteende står det uttryckligen, tillsammans med ett förslag.

---

## 1. Steg 2: aspekter

### 1.1 Punkter

Sun, Moon, Mercury, Venus, Mars, Jupiter, Saturn, Uranus, Neptune, Pluto,
Node (M), Lilith (M), Chiron, Fortune, Vertex, ASC, DSC, MC och IC.
Node (T) och Lilith (T) ingår inte.

### 1.2 Aspekter och orbar

De fem stora aspekterna ur `core/aspects.py`. Orbgränserna läggs som
namngivna konstanter i samma modul:

| Konstant | Värde | Gäller |
|---|---|---|
| `ORB_MAJOR` | 7°00′ | konjunktion, kvadrat, trigon, opposition |
| `ORB_MAJOR_LUMINARY` | 10°00′ | desamma när Sun eller Moon ingår |
| `ORB_SEXTILE` | 4°00′ | sextil |
| `ORB_SEXTILE_LUMINARY` | **5°30′** | sextil när Sun eller Moon ingår |

Källa: Astro-Seeks FAQ om aspektorbar (astro-seek.com/faq?question=31):
standardorben för sextil är 4°00′ och utökas med 1°30′ till 5°30′ om Sun
eller Moon ingår. FAQ:n ger ett exempel: Sun sextil Mars med orb 5°30′01″
visas inte, men med 4°00′01″ visas den.

Referensfilen stämmer med 5°30′ och utesluter andra värden. North Node
Sextile Sun (5°10′) finns med, medan Moon sextil Lilith (7°24′) och Sun
sextil Jupiter (7°47′) saknas. Gränsen ligger alltså mellan 5°10′ och 7°24′.
En äldre version av FAQ:n med 6°00′ och 7°30′ för de stora aspekterna
motsägs av Sun Trine Saturn med orb 8°03′ och används inte.

- **Gränsen är inklusiv och jämförs med det exakta värdet:** orb ≤ gräns.
  Den trunkerade orben jämförs aldrig, eftersom FAQ:ns exempel med 5°30′01″
  annars skulle räknas in.
- ASC, DSC, MC och IC aspekterar inte varandra.
- Ett par kan bara få en aspekt. Två gränser är tillsammans högst 20°
  (10° + 10°), och de närmaste aspekterna ligger 30° isär (sextil och
  kvadrat, kvadrat och trigon).

### 1.3 Orb

`sep = |difference(a, b)|` i [0°, 180°] och `orb = |sep − vinkel|`. Orben
visas trunkerad till bågminut med `core/angles.truncate_dms`.

### 1.4 Applicerande eller separerande

**Definition:** en aspekt är applicerande om orben minskar med tiden. Det
räknas ut som orbens tidsderivata, med varje punkts egen hastighet:

```
s     = difference(b, a)                 # med tecken, (−180°, 180°]
d_sep = sign(s) · (v_b − v_a)            # sep:s ändring per dygn
d_orb = sign(sep − vinkel) · d_sep
Applying  om d_orb < 0, annars Separating
```

Hastigheterna är de som `chart.py` redan räknar fram, även den numeriska
hastigheten för ASC, DSC, MC, IC, Fortune och Vertex (±1 minut).

**Mars–MC och Mars–IC.** Med den här definitionen ger alla 64 aspekter samma
resultat som filen, även Mars–MC och Mars–IC. Värdena är:

- Mars 342,205178°, 0,7458°/dygn. MC 102,196109°, 333,96°/dygn.
- MC − Mars = 119,990931°: trigonen är 0,544′ från exakt, och den trunkerade
  orben blir 0°00′.
- MC rör sig framåt 333°/dygn, så avståndet växer mot 120° och når det på
  cirka 2,3 sekunder. Orben minskar, alltså "Applying". För IC är
  Mars − IC = 60,009069°, alltså 60° + 0,544′. IC rör sig snabbare än Mars,
  så avståndet minskar mot 60°, och även den aspekten är "Applying".

Testerna låser definitionen ovan och kontrollerar uttryckligen Mars–MC och
Mars–IC.

Om `d_orb` är exakt 0 skrivs "Separating". Det är **ej belagt** hos
Astro-Seek och märks så i koden och i testerna (beslut F5).

### 1.5 Ordning och namn i textexporten

Härlett ur referensfilen. Varje rad har formatet

```
{A} {Aspekt} {B} (Orb: {g}°{mm}’, {Applying|Separating})
```

med U+2019 som minuttecken, som i resten av exporten.

**Avsnittet "Planet aspects:"** innehåller par där båda punkterna är Sun
till Pluto. A är den som kommer först i ordningen Sun, Moon, Mercury, …,
Pluto. Raderna sorteras efter A och sedan efter B.

**Avsnittet "Other aspects:"** innehåller alla övriga par. Raderna står i
block efter huvudpunkten A, i ordningen:

> Ascendant, DSC, MC, IC, North Node, Lilith, Chiron, Fortune, Vertex

Inom blocket sorteras raderna efter B i ordningen:

> Sun … Pluto, Node, Lilith, Chiron, [Fortune, Vertex], Ascendant, MC, IC, DSC

Lägg märke till att axlarna står i ordningen ASC, DSC, MC, IC som
huvudpunkter men ASC, MC, IC, DSC som partner. Det syns i Fortune-blocket.

**Vilken punkt som blir huvudpunkt** i ett par där ingen är en planet:

| Par | Huvudpunkt | Belägg i filen |
|---|---|---|
| axel – Node/Lilith/Chiron | axeln | ASC–Chiron, DSC–Lilith, DSC–Chiron, MC–Node, IC–Node |
| Node/Lilith/Chiron sinsemellan | den som står först (Node, Lilith, Chiron) | Lilith–Chiron |
| Fortune/Vertex – axel | Fortune/Vertex | Fortune–ASC, –MC, –IC, –DSC |
| Fortune/Vertex – Node/Lilith/Chiron | Fortune/Vertex | Fortune–Chiron |
| Fortune – Vertex | härleds ur A och B | – |

Vertex förekommer i referensdiagrammet bara mot Sun och Moon. Var
Fortune–Vertex står, vilka partner Vertexblocket har och i vilken ordning,
härleds ur A och B. Båda har Vertex mot Node, Chiron, MC, IC och planeter.
Även den övriga ordningen kontrolleras mot A och B. Resultatet förs in här
innan koden skrivs. Säger A och B emot något i tabellerna ovan gäller A och B,
och skillnaden redovisas.

**Tills A och B finns** (provisoriskt, märkt `OPEN` i `natal/aspects.py`):
Vertex följer samma regler som Fortune och kommer efter Fortune, alltså
"Fortune {aspekt} Vertex" i Fortuneblocket mellan Chiron och Ascendant.
Testerna mot A och B hoppas över med ett meddelande tills filerna finns.

**Namn** beror på var i raden punkten står:

| Punkt | Som A | Som B | Bland positionerna |
|---|---|---|---|
| ASC | Ascendant | Ascendant | ASC |
| DSC, MC, IC | DSC, MC, IC | DSC, MC, IC | – |
| Node (M) | North Node | **Node** | North Node |
| Lilith (M) | Lilith | Lilith | Lilith |
| Chiron, Fortune, Vertex | oförändrat | oförändrat | oförändrat |
| Sun … Pluto | oförändrat | oförändrat | oförändrat |

**Placering:** efter "House positions:" och före "Planet speed:". Varje
avsnitt inleds med en tom rad, som i filen. Ett avsnitt utan aspekter skrivs
med rubrik men utan rader. Det är **ej belagt** och märks så (beslut F4).

### 1.6 HTML, API och gränssnitt

- **API:** `result["aspects"] = {"planet": [...], "other": [...]}`, där
  varje rad är `{"a", "aspect", "b", "orb", "applying"}`. `a` och `b` är
  punktnamnen som i textexporten, `orb` är trunkerad text ("0°03′") och
  `applying` är ett booleskt värde.
- **HTML-export:** avsnittet "Aspects" med två tabeller, "Planet aspects"
  och "Other aspects". Kolumnerna är Point, Aspect, Point, Orb och Motion,
  och allt är escapat som i dag.
- **Gränssnitt:** fliken **Aspects** mellan Houses och Export, med samma
  `fillTable` och samma stil. `clearData` tömmer även den nya tabellen.

### 1.7 Kodplats

- `core/aspects.py`: orbkonstanterna och `orb_limit(aspect, luminary)`.
- `natal/aspects.py` (ny): `match`, punktlistan, uteslutningen av axel mot
  axel, applicerande eller separerande samt ordningen och namnen i 1.5.
  `match` ligger här och inte i kärnan, eftersom bara natalappen använder den
  (regeln i `core/__init__.py`).
- Kalendern använder `ASPECTS` som i dag och påverkas inte.

### 1.8 Jämförelseregel mot Astro-Seek (beslut F3)

Gäller all jämförelse med Astro-Seek i testerna: positioner, hus,
aspektorbar och asteroider.

- Strängen ska vara identisk.
- **Undantag för värden:** om vårt otrunkerade värde ligger högst 1″ från
  en minutgräns godtas också minuten **på andra sidan just den gränsen**,
  aldrig åt andra hållet. Exempel: 28°54′00,1″ godtar 28°54′ och 28°53′,
  men inte 28°55′; 28°53′59,5″ godtar 28°53′ och 28°54′, men inte 28°52′.
  Raden redovisas då automatiskt som **gränsfall**, med vårt värde,
  Astro-Seeks värde och avståndet till gränsen. Testet skriver listan till
  stderr och misslyckas inte på den.
- **Undantag för aspekter:** en aspekt vars exakta orb ligger högst 1″ från
  orbgränsen får saknas hos den ena parten och finnas hos den andra. Den
  redovisas som gränsfall och fäller inte testet. Ordningen bland de övriga
  raderna ska vara identisk.
- Grader jämförs som minuter räknade från 0° Aries (modulo 360° · 60), så
  att undantaget även gäller över en teckengräns, till exempel 0°00′00,5″
  Aries mot 29°59′ Pisces. Övriga fält (tecken, R, hus, aspekttyp, Applying
  eller Separating) ska vara identiska. En skillnad i tecken godtas bara när
  den följer av undantaget över teckengränsen.
- Regeln är en hjälpfunktion som alla jämförelsetester använder. Det finns
  ingen undantagslista per rad.

Enterprise (0,10″ från gränsen) blir därmed ett gränsfall och godtas.

### 1.9 Acceptans och tester

1. Referensdiagrammet ger exakt de 64 raderna i filen, i samma ordning och
   med samma avsnittsrubriker, enligt jämförelseregeln i 1.8. Inga andra
   rader förekommer. Samma gäller A och B, med alla deras aspektrader.
   Kräver `data/ephe/seas_18.se1` och hoppas annars över med ett meddelande.
   Saknas A eller B hoppas just de testerna över med ett meddelande.
2. Enhetstester som inte behöver datafiler:
   - orb exakt på gränsen (till exempel 0° och 97° ger kvadrat med 7°00′)
     räknas in, medan 7° + 1e‑9 inte gör det; motsvarande för 10°, 4° och
     5°30′;
   - aspekter över 0°/360° (359° mot 1°, 355° mot 65°);
   - ljus mot punkt (Sun–Chiron kvadrat 9°50′ räknas in, Mercury–Chiron
     inte);
   - axel mot axel ger ingen rad (ASC–MC kvadrat inom orb);
   - applicerande eller separerande i alla fyra kombinationerna av tecken,
     samt för opposition nära ±180°;
   - huvudpunkt, ordning och namn enligt tabellerna i 1.5.
3. Självtestet vid start kontrollerar fyra referensaspekter: Sun Square Moon
   (0°03′, Separating), MC Trine Mars (0°00′, Applying), Chiron Square Sun
   (7°35′, Separating, ljusorb) och Fortune Square Ascendant (0°03′,
   Separating). Det kontrollerar också att antalet är 64.

---

## 2. Steg 3: asteroider

### 2.1 Listan

Referensfilen har **196 rader**, inte 195: den innehåller 195 CRLF, och den
sista raden saknar radslut. Det finns 184 unika namn. Följande namn står mer
än en gång: Apollo och Erato tre gånger var, och Psyche, Eros, Aphrodite,
Casanova, Felicitas, Lachesis, Parvati och Siva två gånger var (beslut F2).

**Grupperna** är härledda ur filen. Grupp 1 har en fast ordning. I alla andra
grupper står namnen i bokstavsordning, så en ny grupp börjar där
bokstavsordningen bryts. Det ger exakt 14 grupper:

| Grupp | Rader | Antal | Första – sista namn | Namn |
|---|---|---|---|---|
| 1 | 1–7 | 7 | Ceres … Lilith | Group 1 |
| 2 | 8–39 | 32 | Adonis … Valentine | Group 2 |
| 3 | 40–50 | 11 | Aphrodite … Nymphe | Group 3 |
| 4 | 51–57 | 7 | Academia … Varuna | Group 4 |
| 5 | 58–70 | 13 | Abundantia … Silver | Group 5 |
| 6 | 71–91 | 21 | Apollo … Vulcan | Group 6 |
| 7 | 92–109 | 18 | Angel … Siva | Group 7 |
| 8 | 110–112 | 3 | Amalthea … Tyche | Group 8 |
| 9 | 113–122 | 10 | Aegle … Panacea | Health (belagt) |
| 10 | 123–126 | 4 | Bella … Sirene | Group 10 |
| 11 | 127–142 | 16 | Ate … Sisyphus | Negative (belagt) |
| 12 | 143–147 | 5 | Antigone … Hestia | Group 12 |
| 13 | 148–151 | 4 | Atropos … Moira | Group 13 |
| 14 | 152–196 | 45 | Achilles … Voskovec-Werich | Group 14 |

Gruppernas slutliga namn finns inte i filen. Tills vidare heter de
"Group 1"–"Group 14", utom de två som är belagda: 9 = Health och
11 = Negative. Namnen fylls i senare direkt i `data/asteroids.csv`
(beslut F1). Gränserna ovan är bekräftade.

### 2.2 `data/asteroids.csv`

UTF-8, LF, med rubrikraden
`group,group_name,order,astroseek_name,mpc_number,source,path`. Filen har en
rad per rad i referensfilen (196) och versionshanteras. Den fästs i
`data/checksums.sha256` och läses med `datafiles.read_file`, alltså ur exakt
de byte som kontrollerades.

- `source` är `seas_18` (Ceres, Pallas, Juno, Vesta, Pholus), `file`
  (alla övriga) eller `none` (ingen kandidat, se 2.3).
- `path` är relativ till datamappen, till exempel `ephe/ast0/se00433s.se1`,
  `ephe/seas_18.se1` för seas_18 och tom för `none`.
- Appen läser filen strikt: exakt sju kolumner, grupp 1–14, ordning 1–196
  utan luckor, kända värden i `source` och en sökväg som stämmer med
  filnamnsschemat för numret (2.4). Avvikelser stoppar starten som ett
  självtestfel, eftersom filen är fäst och versionshanterad.
- Namnen går genom `core/text.safe_name` innan de når utdata.

### 2.3 `tools/asteroid_list.py`

```
python -I tools/asteroid_list.py --seasnam vendor/seasnam.txt \
    --sha256 6b2fce23dc3005169d9e38e6e230f2aad126adcf8a4c60863cd11d7a98200e99 \
    --astroseek tests/natal/fixtures/astroseek_1970_asteroids.csv \
    --out data/asteroids.csv.new
```

- Läser `seasnam.txt` med `datafiles.read_file` och kontrollerar SHA-256.
  Formatet är `NNNNNN  Namn` (sex siffror, två blanksteg och namn, ASCII).
  En rad i annat format avbryter körningen.
- Gruppindelningen (namn och antal) är en tabell i verktyget, och den
  kontrolleras mot bokstavsordningen i Astro-Seek-filen.
- Ett namn matchas mot exakt ett nummer, med skiftläget som det är. Om ett
  namn har noll eller flera träffar och inte står i undantagstabellen
  avbryts körningen.
- Undantagstabellen innehåller både numret och namnet i `seasnam.txt`.
  Verktyget kontrollerar att numret har just det namnet:

| Astro-Seek | Nummer | Namn i seasnam.txt | Belägg |
|---|---|---|---|
| Hygeia | 10 | Hygiea | position identisk |
| Michaelangelo | 3001 | Michelangelo | position identisk |
| DancingAngel | 37530 | Dancingangel | position identisk |
| Vulcan | 4464 | Vulcano | position identisk |
| Cleopatra | 216 | Kleopatra | position identisk (Sagittarius 13°21′) |
| Kali | 4227 | Kaali | position identisk (Aquarius 19°58′) |
| Lysithea | – | – | ingen kandidat: `source=none` |

  "Dancingangel" (037530) **finns** i den `seasnam.txt` du angav, men med
  litet a, så den exakta jämförelsen missar den. Cleopatra och Kali
  uppfyller din regel om en kandidat inom 1′: båda ger exakt referensfilens
  tecken och minut.

  Lysithea har ingen kandidat. Ingen numrerad småplanet heter så, och
  `seasnam.txt` har bara Lysistrata (897), Lysippus (5984) och Elysiasegal
  (17795). Jupiters måne kan det inte vara: Jupiter står i Scorpio 2°, och
  Astro-Seek anger Cancer 14°27′ R. Raden visas därför som **"not
  computed"**.
- Verktyget importerar bara `astrocal.core`, öppnar ingen
  nätverksanslutning och skriver aldrig över en befintlig fil, precis som
  `tools/checksums.py`. Det räknar inga positioner. Undantagen verifieras av
  acceptanstestet.
- De 177 exakta namnen och de 6 undantagen ger 183 numrerade objekt.
  Ceres–Vesta och Pholus tas ur seas_18, och Cleopatra delar fil med
  Kleopatra. Resultatet blir **177 unika asteroidfiler**.

### 2.4 Beräkning och filnamn

**Filnamnsschemat** är kontrollerat i Swiss Ephemeris 2.10.03
(`swephlib.c: swi_gen_filename` och `sweph.c`, sökningen efter fil). För
asteroid N provar biblioteket i tur och ordning:

1. `ast{N//1000}/se{N:05d}.se1` (lång fil), för N > 99 999
   `ast{N//1000}/s{N:06d}.se1`;
2. samma namn med `s` före punkten (kort fil): `se00433s.se1`,
   `s136199s.se1`;
3. det långa namnet direkt i `ephe/` (utan `astN/`).

Vi använder de **korta filerna**. De täcker 1500/1800–2100, är 30–270 kB
och väger 17 MB tillsammans, medan de långa väger 0,3–2 MB styck. Exempel
över 99 999: Haumea `ast136/s136108s.se1`, Eris `ast136/s136199s.se1`,
Makemake `ast136/s136472s.se1`, Atira `ast163/s163693s.se1` och Jobse
`ast215/s215463s.se1`.

Eftersom biblioteket provar flera namn räcker inte returflaggorna, och inte
heller vetskapen om att *någon* fil öppnades. Därför utökas
`core/ephemeris.py`:

- `file_body_position` får en variant som efter anropet, fortfarande under
  `LOCK`, läser `swe.get_current_file_data(fno)` (fno 2 för seas_18, 3 för
  övriga asteroider). Den returnerar longitud, hastighet, **sökvägen till den
  fil som faktiskt lästes** och filens start- och slutdatum.
- Appen kräver att sökvägen är exakt `ephe/<path>` ur `asteroids.csv`
  (normaliserad med `os.path.normcase` och `abspath`). Annars blir raden ett
  fel och inget värde visas.
- Konstanterna `AST_OFFSET`, `CERES`, `PALLAS`, `JUNO`, `VESTA` och `PHOLUS`
  exporteras därifrån.

**Täckning:** filens intervall ska omfatta 1900-01-01 00:00 UT till
2100-01-01 00:00 UT, det vill säga hela gränsen i `api.py`. Kontrollen
görs vid varje beräkning med det start- och slutdatum som returneras. Om en
fil inte täcker intervallet blir raden "file does not cover 1900–2099" och
inget värde visas. Alla 177 kontrollerade filer täcker intervallet: den
senaste starten är 1800-01-01 och det tidigaste slutet 2100-02-23.

**Rader och status:**

| Status | Visas som | När |
|---|---|---|
| `ok` | tecken, grad, R, hus | – |
| `file missing` | "file missing" | filen finns inte (`EphemerisFileMissing`) |
| `not computed` | "not computed" | `source=none` (Lysithea) |
| `out of range` | "file does not cover 1900–2099" | se ovan |
| `wrong file` | "wrong ephemeris file" | biblioteket läste en annan fil än den angivna |
| `error` | "could not be computed" | annat fel från Swiss Ephemeris, till exempel en skadad fil |

En fil som inte står i `data/checksums.sha256` öppnas aldrig: raden blir
"file missing" utan anrop till Swiss Ephemeris. En rad försvinner aldrig.
En saknad fil stoppar inte appen.
`selftest._is_optional` behålls oförändrad.

**Filhandtag:** Swiss Ephemeris har *ett* fack för övriga asteroider
(`fidat[3]`) och stänger föregående fil när nästa öppnas. Antalet öppna
filer växer alltså inte med antalet asteroider. Serverns befintliga
`release_thread` stänger facket när tråden slutar. Ett test räknar öppna
filhandtag före och efter en hel beräkning i en tråd följd av
`release_thread`. Testet körs på Linux via `/proc/self/fd` och hoppas över
på Windows.

**Tid:** hela beräkningen av 196 rader tog 9 ms i min miljö. Ett test kräver
under 1 s.

### 2.5 Utdata

- **Text:** efter "Planet speed:" följer en tom rad, rubriken `Asteroids:`
  och sedan raderna `Namn,Tecken,G°MM’[,R]` med CRLF. Raderna mellan
  rubriken och nästa tomma rad, eller filens slut, sammanfogade med CRLF, är
  byte för byte lika med referensfilen. Hus visas inte. Rader utan värde
  skrivs `Namn,not computed`, `Namn,file missing` och så vidare. Noten om
  polcirkeln står kvar sist.
- **API:** `result["asteroids"]` är en lista med grupper:
  `{"group", "name", "rows": [{"name", "sign", "degree", "retrograde",
  "house", "status"}]}`.
- **HTML-export:** avsnittet "Asteroids" med en tabell per grupp under en
  grupprubrik. Kolumnerna är Name, Sign, Degree, R och House.
  Provenienstexten nämner asteroidfilerna.
- **Gränssnitt:** fliken **Asteroids** mellan Aspects och Export, med en
  rubrik och en tabell per grupp. Rader utan värde visas med status i stället
  för position.

### 2.6 Självtest

- `asteroids.csv` läses och valideras (2.2). Fel stoppar starten.
- Ceres, Pallas, Juno, Vesta och Pholus ur seas_18 räknas för
  referensdiagrammet och jämförs med referensvärdena, till exempel Ceres
  Aquarius 21°06′ och Vesta Leo 26°07′ R. Filen är obligatorisk.
- För asteroidfiler som finns kontrolleras att rätt fil lästes och att den
  täcker intervallet. Fel visas som en notering vid start, inte som stopp,
  och raden får motsvarande status.

### 2.7 Acceptans

1. Med filerna på plats ger referensdiagrammet 196 rader. Varje rad utom
   Lysithea, som är "not computed", stämmer med referensfilen enligt
   jämförelseregeln i 1.8. Gränsfall redovisas automatiskt; i dag är det
   Enterprise.
2. Utan asteroidfiler visar varje `file`-rad "file missing", och appen
   startar.
3. En hel beräkning tar under 1 s.
4. Testerna som kräver filerna hoppas över med ett meddelande om dem, på
   samma sätt som de befintliga testerna.

---

## 3. Paket, dokumentation och kontrollsummor

- `data/checksums.sha256`: raden för `asteroids.csv` läggs till när filen
  finns. Efter att du har lagt in asteroidfilerna kör du
  `python -I tools/checksums.py data data/checksums.sha256.new` som vanligt.
- `tools/build_release.py`: `ephe/` kopieras redan i sin helhet, alltså även
  `astN/`. Nytt är att `asteroids.csv` kontrolleras och kopieras.
- README.md: avsnitten Struktur och Datafiler samt komponenttabellen
  (asteroidfilerna, `seasnam.txt` för verktyget). `packaging/README.txt`:
  flikarna Aspects och Asteroids och vad "file missing" betyder.

---

## 4. Datafiler att hämta

**astro.com har lagt ned sin ftp-katalog.** Adressen
`https://www.astro.com/ftp/swisseph/ephe/` hänvisar nu till GitHub
(aloistr/swisseph), till `https://ephe.scryr.io/ephe/` och till Dropbox. På
GitHub finns inga `astN`-mappar. På ephe.scryr.io finns de, och där har
filerna datum från 2026, så de byts ut ibland.

**ephe.scryr.io är en tredjepartsspegel,** inte Astrodienst. Filernas äkthet
kontrolleras därför på två sätt: med kontrollsummorna i bilaga B och
`data/checksums.sha256`, och genom att positionerna jämförs med Astro-Seek i
acceptanstestet.

**Rutin (beslut F7):** bilaga B är referensen. Du hämtar filerna och jämför
med `tools/checksums.py`.

- Är de identiska med bilaga B fäster du dem.
- Skiljer de sig görs ingenting automatiskt. Acceptanstestet körs med de nya
  filerna. Bara om det går igenom fästs de, och bilaga B uppdateras.

`seas_18.se1` behåller a2cd8fc3… (commit cae9ecd4).

Lägg filerna så här, 177 filer i 23 mappar under `data/ephe/`:

```
ast0 ast1 ast2 ast3 ast4 ast5 ast6 ast7 ast8 ast9 ast10 ast11 ast13
ast20 ast28 ast33 ast37 ast39 ast50 ast90 ast136 ast163 ast215
```

Bilaga B listar varje fil med den SHA-256 jag har verifierat.

**seas_18.se1:** den fästa versionen (a2cd8fc3…, 223 004 byte) är GitHub-
versionen från commit `cae9ecd4` (2026-05-29, "latest DE441 se1 and se3
files with small fixes at file transitions"). Dess rubrik lyder "Created for
Astrodienst in Switzerland 2026/05/26, based on JPL Ephemeris DE441".
Versionen på GitHub i dag är från commit `bab4682a` (2026-11-21,
"compressed ephemeris update"), är skapad 2026/11/18 och är 240 041 byte
(911a60ed…). Kontrollsumman är inte ändrad.

---

## 5. Hur detta är kontrollerat

I en separat miljö utanför repot (scratchpad) med pyswisseph 2.10.3.2:

- `seasnam.txt` hämtades från GitHub. Dess SHA-256 är exakt den du angav
  (6b2fce23…).
- `seas_18.se1` från commit `cae9ecd4` har exakt den fästa SHA-256.
- De 177 korta asteroidfilerna hämtades från ephe.scryr.io. Inget lades i
  `data/` i repot.
- Med dem stämmer alla 64 aspekter, och 194 av 196 asteroidrader är
  identiska. Undantagen är Lysithea (inte räknad) och Enterprise.
- Marginalerna är små. Avståndet till närmaste minutgräns är 0,10″ för
  Enterprise, 0,21″ för Phocaea och 0,31″ för Lust. En annan filversion kan
  alltså vända en rad. Använd därför filerna med kontrollsummorna i bilaga B.
- Kontrollen av vilken fil som lästes (2.4) prövades med en äkta lång fil,
  `ast0/se00433.se1` från ephe.scryr.io, bredvid den korta. Swiss Ephemeris
  läste den långa, och raden för Eros blev "wrong ephemeris file". En kort
  fil som döpts om till det långa namnet avvisar biblioteket självt, med
  meddelandet "Ephemeris file name 'se00433.se1' wrong". Raden blir då
  "could not be computed", vilket ett test kontrollerar.
- Under bygget av steg 2 och 3 kopierades filerna tillfälligt till
  `data/ephe/`, som git ignorerar, för att köra testerna. Kopiorna togs bort
  efteråt. Hela testsviten (296 tester) gick igenom; det enda gränsfallet
  var Enterprise.

---

## 6. Beslut

- **F1.** Gruppnamnen är "Group 1"–"Group 14" tills vidare, med 9 = Health
  och 11 = Negative. Namnen fylls i senare i `data/asteroids.csv`.
  Gränserna i 2.1 stämmer.
- **F2.** 196 rader.
- **F3.** Ingen undantagslista per asteroid. I stället gäller en allmän
  jämförelseregel med gränsfall (1.8). Lysithea står kvar som "not
  computed".
- **F4.** Fortune–Vertex och Vertexblocket härleds ur referensfilerna A och
  B (1.5). Ett tomt avsnitt skrivs med rubrik och märks "ej belagt".
- **F5.** Om `d_orb` är exakt 0 skrivs "Separating", märkt "ej belagt".
- **F6.** Cleopatra räknas som 216 Kleopatra och Kali som 4227 Kaali.
- **F7.** Bilaga B är referensen. Rutinen står i avsnitt 4.

## Bilaga A. `data/asteroids.csv` i sammandrag

Gruppnamn i filen: "Group N", utom 9 = "Health" och 11 = "Negative" (F1).

| Grupp | Ordning | Astro-Seek-namn | MPC-nummer | Källa | Fil |
|---|---|---|---|---|---|
| 1 | 1 | Ceres | 1 | seas_18 | ephe/seas_18.se1 |
| 1 | 2 | Pallas | 2 | seas_18 | ephe/seas_18.se1 |
| 1 | 3 | Juno | 3 | seas_18 | ephe/seas_18.se1 |
| 1 | 4 | Vesta | 4 | seas_18 | ephe/seas_18.se1 |
| 1 | 5 | Psyche | 16 | file | ephe/ast0/se00016s.se1 |
| 1 | 6 | Eros | 433 | file | ephe/ast0/se00433s.se1 |
| 1 | 7 | Lilith | 1181 | file | ephe/ast1/se01181s.se1 |
| 2 | 8 | Adonis | 2101 | file | ephe/ast2/se02101s.se1 |
| 2 | 9 | Alkeste | 124 | file | ephe/ast0/se00124s.se1 |
| 2 | 10 | Amor | 1221 | file | ephe/ast1/se01221s.se1 |
| 2 | 11 | Anteros | 1943 | file | ephe/ast1/se01943s.se1 |
| 2 | 12 | Aphrodite | 1388 | file | ephe/ast1/se01388s.se1 |
| 2 | 13 | Apollo | 1862 | file | ephe/ast1/se01862s.se1 |
| 2 | 14 | Asmodeus | 2174 | file | ephe/ast2/se02174s.se1 |
| 2 | 15 | Astarte | 672 | file | ephe/ast0/se00672s.se1 |
| 2 | 16 | Boda | 1487 | file | ephe/ast1/se01487s.se1 |
| 2 | 17 | Casanova | 7328 | file | ephe/ast7/se07328s.se1 |
| 2 | 18 | Child | 4580 | file | ephe/ast4/se04580s.se1 |
| 2 | 19 | Cleopatra | 216 | file | ephe/ast0/se00216s.se1 |
| 2 | 20 | Cupido | 763 | file | ephe/ast0/se00763s.se1 |
| 2 | 21 | Daphne | 41 | file | ephe/ast0/se00041s.se1 |
| 2 | 22 | Erato | 62 | file | ephe/ast0/se00062s.se1 |
| 2 | 23 | Eros | 433 | file | ephe/ast0/se00433s.se1 |
| 2 | 24 | Freia | 76 | file | ephe/ast0/se00076s.se1 |
| 2 | 25 | Frigga | 77 | file | ephe/ast0/se00077s.se1 |
| 2 | 26 | Groom | 5129 | file | ephe/ast5/se05129s.se1 |
| 2 | 27 | Hera | 103 | file | ephe/ast0/se00103s.se1 |
| 2 | 28 | Isis | 42 | file | ephe/ast0/se00042s.se1 |
| 2 | 29 | Klytia | 73 | file | ephe/ast0/se00073s.se1 |
| 2 | 30 | Lancelot | 2041 | file | ephe/ast2/se02041s.se1 |
| 2 | 31 | Lysithea |  | none |  |
| 2 | 32 | Penelope | 201 | file | ephe/ast0/se00201s.se1 |
| 2 | 33 | Persephone | 399 | file | ephe/ast0/se00399s.se1 |
| 2 | 34 | Phaedra | 174 | file | ephe/ast0/se00174s.se1 |
| 2 | 35 | Proserpina | 26 | file | ephe/ast0/se00026s.se1 |
| 2 | 36 | Psyche | 16 | file | ephe/ast0/se00016s.se1 |
| 2 | 37 | Sappho | 80 | file | ephe/ast0/se00080s.se1 |
| 2 | 38 | Union | 1585 | file | ephe/ast1/se01585s.se1 |
| 2 | 39 | Valentine | 447 | file | ephe/ast0/se00447s.se1 |
| 3 | 40 | Aphrodite | 1388 | file | ephe/ast1/se01388s.se1 |
| 3 | 41 | Bacchus | 2063 | file | ephe/ast2/se02063s.se1 |
| 3 | 42 | Casanova | 7328 | file | ephe/ast7/se07328s.se1 |
| 3 | 43 | Dejanira | 157 | file | ephe/ast0/se00157s.se1 |
| 3 | 44 | Dionysus | 3671 | file | ephe/ast3/se03671s.se1 |
| 3 | 45 | Erato | 62 | file | ephe/ast0/se00062s.se1 |
| 3 | 46 | Ganymed | 1036 | file | ephe/ast1/se01036s.se1 |
| 3 | 47 | Ishtar | 7088 | file | ephe/ast7/se07088s.se1 |
| 3 | 48 | Lust | 4386 | file | ephe/ast4/se04386s.se1 |
| 3 | 49 | Nessus | 7066 | file | ephe/ast7/se07066s.se1 |
| 3 | 50 | Nymphe | 875 | file | ephe/ast0/se00875s.se1 |
| 4 | 51 | Academia | 829 | file | ephe/ast0/se00829s.se1 |
| 4 | 52 | Destinn | 6583 | file | ephe/ast6/se06583s.se1 |
| 4 | 53 | Enterprise | 9777 | file | ephe/ast9/se09777s.se1 |
| 4 | 54 | Fama | 408 | file | ephe/ast0/se00408s.se1 |
| 4 | 55 | Industria | 389 | file | ephe/ast0/se00389s.se1 |
| 4 | 56 | Jobse | 215463 | file | ephe/ast215/s215463s.se1 |
| 4 | 57 | Varuna | 20000 | file | ephe/ast20/se20000s.se1 |
| 5 | 58 | Abundantia | 151 | file | ephe/ast0/se00151s.se1 |
| 5 | 59 | Atira | 163693 | file | ephe/ast163/s163693s.se1 |
| 5 | 60 | Banks | 13956 | file | ephe/ast13/se13956s.se1 |
| 5 | 61 | Bounty | 3264 | file | ephe/ast3/se03264s.se1 |
| 5 | 62 | Felicitas | 109 | file | ephe/ast0/se00109s.se1 |
| 5 | 63 | Gold | 4955 | file | ephe/ast4/se04955s.se1 |
| 5 | 64 | Lachesis | 120 | file | ephe/ast0/se00120s.se1 |
| 5 | 65 | Makemake | 136472 | file | ephe/ast136/s136472s.se1 |
| 5 | 66 | Midas | 1981 | file | ephe/ast1/se01981s.se1 |
| 5 | 67 | Mony | 7782 | file | ephe/ast7/se07782s.se1 |
| 5 | 68 | Opportunity | 39382 | file | ephe/ast39/se39382s.se1 |
| 5 | 69 | Rockefellia | 904 | file | ephe/ast0/se00904s.se1 |
| 5 | 70 | Silver | 5325 | file | ephe/ast5/se05325s.se1 |
| 6 | 71 | Apollo | 1862 | file | ephe/ast1/se01862s.se1 |
| 6 | 72 | Arachne | 407 | file | ephe/ast0/se00407s.se1 |
| 6 | 73 | Circe | 34 | file | ephe/ast0/se00034s.se1 |
| 6 | 74 | Erato | 62 | file | ephe/ast0/se00062s.se1 |
| 6 | 75 | Euterpe | 27 | file | ephe/ast0/se00027s.se1 |
| 6 | 76 | Hekate | 100 | file | ephe/ast0/se00100s.se1 |
| 6 | 77 | Hephaistos | 2212 | file | ephe/ast2/se02212s.se1 |
| 6 | 78 | Kalliope | 22 | file | ephe/ast0/se00022s.se1 |
| 6 | 79 | Klio | 84 | file | ephe/ast0/se00084s.se1 |
| 6 | 80 | Koronis | 158 | file | ephe/ast0/se00158s.se1 |
| 6 | 81 | Melpomene | 18 | file | ephe/ast0/se00018s.se1 |
| 6 | 82 | Mnemosyne | 57 | file | ephe/ast0/se00057s.se1 |
| 6 | 83 | Musa | 600 | file | ephe/ast0/se00600s.se1 |
| 6 | 84 | Orpheus | 3361 | file | ephe/ast3/se03361s.se1 |
| 6 | 85 | Perdix | 8758 | file | ephe/ast8/se08758s.se1 |
| 6 | 86 | Polyhymnia | 33 | file | ephe/ast0/se00033s.se1 |
| 6 | 87 | Talent | 33154 | file | ephe/ast33/se33154s.se1 |
| 6 | 88 | Terpsichore | 81 | file | ephe/ast0/se00081s.se1 |
| 6 | 89 | Thalia | 23 | file | ephe/ast0/se00023s.se1 |
| 6 | 90 | Urania | 30 | file | ephe/ast0/se00030s.se1 |
| 6 | 91 | Vulcan | 4464 | file | ephe/ast4/se04464s.se1 |
| 7 | 92 | Angel | 11911 | file | ephe/ast11/se11911s.se1 |
| 7 | 93 | Anubis | 1912 | file | ephe/ast1/se01912s.se1 |
| 7 | 94 | DancingAngel | 37530 | file | ephe/ast37/se37530s.se1 |
| 7 | 95 | Delphine | 3218 | file | ephe/ast3/se03218s.se1 |
| 7 | 96 | Gabriella | 355 | file | ephe/ast0/se00355s.se1 |
| 7 | 97 | Horus | 1924 | file | ephe/ast1/se01924s.se1 |
| 7 | 98 | Imhotep | 1813 | file | ephe/ast1/se01813s.se1 |
| 7 | 99 | Kali | 4227 | file | ephe/ast4/se04227s.se1 |
| 7 | 100 | Kassandra | 114 | file | ephe/ast0/se00114s.se1 |
| 7 | 101 | Michaelangelo | 3001 | file | ephe/ast3/se03001s.se1 |
| 7 | 102 | Michel | 1348 | file | ephe/ast1/se01348s.se1 |
| 7 | 103 | Orcus | 90482 | file | ephe/ast90/se90482s.se1 |
| 7 | 104 | Osiris | 1923 | file | ephe/ast1/se01923s.se1 |
| 7 | 105 | Parvati | 2847 | file | ephe/ast2/se02847s.se1 |
| 7 | 106 | Pholus | 5145 | seas_18 | ephe/seas_18.se1 |
| 7 | 107 | Quaoar | 50000 | file | ephe/ast50/se50000s.se1 |
| 7 | 108 | Raphaela | 708 | file | ephe/ast0/se00708s.se1 |
| 7 | 109 | Siva | 1170 | file | ephe/ast1/se01170s.se1 |
| 8 | 110 | Amalthea | 113 | file | ephe/ast0/se00113s.se1 |
| 8 | 111 | Fortuna | 19 | file | ephe/ast0/se00019s.se1 |
| 8 | 112 | Tyche | 258 | file | ephe/ast0/se00258s.se1 |
| 9 | 113 | Aegle | 96 | file | ephe/ast0/se00096s.se1 |
| 9 | 114 | Aesculapia | 1027 | file | ephe/ast1/se01027s.se1 |
| 9 | 115 | Apollo | 1862 | file | ephe/ast1/se01862s.se1 |
| 9 | 116 | Asclepius | 4581 | file | ephe/ast4/se04581s.se1 |
| 9 | 117 | Felicitas | 109 | file | ephe/ast0/se00109s.se1 |
| 9 | 118 | Feronia | 72 | file | ephe/ast0/se00072s.se1 |
| 9 | 119 | Harmonia | 40 | file | ephe/ast0/se00040s.se1 |
| 9 | 120 | Hygeia | 10 | file | ephe/ast0/se00010s.se1 |
| 9 | 121 | Minerva | 93 | file | ephe/ast0/se00093s.se1 |
| 9 | 122 | Panacea | 2878 | file | ephe/ast2/se02878s.se1 |
| 10 | 123 | Bella | 695 | file | ephe/ast0/se00695s.se1 |
| 10 | 124 | Hebe | 6 | file | ephe/ast0/se00006s.se1 |
| 10 | 125 | Kleopatra | 216 | file | ephe/ast0/se00216s.se1 |
| 10 | 126 | Sirene | 1009 | file | ephe/ast1/se01009s.se1 |
| 11 | 127 | Ate | 111 | file | ephe/ast0/se00111s.se1 |
| 11 | 128 | Eris | 136199 | file | ephe/ast136/s136199s.se1 |
| 11 | 129 | Hybris | 430 | file | ephe/ast0/se00430s.se1 |
| 11 | 130 | Icarus | 1566 | file | ephe/ast1/se01566s.se1 |
| 11 | 131 | Ixion | 28978 | file | ephe/ast28/se28978s.se1 |
| 11 | 132 | Lameia | 248 | file | ephe/ast0/se00248s.se1 |
| 11 | 133 | Lucifer | 1930 | file | ephe/ast1/se01930s.se1 |
| 11 | 134 | Medusa | 149 | file | ephe/ast0/se00149s.se1 |
| 11 | 135 | Narcissus | 37117 | file | ephe/ast37/se37117s.se1 |
| 11 | 136 | Nemesis | 128 | file | ephe/ast0/se00128s.se1 |
| 11 | 137 | Niobe | 71 | file | ephe/ast0/se00071s.se1 |
| 11 | 138 | Pandora | 55 | file | ephe/ast0/se00055s.se1 |
| 11 | 139 | Phaethon | 3200 | file | ephe/ast3/se03200s.se1 |
| 11 | 140 | Sedna | 90377 | file | ephe/ast90/se90377s.se1 |
| 11 | 141 | Sethos | 5009 | file | ephe/ast5/se05009s.se1 |
| 11 | 142 | Sisyphus | 1866 | file | ephe/ast1/se01866s.se1 |
| 12 | 143 | Antigone | 129 | file | ephe/ast0/se00129s.se1 |
| 12 | 144 | Astraea | 5 | file | ephe/ast0/se00005s.se1 |
| 12 | 145 | Chariklo | 10199 | file | ephe/ast10/se10199s.se1 |
| 12 | 146 | Heracles | 5143 | file | ephe/ast5/se05143s.se1 |
| 12 | 147 | Hestia | 46 | file | ephe/ast0/se00046s.se1 |
| 13 | 148 | Atropos | 273 | file | ephe/ast0/se00273s.se1 |
| 13 | 149 | Klotho | 97 | file | ephe/ast0/se00097s.se1 |
| 13 | 150 | Lachesis | 120 | file | ephe/ast0/se00120s.se1 |
| 13 | 151 | Moira | 638 | file | ephe/ast0/se00638s.se1 |
| 14 | 152 | Achilles | 588 | file | ephe/ast0/se00588s.se1 |
| 14 | 153 | Adrastea | 239 | file | ephe/ast0/se00239s.se1 |
| 14 | 154 | Amphitrite | 29 | file | ephe/ast0/se00029s.se1 |
| 14 | 155 | Antiope | 90 | file | ephe/ast0/se00090s.se1 |
| 14 | 156 | Aristoteles | 6123 | file | ephe/ast6/se06123s.se1 |
| 14 | 157 | Artemis | 105 | file | ephe/ast0/se00105s.se1 |
| 14 | 158 | Bellona | 28 | file | ephe/ast0/se00028s.se1 |
| 14 | 159 | Cerberus | 1865 | file | ephe/ast1/se01865s.se1 |
| 14 | 160 | Charybdis | 388 | file | ephe/ast0/se00388s.se1 |
| 14 | 161 | Demeter | 1108 | file | ephe/ast1/se01108s.se1 |
| 14 | 162 | Diana | 78 | file | ephe/ast0/se00078s.se1 |
| 14 | 163 | Ducrosa | 400 | file | ephe/ast0/se00400s.se1 |
| 14 | 164 | Dynamene | 200 | file | ephe/ast0/se00200s.se1 |
| 14 | 165 | Echo | 60 | file | ephe/ast0/se00060s.se1 |
| 14 | 166 | Egeria | 13 | file | ephe/ast0/se00013s.se1 |
| 14 | 167 | Eos | 221 | file | ephe/ast0/se00221s.se1 |
| 14 | 168 | Eunomia | 15 | file | ephe/ast0/se00015s.se1 |
| 14 | 169 | Flora | 8 | file | ephe/ast0/se00008s.se1 |
| 14 | 170 | Geraldina | 300 | file | ephe/ast0/se00300s.se1 |
| 14 | 171 | Haumea | 136108 | file | ephe/ast136/s136108s.se1 |
| 14 | 172 | Hela | 699 | file | ephe/ast0/se00699s.se1 |
| 14 | 173 | Hidalgo | 944 | file | ephe/ast0/se00944s.se1 |
| 14 | 174 | Irene | 14 | file | ephe/ast0/se00014s.se1 |
| 14 | 175 | Iris | 7 | file | ephe/ast0/se00007s.se1 |
| 14 | 176 | Karma | 3811 | file | ephe/ast3/se03811s.se1 |
| 14 | 177 | Lutetia | 21 | file | ephe/ast0/se00021s.se1 |
| 14 | 178 | Massalia | 20 | file | ephe/ast0/se00020s.se1 |
| 14 | 179 | Metis | 9 | file | ephe/ast0/se00009s.se1 |
| 14 | 180 | Panopaea | 70 | file | ephe/ast0/se00070s.se1 |
| 14 | 181 | Parthenope | 11 | file | ephe/ast0/se00011s.se1 |
| 14 | 182 | Parvati | 2847 | file | ephe/ast2/se02847s.se1 |
| 14 | 183 | Pele | 2202 | file | ephe/ast2/se02202s.se1 |
| 14 | 184 | Phocaea | 25 | file | ephe/ast0/se00025s.se1 |
| 14 | 185 | Piazzia | 1000 | file | ephe/ast1/se01000s.se1 |
| 14 | 186 | Prometheus | 1809 | file | ephe/ast1/se01809s.se1 |
| 14 | 187 | Scylla | 155 | file | ephe/ast0/se00155s.se1 |
| 14 | 188 | Selinur | 500 | file | ephe/ast0/se00500s.se1 |
| 14 | 189 | Siva | 1170 | file | ephe/ast1/se01170s.se1 |
| 14 | 190 | Themis | 24 | file | ephe/ast0/se00024s.se1 |
| 14 | 191 | Thetis | 17 | file | ephe/ast0/se00017s.se1 |
| 14 | 192 | Toro | 1685 | file | ephe/ast1/se01685s.se1 |
| 14 | 193 | Vibilia | 144 | file | ephe/ast0/se00144s.se1 |
| 14 | 194 | Victoria | 12 | file | ephe/ast0/se00012s.se1 |
| 14 | 195 | Virginia | 50 | file | ephe/ast0/se00050s.se1 |
| 14 | 196 | Voskovec-Werich | 2418 | file | ephe/ast2/se02418s.se1 |

## Bilaga B. Asteroidfiler att hämta (verifierade versioner)

| Fil | Nummer | Namn i seasnam.txt | Storlek (byte) | SHA-256 (verifierad version) |
|---|---|---|---|---|
| ephe/ast0/se00005s.se1 | 5 | Astraea | 146184 | c3b67a22f0c0e699cfb657aab8fb5e1022514c6b73c245b7ba96eae7aaa62fe5 |
| ephe/ast0/se00006s.se1 | 6 | Hebe | 172889 | 2600b3889d148890388451c9f00589111cc31caf2bed64a55fad7370c78c72c5 |
| ephe/ast0/se00007s.se1 | 7 | Iris | 175707 | e0377cf019f4d5ffea0a605bc50a7a3e037bc2380536631319eaf288b3236d00 |
| ephe/ast0/se00008s.se1 | 8 | Flora | 154107 | 53b30759e2d014af9c46a2a460d94e70cba0945971438af384a9b4f0685336ff |
| ephe/ast0/se00009s.se1 | 9 | Metis | 115015 | 648a5fc0acd8d06cddc948d9c9764890183ac1fa1bb5efa263bdd77d2f20db4e |
| ephe/ast0/se00010s.se1 | 10 | Hygiea | 103742 | dbb29878a721b15b2a3a3f5448e1032ff4a7bbab238c72c51d146a79770847e4 |
| ephe/ast0/se00011s.se1 | 11 | Parthenope | 112788 | 30787f36382df67197cb734c7c45ef70bc31ec2917f0065ab359f7569582b62c |
| ephe/ast0/se00012s.se1 | 12 | Victoria | 177165 | 92297e9157e57bb40c22ad2849f12e639b13ef3a876a5b927a7ce6361a7b000e |
| ephe/ast0/se00013s.se1 | 13 | Egeria | 85424 | a5c828f45d87fd7ebeb920697f7e72f719e140c612d4b635893f23cc3db89a72 |
| ephe/ast0/se00014s.se1 | 14 | Irene | 128676 | 3a28d81dfe31c02b2ccf2fc21d05ce4d4e6086cb4826734df560d64114f6aeb9 |
| ephe/ast0/se00015s.se1 | 15 | Eunomia | 128273 | f75656e96ae70057ec947d28507794a6774f6e44f27c477e8e3717385fa312b6 |
| ephe/ast0/se00016s.se1 | 16 | Psyche | 92405 | 1d77018aa7f3e8ebfe28a3e6a5231bffd7bff2d7447b958bb0a7cacdb3880551 |
| ephe/ast0/se00017s.se1 | 17 | Thetis | 112949 | e477a70dfdd66e11e2099565f20c80f8c3dcc26fe643830b29ceda9cb78168b7 |
| ephe/ast0/se00018s.se1 | 18 | Melpomene | 176852 | 63d7e08057c81e40b82ed9b997d91dd29d6c5df1e3cc9757ca681b6fc80c4b1f |
| ephe/ast0/se00019s.se1 | 19 | Fortuna | 130873 | 0dc49a631507476b84868dd9713ab9d7aacf1610b769c04741cf1120b6608f43 |
| ephe/ast0/se00020s.se1 | 20 | Massalia | 114863 | 1b717a1f506633d4e596b8a8f7ec4e29e813ce10b955bda214fe6f39863a6e2c |
| ephe/ast0/se00021s.se1 | 21 | Lutetia | 149220 | 0186b3c23ef53d4d61d1c6ad77f7125ea731ab752ae46278579cfd8fc193b1d3 |
| ephe/ast0/se00022s.se1 | 22 | Kalliope | 93021 | de22fed90280dceb1dff5e2b6fafa1f48ede1c98c104f407b3d87645cb906255 |
| ephe/ast0/se00023s.se1 | 23 | Thalia | 146267 | 2932c006680d72207ce84b38ef266ed78c958ee8b41ea8172e2020f08ee83f5b |
| ephe/ast0/se00024s.se1 | 24 | Themis | 103056 | 90ae7b23c18d9a2c2c5418c7343fdb71491bedc5030041d42b08cb64b122cfbc |
| ephe/ast0/se00025s.se1 | 25 | Phocaea | 175319 | 9dc42b068c5f74face27d50128f48977d83dca5433f5a4e751028110c22b0f08 |
| ephe/ast0/se00026s.se1 | 26 | Proserpina | 96234 | f800534a327911dc6d068148f036a89d887444c5bec32d377e92fe14cb51dab7 |
| ephe/ast0/se00027s.se1 | 27 | Euterpe | 116086 | bb5d5f540a83c4e2c9d4ed824a431a03521f45b5d692629258c7605768c7902d |
| ephe/ast0/se00028s.se1 | 28 | Bellona | 108263 | aa5939545b792d8ac186bece2fbd98cfb560117663329f95c5f7ef7ab2a3b68b |
| ephe/ast0/se00029s.se1 | 29 | Amphitrite | 97484 | 45ccbb602764320a69029a0e90e25da6899e951ecd2d6ce5a11b4514ff68197e |
| ephe/ast0/se00030s.se1 | 30 | Urania | 114839 | 1a6912eaac7a386b16671c00823225c52314da7d131cedb7146d1e0a5b9f4a2b |
| ephe/ast0/se00033s.se1 | 33 | Polyhymnia | 57478 | 2fece7de05fabe81635e6afe27c2c19bea3bac61f47a8dbb20472ecf53c80c98 |
| ephe/ast0/se00034s.se1 | 34 | Circe | 109013 | ae0037902fd6ea2883ef24bb2d570b2af0305250fcc15f68708357223526d219 |
| ephe/ast0/se00040s.se1 | 40 | Harmonia | 66805 | d3146ace5707ebf844819a523a5797ad92ce802e15761e9644fe7a03790f7196 |
| ephe/ast0/se00041s.se1 | 41 | Daphne | 164546 | 9be21988ac3cc53099effb9f1852fe8e26ca0e432941465968c15a11ca24e6b1 |
| ephe/ast0/se00042s.se1 | 42 | Isis | 150035 | 156614c3a6961018bc6dfa604018f0dccf3f081ee25ecaae782833cf4e2a9db3 |
| ephe/ast0/se00046s.se1 | 46 | Hestia | 112329 | e9a0c98859d89d47ee03d11046495fed0f9648f967d9dc790ef4312cd1ac70f3 |
| ephe/ast0/se00050s.se1 | 50 | Virginia | 170518 | eacb52222d8fb3a097b602c375a501c5f462e1b37c11468b5f0439aaa1eefed2 |
| ephe/ast0/se00055s.se1 | 55 | Pandora | 38027 | 78120e1da1a8b11d9837d7bae584293a49db087414d1649247cab4cebbb817cd |
| ephe/ast0/se00057s.se1 | 57 | Mnemosyne | 89299 | 1c0112e64bbef16112c0187eb6f4e22fe455259ead11134d4befa18d6143ab07 |
| ephe/ast0/se00060s.se1 | 60 | Echo | 150204 | 715155f59a0aa292640bc70dea89e2d962ce1d5fc89493d6deb436dd95d6d412 |
| ephe/ast0/se00062s.se1 | 62 | Erato | 104025 | 5e53bfff778396acaef9556afc952ffabbab4f1308650662909f996bb74712e0 |
| ephe/ast0/se00070s.se1 | 70 | Panopaea | 112379 | 563f30d015d1971add00c6f5c36d0a0f8839c2f91479626297f51acc082d1391 |
| ephe/ast0/se00071s.se1 | 71 | Niobe | 111365 | 2237d5b9ed02d7cfb23903523fbd4e57fe253ea27b56a80f593db3dac9e56761 |
| ephe/ast0/se00072s.se1 | 72 | Feronia | 117075 | 750f755a42d0e7101f4cd3691d53d8a0245177cf0d26cb09955f33208b751ed1 |
| ephe/ast0/se00073s.se1 | 73 | Klytia | 36180 | 5610a756b2656f9012dbb501804a8879ec08b92250f117b18d9238a1bbff5185 |
| ephe/ast0/se00076s.se1 | 76 | Freia | 118000 | 59a07f9477b32ab667acfc390b44b25c5d3a2139e31f1d33b71a54ca3b6f6ba6 |
| ephe/ast0/se00077s.se1 | 77 | Frigga | 126885 | a00c8c3f43d7fc54918c67b565564968818061df721b23bf7681ad3559043d1e |
| ephe/ast0/se00078s.se1 | 78 | Diana | 172031 | 057c1570b81d550fd53ac1818f033dbe03bad74593bd16ba8ab27fa92b43a0dc |
| ephe/ast0/se00080s.se1 | 80 | Sappho | 152270 | 836d95760b8f373c976ad9af796d0f9bd223b129a424b9155a3e694b98759b51 |
| ephe/ast0/se00081s.se1 | 81 | Terpsichore | 143255 | 83037d3b46a3216be2303d18b0ef819fbb7da34ba9344ffc911e39348b791fd4 |
| ephe/ast0/se00084s.se1 | 84 | Klio | 177424 | 21b78e09bb81e37cfd50f9686145b5bc2cfde7de88a88cbbb07c8784b5896457 |
| ephe/ast0/se00090s.se1 | 90 | Antiope | 103422 | 0c82982703b5dd5d1d36ddbe487497954d4473dc4f17ab38a9ffcbaf70513248 |
| ephe/ast0/se00093s.se1 | 93 | Minerva | 95789 | 662b2c34148550d8a735fea138ae8c53c667da82258c178ff98347c3b7545a59 |
| ephe/ast0/se00096s.se1 | 96 | Aegle | 105164 | 5d072f7a184181e74506448013fb730401875e0f560f5caa3aed5d2d397eeb08 |
| ephe/ast0/se00097s.se1 | 97 | Klotho | 168697 | 00792592a2faf4c3ef51467624472a0b9f6eb52f052ef51d3770925fc56ce5ed |
| ephe/ast0/se00100s.se1 | 100 | Hekate | 104238 | 3771afe9fe1c17a0c82724e29ff6ae0a273311f46e7856db8c22c224a73cad4b |
| ephe/ast0/se00103s.se1 | 103 | Hera | 95446 | 3e1dbc4e523c78e5d06ac7a6ac10cbffad94d056bc5282640517e431c9fdb03f |
| ephe/ast0/se00105s.se1 | 105 | Artemis | 129810 | 8abef9e69c200f4cb2fa80b8c5f32ee3cd91dd902a774109c2e68ebbd8019c79 |
| ephe/ast0/se00109s.se1 | 109 | Felicitas | 246401 | f080ad4eecf0bf19a494d452467fdf99b50a9a0bb67c17e0adedc0229f319b59 |
| ephe/ast0/se00111s.se1 | 111 | Ate | 97148 | 60772267788aba7503a44597d916b83ece270f3b6b73046e1527f33a2486c986 |
| ephe/ast0/se00113s.se1 | 113 | Amalthea | 99522 | da76c0eda43bcf86e44d63d2156d651688420a2f725ca5ccf629afd402c8a50d |
| ephe/ast0/se00114s.se1 | 114 | Kassandra | 126999 | 52f8d33ea309da9ab76397ac49d83c08493fd14d3772f453a2e819df5bdd356a |
| ephe/ast0/se00120s.se1 | 120 | Lachesis | 90846 | 79fd8a78743dc2a79ea94200abf2f75bda786a471f293aad87934ee64201c8a2 |
| ephe/ast0/se00124s.se1 | 124 | Alkeste | 109829 | 396cc28d358ab29cca1880c432500749bee89483500dfd1a02f75577c58b4d26 |
| ephe/ast0/se00128s.se1 | 128 | Nemesis | 94777 | 610e560f4a38b96f5898a6a42b0e82d3d84d9afa9f9bded9b593955d18dd1965 |
| ephe/ast0/se00129s.se1 | 129 | Antigone | 124617 | b50753e3eb66f9872908b0cbbf08c97809f01ac65b2c93824583a6881c24ec39 |
| ephe/ast0/se00144s.se1 | 144 | Vibilia | 145968 | ea6ddacdf0259b5315cf1b06f1861c35cf6df0361333ebde17240cc9c4ce1784 |
| ephe/ast0/se00149s.se1 | 149 | Medusa | 41833 | 1be99d4cff5f068abd6a45a3a27568670453143d1009ec34a7d505a788544361 |
| ephe/ast0/se00151s.se1 | 151 | Abundantia | 36525 | d8fbe2cacd1f81cca542c8b77c85c89ec44ced3da4ddb9ad210b53fea7321ca9 |
| ephe/ast0/se00155s.se1 | 155 | Scylla | 42857 | c62dd0d321a1818c111013dc779a0afccdbfc66d491e0ab0bb0610e0ab1134ab |
| ephe/ast0/se00157s.se1 | 157 | Dejanira | 42118 | 845ce70391175782befac3d3c0e8bd7ce6067bedbff1c6e154b4f2ea774e98ff |
| ephe/ast0/se00158s.se1 | 158 | Koronis | 34824 | 85b6feaafe9e17fe7bfffd3dd55f739b549ccafec2e4db3b1e408987b219c0cd |
| ephe/ast0/se00174s.se1 | 174 | Phaedra | 37111 | bf25844426afd02a6eddb7919a2a7ebd8b25da3f562cf8531e9629ab6872638c |
| ephe/ast0/se00200s.se1 | 200 | Dynamene | 109119 | 23777fbc5b3129ebcc861d06c44edfad57eadd8e0529aa8b37df1fbb4a6aa2be |
| ephe/ast0/se00201s.se1 | 201 | Penelope | 127353 | 1447cab34d64e2c4fa188d4ba5c3bfc32083bd5ce46fb625486dce5e1955ca4a |
| ephe/ast0/se00216s.se1 | 216 | Kleopatra | 166622 | b5e8590ae121b3b0ed4520f3a42eeec9157260eecf207b10353b8455c6083fe5 |
| ephe/ast0/se00221s.se1 | 221 | Eos | 90835 | a7f8466a2e5a638c907f5c02d39bf2ffb1be09ed12eefdee635da964c0620bee |
| ephe/ast0/se00239s.se1 | 239 | Adrastea | 38263 | 9631e282ec0d8305ff2fcf9933d66de1f702d49205b74287230ca85fc25a95d7 |
| ephe/ast0/se00248s.se1 | 248 | Lameia | 38396 | 6539dad16eb3a948b2138a0d50a99401028b60ed6bcf0b2611045646ff6e789c |
| ephe/ast0/se00258s.se1 | 258 | Tyche | 41380 | 0fb92dd7d5becb4c356a4fe3e3949998be237e0afa2ade6d6eb49ef8e7b8c80c |
| ephe/ast0/se00273s.se1 | 273 | Atropos | 42552 | 6ab14f99094571c8cf7d7669a4b85fbfad3d6100c56e4973952f2c5836d743a1 |
| ephe/ast0/se00300s.se1 | 300 | Geraldina | 32610 | 8d7564f7aa62a795ea291717b668b76314f20bafe8fa57fb38d1c2d760d2f4cc |
| ephe/ast0/se00355s.se1 | 355 | Gabriella | 39078 | 62642bdfdab0ec06063bac4db2e1e364abbaf969147fc05f2f38311b0a465954 |
| ephe/ast0/se00388s.se1 | 388 | Charybdis | 92210 | 7f4f83129550e1f11505077eeca176efebfc9939e68469eeb7d760ec107a6a70 |
| ephe/ast0/se00389s.se1 | 389 | Industria | 96665 | df4b1fe5c59029782b8feace7bf6d7870299c202c86786ba69d2b0368979404f |
| ephe/ast0/se00399s.se1 | 399 | Persephone | 34224 | bb5f812eda4eaf7b1c06dd99569f69f30af822a5bbda3645fd910c2bdbd8c4ff |
| ephe/ast0/se00400s.se1 | 400 | Ducrosa | 34352 | f838d8bbf2aab0522b7125b87062a914523f092c574a43bc7f70a8cc5da16eb2 |
| ephe/ast0/se00407s.se1 | 407 | Arachne | 83930 | 536d1579ef1ac1a06068a761de5ab01d7512816757c8ff9b38e5d614ce2d6fc6 |
| ephe/ast0/se00408s.se1 | 408 | Fama | 34870 | af67093c1166bbd10c516e39ca26d181c07d4049df5032265b5175405e318eaf |
| ephe/ast0/se00430s.se1 | 430 | Hybris | 40801 | f092360f99460e65246318a3c260c76efbe0bbcce565b1d0d32de2687d481181 |
| ephe/ast0/se00433s.se1 | 433 | Eros | 115837 | d7612b955e560cebfd3f9fc908223e323a533bfd2d4d8345b2015ee95537e120 |
| ephe/ast0/se00447s.se1 | 447 | Valentine | 33961 | ac30dac7312dbf0bb57acd189767a41e0f1c758612212a0ce5f8f3b6a4599957 |
| ephe/ast0/se00500s.se1 | 500 | Selinur | 39542 | aa017b521f41ef41dc1f6b015265842f8c74df6c7f891c0cdc2670bbb2a2510f |
| ephe/ast0/se00588s.se1 | 588 | Achilles | 27980 | f768d4349d307c9abfade867e5b4433d8bb76fc52ef8c5ca3807cc397d9eee33 |
| ephe/ast0/se00600s.se1 | 600 | Musa | 36294 | 6a5a5138b463d88c51e75b660fbb1479be1ce06e7613de4a51236229f48952ff |
| ephe/ast0/se00638s.se1 | 638 | Moira | 38621 | d88323c96780bd37f75caf43038a928eeb04462071c8834c701e094c902d2ac1 |
| ephe/ast0/se00672s.se1 | 672 | Astarte | 39956 | 4d8f89d90ef142f4b03cc08d214371881d7e4008c20e203c4e3641087e323803 |
| ephe/ast0/se00695s.se1 | 695 | Bella | 40992 | 2a6dad61466cc066b1885cbb9383e3c3d138538c4d37d51e27cd7e5b799b5385 |
| ephe/ast0/se00699s.se1 | 699 | Hela | 63490 | d79124e148447f14b93715f1b5a9a67c73e87f16c74a81a89f9cdb5b6ef47609 |
| ephe/ast0/se00708s.se1 | 708 | Raphaela | 37277 | ef78c322a0002922d7c6d225fd8d73af533bfbd1ed3a7ae825b41e00dbc7185b |
| ephe/ast0/se00763s.se1 | 763 | Cupido | 61281 | ae2f09b21e200f54e2decd015a48c0142a0b9a0725be608181489711f3a03e09 |
| ephe/ast0/se00829s.se1 | 829 | Academia | 38636 | 2dcf9178ad8a545f028dd1976a95499dcd9f2e781f88c93ec74bf64cdf347289 |
| ephe/ast0/se00875s.se1 | 875 | Nymphe | 39920 | 7f72881e6e4aa032eb643182ace6c8b859e0e058a45a76fe35a9f51b35b0eab6 |
| ephe/ast0/se00904s.se1 | 904 | Rockefellia | 34471 | 53dff39b7500e1d661e0db658f25a9e22795d1436b2d76522a8c8aa01b70078d |
| ephe/ast0/se00944s.se1 | 944 | Hidalgo | 45520 | 5eff86e30a52d6ac1db086c1497645e5eb987bf484b6386c2d10733f0bfdc4b3 |
| ephe/ast1/se01000s.se1 | 1000 | Piazzia | 37199 | e96e3cc354c964a04b0416a007a34e477324d4432e0d5f062d121ac59ca35dd9 |
| ephe/ast1/se01009s.se1 | 1009 | Sirene | 124286 | 5fc693153b8ba642f54cd9c10dc01af4b890594309a7ff4bcc55f22f564af01b |
| ephe/ast1/se01027s.se1 | 1027 | Aesculapia | 34431 | f6d0947e70efd492d91d934b5e1ed797a3518c278ef1a69041e1f8cf4b95507d |
| ephe/ast1/se01036s.se1 | 1036 | Ganymed | 115086 | a2ca25205f199cdd919a9c9efa0191e09a48ea9fbc0b6ec16d979a20f3f49de9 |
| ephe/ast1/se01108s.se1 | 1108 | Demeter | 60796 | 7061c09a4bd8c870e3d0c05f051d082227a91c5f255bd2f373521bef086ef752 |
| ephe/ast1/se01170s.se1 | 1170 | Siva | 64722 | 3b453e7a940fb77f6df7e57bfd47814eae2cff0728ff223672beeb5cbb09c69a |
| ephe/ast1/se01181s.se1 | 1181 | Lilith | 40905 | cbc77938627e92358320f4fb3cd260f9d08585e41a559ce490a6f9d10f034dd6 |
| ephe/ast1/se01221s.se1 | 1221 | Amor | 72395 | afa1b37a441b2f7720aff366e9dcf709af47ddc70d9cf237de19c764361ca85e |
| ephe/ast1/se01348s.se1 | 1348 | Michel | 37563 | 70c7b122f02aa75afc743e7c819f78377322b69a6ad46cbaa64dce5e4ff6ecf6 |
| ephe/ast1/se01388s.se1 | 1388 | Aphrodite | 34640 | 4b1e011cb7c97d16042bd08c5a2b0a9eb9254a011cbd739d38e6406b183e950f |
| ephe/ast1/se01487s.se1 | 1487 | Boda | 34275 | 0a4a604dc8540b2e4e9ff8302e3585122151ee85949f8d1928c0f3237f30baf7 |
| ephe/ast1/se01566s.se1 | 1566 | Icarus | 593518 | 5d9a7f9fe88c3f379be3d227e0cb26cd0a94fe83fcc12694fb30cd22c375226c |
| ephe/ast1/se01585s.se1 | 1585 | Union | 40827 | 5d8a9ab26cdce085101041f4dcf710071faa2303aaf0fec9a904c25611efaed2 |
| ephe/ast1/se01685s.se1 | 1685 | Toro | 128433 | 0493793a570e4eb8022e8952a3d1368ba1770e69cb0bc06a4febb382302c3178 |
| ephe/ast1/se01809s.se1 | 1809 | Prometheus | 35355 | 3c10490e957e9b7398380a6c6a980931d551c8922eadceadc7bcb0166627880c |
| ephe/ast1/se01813s.se1 | 1813 | Imhotep | 37074 | 1b7b26f256db2289a2fe9a12319103c94e46abff56b8aad6ea265aadb78191d1 |
| ephe/ast1/se01862s.se1 | 1862 | Apollo | 257082 | f5350e9cfa22b57369da2fe5b91f416b2c8e35c9a0600dd937012e33ec74b507 |
| ephe/ast1/se01865s.se1 | 1865 | Cerberus | 203920 | aa716cad5214b1ebe0b61341617f2b62c67f0f4dfed150c6fc5fa3de64902bb2 |
| ephe/ast1/se01866s.se1 | 1866 | Sisyphus | 106227 | 9881efc35981d047978debda3a19b1c310eb9460b36bd2314f1d9081551d6c01 |
| ephe/ast1/se01912s.se1 | 1912 | Anubis | 35429 | 90ae88f8c068ba2cbd568aca56183ee5ea3de2c2a66d343b8746fc7ec9bde016 |
| ephe/ast1/se01923s.se1 | 1923 | Osiris | 38747 | fd2ef1eca7ee4057077c8ad5d4ecb717b6fa5f96f7bc48126ae5dbefcdefbf3a |
| ephe/ast1/se01924s.se1 | 1924 | Horus | 42803 | 41e1c6c3096166083881d31c9f1927a0db5607de5c6473e8ac0f07ed35fca6cb |
| ephe/ast1/se01930s.se1 | 1930 | Lucifer | 36964 | 19867d6b9046355b44fecd006b11edd50cf70eb5c90ceafe42695c2405b91a1d |
| ephe/ast1/se01943s.se1 | 1943 | Anteros | 151770 | dcd599efe690e1b66cc37254129558609fd6ff8b3ef08c859aeec6418da5580d |
| ephe/ast1/se01981s.se1 | 1981 | Midas | 242440 | 8349febd4d12fe4cf99517ad5f82e0f6702e76e0c9c1fac1599b7df7d0ac6510 |
| ephe/ast2/se02041s.se1 | 2041 | Lancelot | 35702 | 59aace7ac696cbb39872fd81204058a34c58b92321a9b0f132a69fa6ddae1c39 |
| ephe/ast2/se02063s.se1 | 2063 | Bacchus | 151978 | 24a858fbae2e4b2047ed6b3e29143552eb5fca335481d0248ed2b933bece4efc |
| ephe/ast2/se02101s.se1 | 2101 | Adonis | 244239 | 7d44d920e38803a797dcfd4109c5d6a5c63e697d983ed8d792a9bd5418aa95ab |
| ephe/ast2/se02174s.se1 | 2174 | Asmodeus | 59947 | 3ba4c659d5ed58d8702966ffa1ae6aa90f64ddd986d099fab94f9b5206e33566 |
| ephe/ast2/se02202s.se1 | 2202 | Pele | 78159 | 8af6199a6a229c8bfe1ec687955dba108a341b39a4b993bf7ce019217f8dd4ba |
| ephe/ast2/se02212s.se1 | 2212 | Hephaistos | 236705 | a029a05b9d35cac4379a1647eab9a887471d95fda74d5acf5f59c31f5af59dbb |
| ephe/ast2/se02418s.se1 | 2418 | Voskovec-Werich | 35498 | 12c9d05f2001dd419fd0cc024c3b4a86f5dc28e4d7d2dae04663df6efd7efbcd |
| ephe/ast2/se02847s.se1 | 2847 | Parvati | 60669 | 74783166f1b2d00ef3f581cf3e7083c7665ada0e9d81fdc3364c075278dfed5a |
| ephe/ast2/se02878s.se1 | 2878 | Panacea | 34419 | 1ec026d85c820c4b31ab9cf32c24cc937195c95d26a6a0825852cc8bda0eb38f |
| ephe/ast3/se03001s.se1 | 3001 | Michelangelo | 40090 | 341c1514b3419026a4c0b790036151f2dfa269386784f5bddf9a3031262ff362 |
| ephe/ast3/se03200s.se1 | 3200 | Phaethon | 507650 | 9e69510eb319a3664a8a91e94a353434a349b096d7dce42cd65871d7e9dad355 |
| ephe/ast3/se03218s.se1 | 3218 | Delphine | 58407 | aa30a2f9357d2f507cd774b18df2fada6994bca9186e884c7d0ac88f16cee0cf |
| ephe/ast3/se03264s.se1 | 3264 | Bounty | 34827 | b43dea2efb942024f6df0c74303c2512d1ef69c2f5c3098f946ae11ac2e957c2 |
| ephe/ast3/se03361s.se1 | 3361 | Orpheus | 168842 | 75ed5cada596623fa64d17dc46381c2f14ba03764da1af2f37c63f1c6a2b2215 |
| ephe/ast3/se03671s.se1 | 3671 | Dionysus | 77813 | 761eb2b433b324f7301a325ff77d74883bd0ce0114639c93e632fdfcea609330 |
| ephe/ast3/se03811s.se1 | 3811 | Karma | 39590 | e7bcd25cfe9d95ce82a7f987b503090e7762ad2668d1e7bec351872c1e72aea0 |
| ephe/ast4/se04227s.se1 | 4227 | Kaali | 43019 | cd13400e2b3a390dcdf8da38d4e942e05a5dc8c51cc315dd79a5fc72c1944a8d |
| ephe/ast4/se04386s.se1 | 4386 | Lust | 36417 | 2e4fb14e64c68c51867111d2f5be52329d278a960afed56a50f5c8c482a0b5cd |
| ephe/ast4/se04464s.se1 | 4464 | Vulcano | 63339 | 6f5f3f4e44f1e666c5cc291ff791a2bb81c15eee0c47d77a348e058b8cc1a12d |
| ephe/ast4/se04580s.se1 | 4580 | Child | 37490 | c8b2d146fb88a38614d77d2eb3f85c4b6e1fa833ec47740f8f155637d8b0690d |
| ephe/ast4/se04581s.se1 | 4581 | Asclepius | 448742 | 7c48f3411391ef82c83d621a10d5ee1074df673165f6a041d472ca77cfb678e1 |
| ephe/ast4/se04955s.se1 | 4955 | Gold | 34674 | e2c52b02e99448f1ce1661f4e54c805a8fc8fc99ef3a3662d15290aefcdfbe00 |
| ephe/ast5/se05009s.se1 | 5009 | Sethos | 59743 | 5e1811e4866da55db4167644fa9c1d14f2e33adc5defa57dffdab5404c8046b4 |
| ephe/ast5/se05129s.se1 | 5129 | Groom | 39919 | d149a46ad58715612038c7fc6258cbd6eb28ec821e5cd5275b9fd13ed8c397a8 |
| ephe/ast5/se05143s.se1 | 5143 | Heracles | 172580 | 5690f84b5ce22c48b7994b8441fce89461d75cbbf5e4a70524621a6a6cf97c7e |
| ephe/ast5/se05325s.se1 | 5325 | Silver | 60550 | aa74f6e91b736de3263b40e902457e66b449b8550b41d18694b0b822328b6e78 |
| ephe/ast6/se06123s.se1 | 6123 | Aristoteles | 39426 | 401f56711358d6ed2f4ff7092505aaafbc193d1e2a1bd494a8a56be5f0db141f |
| ephe/ast6/se06583s.se1 | 6583 | Destinn | 37842 | 8bef471224f29dedd98c92af6df0dc2f3ea2077a59f1fc5236877aeeb66ebe05 |
| ephe/ast7/se07066s.se1 | 7066 | Nessus | 72882 | 17e64334784b298256815c03a368ae094cf54faf201a19021f81c7164622bd17 |
| ephe/ast7/se07088s.se1 | 7088 | Ishtar | 81032 | 38ae2af16af1f1aa559e43f8a9209935285ce4094ad15b97662ea807dfd1ba64 |
| ephe/ast7/se07328s.se1 | 7328 | Casanova | 42013 | e0f98268f8e4a0ddadafec9dc5b1431b9b599fb2fd0a79c42cf9ac67f6c3c7eb |
| ephe/ast7/se07782s.se1 | 7782 | Mony | 38928 | f644acb45d1734e57ce88f87a0abdaf37ac72ef2000ce14ab9f885af001ec0cc |
| ephe/ast8/se08758s.se1 | 8758 | Perdix | 33391 | 395ed69f076a38c03d47eed83e3899903e21eeb40f839e1fc41366b940f77cf9 |
| ephe/ast9/se09777s.se1 | 9777 | Enterprise | 60754 | 7d012896ea0dd4d5a588ed898768eb2759235c9b0c9a29e95cde63269481638e |
| ephe/ast10/se10199s.se1 | 10199 | Chariklo | 19830 | 9b8ffcbad4350e493045ac53f096e9b73282a076f8b7ec140af2c68f6edce5d8 |
| ephe/ast11/se11911s.se1 | 11911 | Angel | 33893 | 00dc4e64a6ac2e865ea9a97fd05f48bd8fdc824956043c16a80fb428db7a48a2 |
| ephe/ast13/se13956s.se1 | 13956 | Banks | 39123 | 108e07c50045dc0a38e304f005e45a9f9c51f2986c428799f27ce4c02bf30bf4 |
| ephe/ast20/se20000s.se1 | 20000 | Varuna | 30069 | 616499ba67c5bf9d9582de817bea01ff038296add2aba292388aabe1f9d8b869 |
| ephe/ast28/se28978s.se1 | 28978 | Ixion | 16137 | b946088a2494e51b505ac1f96e79da27032cc30aa31dea1ad97231813f857a8a |
| ephe/ast33/se33154s.se1 | 33154 | Talent | 36757 | fc1fc161aa91f60362794a44932ef88fcc0a06f890d3a01073d2e54fd35d9e6a |
| ephe/ast37/se37117s.se1 | 37117 | Narcissus | 26919 | 627b5c2156f1ac351652a9afe689dd7c425d754caa0418d14b16101bc9252398 |
| ephe/ast37/se37530s.se1 | 37530 | Dancingangel | 62137 | 824eb84c6dc7a6c3b57914920b66d6d695f5a1018f5760855432bd1665d10701 |
| ephe/ast39/se39382s.se1 | 39382 | Opportunity | 31290 | cc4626afc23488be4934af9620b1302d67dd2e011888b9d911c9999b43d1f22e |
| ephe/ast50/se50000s.se1 | 50000 | Quaoar | 29845 | 820f08aba963593caa3cf51d058eb182b7f66d79e4d48566ae22d781d0ac4fb1 |
| ephe/ast90/se90377s.se1 | 90377 | Sedna | 12453 | 4cd49d10d102bc3c78a9591d2847b6a5ceb8b0e15afce6b6016d880eef4a142a |
| ephe/ast90/se90482s.se1 | 90482 | Orcus | 44676 | 7f240a0b6582de68d25a42aa718b458306ea99dc6f8642c9de73287a14896a0d |
| ephe/ast136/s136108s.se1 | 136108 | Haumea | 44289 | f4f04a0df664e5b434736f5f0805614554ae5dc9fb4d4456ac71e5057c6c5c01 |
| ephe/ast136/s136199s.se1 | 136199 | Eris | 57245 | 37b5320af5867002ceee1849325a8230ac42a4628e20dd034499aa4aa6e5ef7f |
| ephe/ast136/s136472s.se1 | 136472 | Makemake | 29640 | 4ba93e9b989ab3c99b8dcd0f1976b2ac627b184e02d4634d5fa4eb8d416e14f9 |
| ephe/ast163/s163693s.se1 | 163693 | Atira | 274724 | 5a1396024e65ba5dd46d6d0c71c45b02d8a4e980a60752f40339ed9b97b44f69 |
| ephe/ast215/s215463s.se1 | 215463 | Jobse | 121102 | e56b2290668f619ee925187e36aec9be332fa29a39e1a7b0ff7031bb62cd246a |
