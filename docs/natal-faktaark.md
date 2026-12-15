# AstroNatal: faktaark (regelversion 1)

Status: **frågorna G1 och G2 är besvarade (avsnitt 8), och faktaarket är
byggt.** Facitfilen `tests/natal/fixtures/faktaark_1970.md` väntar på
granskning.

Faktaarket är ett Markdown-dokument som tillämpar fasta regler (R1–R23) på
en beräkning och skriver ut varje slutsats färdig, faktor för faktor. Den
som läser det ska aldrig behöva räkna själv eller koppla ihop värden från
olika tabeller.

Allt nedan bygger på uppdraget, på koden i repot och på kontrollräkningar
mot referensdiagrammet 1970-01-01 00:00 Europe/Stockholm
(`selftest.REFERENCE_UTC`, `REFERENCE_LAT`, `REFERENCE_LON`). Där
uppdraget lämnar ett val öppet står beslutet här, märkt **Beslut**.

---

## 1. Arkitektur

| Modul | Innehåll |
|---|---|
| `astrocal/natal/rules.py` | `RULES_VERSION = 1`, alla regeltabeller, namnlistor och gränsvärden som namngivna konstanter. Det enda stället där reglerna finns. |
| `astrocal/natal/stations.py` | Stationssökningen (R5). Anropar efemeriden bara via `core/ephemeris.py`, under `LOCK`. |
| `astrocal/core/ephemeris.py` | `fixed_star_position(jd, designation)` (R23): `swe.fixstar2_ut` med Moshier, under `LOCK` efter `_pin_thread`. Ingen annan modul anropar swisseph. |
| `astrocal/natal/chart.py` | `compute` anropar stationssökningen och räknar fixstjärnornas longituder (R23) i samma `LOCK` som resten av beräkningen och lägger resultaten i `Chart.stations` och `Chart.fixed_stars`. Fälten har tomma standardvärden, så att befintliga `Chart(...)`-anrop fungerar. |
| `astrocal/natal/factsheet.py` | `render(chart, asteroid_rows, header) -> str`. En ren funktion utan fil-, nät- eller efemeridåtkomst. `header` innehåller alias, sammanfattningen från `api.summary` och appversionen: det är indata som inte finns i `Chart`. |
| `astrocal/natal/api.py` | `result["export"]["markdown"]` (texten, som både fliken och nedladdningen använder) och `["markdown_name"]` (`natal_<alias>_<YYYYMMDD>.md`, via `export.filename`). |
| `static/` | Fliken "Faktaark" visar texten i ett `<pre>` (med `textContent`, aldrig `innerHTML`) och har en kopieringsknapp. Exportknappen heter "Faktaark (Markdown)". |

Ingen JSON-export. Beroenden går bara nedåt: `factsheet` använder `rules`,
`chart`, `aspects` och `asteroids`, men `rules` använder ingenting från
`natal`.

**Text ur data.** Asteroidnamnen har redan passerat `core/text.safe_name`
när `asteroids.csv` lästes. Alias och ortnamn skrivs med Markdown-skydd: varje
`\ ` * _ [ ] < > & | # ! ~` får ett omvänt snedstreck före sig. Ett alias
kan då inte bli en länk, en bild eller HTML när filen öppnas i en
Markdown-läsare. Aliaset kan inte innehålla radbrytningar (`api._alias`).

## 2. Begrepp och namn

**Faktorer**, i faktorordningen: Solen, Månen, Merkurius, Venus, Mars,
Jupiter, Saturnus, Uranus, Neptunus, Pluto, Nordnoden (medel), Lilith
(medel), Chiron, Ceres, Pallas, Juno, Vesta, Lyckopunkten, Vertex, ASC och
MC. DSC och IC redovisas i ASC- och MC-blocken. Sann nod och sann Lilith
används inte. Ceres–Vesta är faktorer i aspekterna (R16), men inte i
figurerna, asteroidkontakterna eller mittpunkten.

**Punktordning** (för sortering vid lika orb och för gruppnamn i R1): namnlistan
i uppdragets ordning, alltså Solen, Månen, Merkurius, Venus, Mars, Jupiter,
Saturnus, Uranus, Neptunus, Pluto, Nordnoden, Sydnoden, Lilith, Chiron,
Ceres, Pallas, Juno, Vesta, Lyckopunkten, Vertex, ASC, MC, DSC, IC.

**Före och efter**: `d = difference(faktor, mål)` i (−180°, 180°]. Är d < 0
står faktorn före, är d > 0 står den efter. **Beslut:** är d exakt 0 skrivs
"på" (till exempel "0°00′ på IC").

**Orb**: |vinkelavstånd − aspektens vinkel| på otrunkerade longituder.
Orben skrivs trunkerad till minuter. Gränser är inklusiva och jämförs med
det exakta värdet.

**Sortering efter orb.** **Beslut:** orbar räknas som lika när de skrivs
lika, alltså i hela minuter. Lika orbar sorteras efter punktordningen och
sedan efter namn. Skälet är att samma aspekt mot ASC och DSC (eller MC och
IC) annars skulle sorteras efter flyttalsbrus i sista decimalen, trots att
båda står som till exempel 1°46′.

**Grader** skrivs "10°06′ Stenbocken" (trunkerat). **Decimaltal** skrivs med
decimalkomma och trunkeras, till exempel 0,41×.

**Asteroider** skrivs med sitt namn från `asteroids.csv` och MPC-numret,
till exempel "Lilith (MPC 1181)". Det skiljer asteroiden Lilith från
faktorn Lilith.

## 3. Reglerna, som de tillämpas

### R1 Figurer

Punkter: Solen–Pluto, Nordnoden, Lilith, Chiron, ASC och MC, samt DSC och
IC enligt steg B. Vinklarna räknas direkt ur longituderna, inte ur
aspektberäkningen. Varje ben får ha en orb på högst 5°00′, utom
kvinkunxerna i en yod, som får ha högst 2°30′, samma gräns som de mindre
aspekterna (R17). Yodens sextil har 5°00′ som andra ben.

Ordningen är A, B och C, sedan sökning, D och E:

- **A:** två punkter som ligger högst 1° ifrån varandra hamnar i samma
  grupp, och det gäller kedjevis (union–find över alla par). Gruppen heter
  efter sina punkter i punktordningen, till exempel "Uranus/ASC". Ett bens
  orb är den minsta orben för den aspekten mellan någon punkt i den ena
  gruppen och någon punkt i den andra.
- **B:** därefter tas DSC och IC bort, utom när de ingår i en grupp med en
  annan punkt.
- **C:** inga par av axlar (ASC, MC, DSC och IC sinsemellan) räknas när
  ett bens orb bestäms (beslut G2, ändrat).
- **Sökning:** alla kombinationer av olika grupper prövas mot definitionerna:
  - T-kvadrat: en opposition och två kvadrater.
  - Stort kors: två oppositioner och fyra kvadrater.
  - Stortrigon: tre trigoner.
  - Liten stortrigon: en trigon och två sextiler.
  - Drake: tre trigoner, en opposition och två sextiler.
  - Mystisk rektangel: två oppositioner, två sextiler och två trigoner.
  - Yod: en sextil och två kvinkunxer från en spets till sextilens båda
    punkter.
  En figur identifieras av sin mängd av grupper; rollerna (spets i en
  T-kvadrat eller yod, oppositionspunkt i en drake) följer av mängden.
- **D:** figurer av samma typ sorteras efter vidaste ben, stigande, och vid
  lika vidaste ben efter gruppnamnen i punktordningen. De behålls i tur och
  ordning. En figur som delar alla punkter utom en med en redan behållen
  figur av samma typ hoppas över.
- **E:** en figur vars alla grupper ingår i en behållen större figur som
  innehåller den typen redovisas inte. Ett stort kors innehåller
  T-kvadrater. En drake innehåller stortrigoner och små stortrigoner.
- **Stellium:** minst tre av Solen–Pluto i samma tecken, eller i samma hus.
  Det redovisas per tecken och per hus. A–E gäller inte för stellium.

En figur redovisas med typ, grupper, varje ben (aspekt och orb, med R14) och
det vidaste benet. Ordningen är: stort kors, drake, mystisk rektangel,
T-kvadrat, stortrigon, liten stortrigon, yod. Inom en typ gäller ordningen
från D. Yoden är inte del av någon större figur i E, så den redovisas även
när den delar punkter med en annan figur.

**Tomt ben:** raden för en T-kvadrat slutar med punkten mittemot spetsen,
"; tomt ben: 10°10′ Väduren, hus 7". Det är spetsens egen grad och minut i
motsatt tecken, trunkerad som positionen. Huset bestäms som för planeterna;
mittemot en axel är det huset vars kusp den motsatta axeln är. Är spetsen en
grupp räknas från gruppens första punkt i punktordningen, och den anges:
"hus 7 (mittemot Uranus)". T-kvadrater i ett stort kors redovisas inte (E)
och får därför inget tomt ben. Skälet är att den som skriver utifrån
faktaarket aldrig ska behöva räkna fram punkten själv.

Yoden stod tidigare i R10. Den använder samma punkter och samma steg A–E
som de andra figurerna, och samma orb för kvinkunxen som R17, så den kräver
inga nya beräkningar. Kvinkunxernas gräns gör att sextilens gräns bara kan
nås när en grupp (A) ingår, eftersom sextilens orb annars högst är summan
av kvinkunxernas. Referensdiagrammet har ingen yod.

### R2 Asteroidkontakter

Bara rader med status ok. En asteroid som står i flera grupper räknas en
gång, och identiteten är MPC-numret (tio namn förekommer två gånger i
listan). Ceres, Pallas, Juno och Vesta (MPC 1–4) är faktorer enligt R16 och
ingår inte här, varken som asteroid eller som mål.

| Aspekt | Gräns | Mot |
|---|---|---|
| konjunktion | 2°00′ | ASC, MC, DSC, IC, Solen–Pluto, Nordnoden, Sydnoden, Lilith, Chiron, Lyckopunkten, Vertex |
| sextil, kvadrat, trigon | 0°30′ | samma utom DSC, IC och Sydnoden |
| opposition | 0°30′ | Solen–Pluto, Lilith, Chiron, Lyckopunkten, Vertex |

En opposition mot ASC, MC eller Nordnoden fångas som konjunktion med DSC,
IC eller Sydnoden. Vertex har samma gränser som ASC och MC och prövas
dessutom i opposition, eftersom antivertex inte är något mål (tillagt efter
granskningen av facitfilen; RULES_VERSION förblir 1, eftersom ingen
rapport har tagits fram med regelverket). Applicerande eller separerande anges inte, eftersom
kontakterna inte kommer från aspektberäkningen.

Konjunktionsgränsen höjdes från 1°30′ till 2°00′ efter granskningen av
facitfilen (RULES_VERSION förblir 1). I faktorblocket delas kontakterna i
två listor: "Asteroider kring [faktorn]" (konjunktionerna) och
"Asteroidaspekter" (övriga), båda sorterade efter orb.

### R3 Axel- och husgränser

Varje faktor jämförs med ASC, MC, DSC, IC och kusparna 2, 3, 5, 6, 8, 9,
11 och 12 (kusparna 1, 4, 7 och 10 är axlarna och redovisas bara en gång).
Gränsen är 1°00′. ASC jämförs inte med ASC eller DSC, och MC inte med MC
eller IC. Utdata blir till exempel "0°43′ före IC".

### R4 Solnärhet

Gäller Merkurius, Venus, Mars, Jupiter och Saturnus, med |difference(planet,
Solen)| på longitud. Cazimi är högst 0°17′, förbränd högst 8°30′ och under
strålarna högst 17°00′. Bara den snävaste kategorin anges.

### R5 Hastighet och station

- Kvoten är |hastighet| / medelvärde för Merkurius–Pluto. Farten
  trunkeras först till hela bågsekunder, så som den skrivs ut (beslut G1).
  Kvoten räknas exakt, med `Fraction`, och skrivs trunkerad till två
  decimaler.
- Klass: nära station om kvoten < 0,1, annars långsam om kvoten < 0,5,
  annars ingen klass. Kvoten är exakt, så ett gränsfall avgörs inte av
  avrundning.
- Ingen hastighetsklass för Solen, Månen, Chiron, noden, Lilith,
  Lyckopunkten, Vertex, ASC eller MC (inga medelvärden).
- **Station** för Merkurius–Pluto och Chiron: för k = 1…400 prövas
  intervallen [jd, jd+k] stegvis på båda sidor av födelsen. Varje steg är
  ett dygn, och en station är där hastighetens tecken skiftar (retrograd är
  v < 0). Det första k som ger ett teckenbyte avgör. Bytet förfinas med
  intervallhalvering tills intervallet är högst en timme, och
  stationstiden är intervallets mittpunkt. Ger samma k ett teckenbyte på
  båda sidor väljs den närmaste efter förfining, och vid exakt lika avstånd
  den före födelsen.
  - Utdata: antal hela dygn (trunkerat), före eller efter födelsen, och om
    planeten blir retrograd eller direkt vid stationen (i tidens riktning).
  - Hittas ingen station inom ±400 dygn skrivs det ut. Det ska inte hända
    för datum 1900–2099.

Kontroll mot referensdiagrammet: kvoterna, avrundade till två decimaler i
testet, är exakt Astro-Seeks för Merkurius–Pluto (G1).

### R6 Värdighet

Moderna härskare för eget tecken; exil i motsatt tecken. Upphöjelse enligt
traditionen; fall i motsatt tecken. Uranus, Neptunus och Pluto har ingen
upphöjelse. En planet kan ha två värdigheter, till exempel Merkurius i
Jungfrun (eget tecken och upphöjelse). Då anges båda.

### R7 Element, modalitet, polaritet och hemisfärer

Räkna Solen–Pluto utan viktning. ASC och MC redovisas separat. Eld och luft
är maskulina, jord och vatten feminina. Hemisfärer efter hus: östra 10–3,
västra 4–9, över horisonten 7–12, under 1–6.

### R8 Härskare

- Varje hus får härskaren över kuspens tecken. Varje inneslutet tecken får
  också sin härskare. Ett tecken är inneslutet när ingen kusp ligger i det;
  det står då i det hus där tecknet börjar.
- Härskarens tecken och hus anges.
- I faktorblocket står vilka hus planeten härskar över, och vilka
  inneslutna tecken den härskar över.
- **Härskarkedja** för varje faktor: faktorns tecken ger härskaren, och
  härskarens tecken ger nästa härskare, och så vidare. Kedjan slutar när en
  planet återkommer. Ändpunkten är antingen en slutdispositor (en planet i
  eget tecken) eller en sluten krets (en cykel). Kretsen skrivs från den
  planet i cykeln som kommer först i punktordningen. Alla ändpunkter i
  horoskopet redovisas i strukturavsnittet.
- **Ömsesidig reception:** två planeter i varandras tecken (moderna
  härskare).

### R9 ASC/MC-mittpunkten

`mid = ASC + difference(MC, ASC) / 2` (den kortare bågen). Konjunktioner på
högst 1°30′ med Solen–Pluto, Nordnoden, Lilith, Chiron, Lyckopunkten och
Vertex. **Beslut:** ASC och MC prövas inte, eftersom mittpunkten är bildad
av dem. Ceres–Vesta prövas inte heller: R16 gör dem till faktorer bara i
aspekterna, och regeltexten räknar därför upp punkterna i stället för att
säga "faktorerna".

### R10 Inte med i version 1

Sol/Måne-mittpunkten, kontakter mellan asteroider utöver aspekterna mellan
Ceres, Pallas, Juno och Vesta (R16) och asteroider på huskuspar. De mindre
aspekterna fanns inte i listan; de är nu med genom R17. Yod stod i listan;
den är nu en figur i R1. Fixstjärnor stod i listan; de är nu med genom R23,
bara som konjunktion på longitud.

### R11 Sekt

Dagfödd om Solen står i hus 7–12 (`Chart.day`). Dagplaneter är Solen,
Jupiter och Saturnus; nattplaneter är Månen, Venus och Mars. Merkurius är
dagplanet om (Solen − Merkurius) mod 360 < 180, annars nattplanet. För de
sju klassiska planeterna anges om de är i sekt.

### R12 Planetens glädje

Merkurius hus 1, Månen 3, Venus 5, Mars 6, Solen 9, Jupiter 11, Saturnus 12.

### R13 Husens typ

Hörnhus 1, 4, 7, 10; följande hus 2, 5, 8, 11; fallande hus 3, 6, 9, 12.
Anges för varje faktor med hus. ASC och MC står på kusparna 1 och 10 och får
ingen hustyp.

### R14 Aspekt över teckengräns

Teckenavståndet är `min(d, 12 − d)` för tecknens index. Det ska vara 0 för
konjunktion, 1 för halvsextil, 2 för sextil, 3 för kvadrat, 4 för trigon, 5
för kvinkunx och 6 för opposition. Avviker det flaggas aspekten. Halvkvadrat,
kvintil, sesquikvadrat och bikvintil är inte ett helt antal tecken och
flaggas aldrig. Regeln gäller aspekterna (R16 och R17 inräknade), figurernas
ben (för det par som ger benets orb), asteroidkontakterna, R9 och
fixstjärnorna (R23).

### R15 Sydnoden

Sydnoden = Nordnoden + 180°. En aspekt med vinkeln v mot Nordnoden gäller
också Sydnoden, med vinkeln 180° − v, samma orb och samma riktning
(applicerande eller separerande). Speglingarna är konjunktion ↔ opposition,
sextil ↔ trigon, kvadrat ↔ kvadrat, halvsextil ↔ kvinkunx och halvkvadrat ↔
sesquikvadrat. Kvintil och bikvintil speglas inte, eftersom 108° och 36°
inte är aspekter. Regeln gäller alla aspektlistor (de beräknade, R16 och
R17), både i Nordnodens block och i den andra faktorns block, i formen
"…; alltså Sydnoden sextil Solen (R15)" (eller "Solen sextil Sydnoden" i
Solens block). R14 prövas för det speglade paret på samma sätt som för andra
par. Skälet: Astro-Seeks asteroidsida listar aspekter mot Sydnoden (till
exempel "Pallas Tri-Octile S.Node", 2°14′). Tidigare speglades bara
oppositionen. Ändrat efter granskningen (RULES_VERSION förblir 1).

### R16 Stora asteroider

Ceres, Pallas, Juno och Vesta, med positionen och farten från
asteroidraderna (MPC 1–4 i `asteroids.csv`, från `seas_18.se1`), räknas som
faktorer i aspektberäkningen. De bildar de stora aspekterna med varandra, med
de andra faktorerna och med DSC och IC, med Astro-Seeks orbar:

| Aspekt | Gräns | Med Solen eller Månen |
|---|---|---|
| konjunktion, kvadrat, trigon, opposition | 7°00′ | 10°00′ |
| sextil | 4°00′ | 5°30′ |

Gränsen är inklusiv. Applicerande eller separerande räknas ur farterna på
samma sätt som i aspektberäkningen (en orb som inte ändras räknas som
separerande). Aspekterna mellan de övriga faktorerna kommer som förut från
aspektberäkningen (`natal/aspects.py`), som inte ändras. Raderna märks
"(R16)" och står i samma lista som de beräknade, sorterade efter orb.

Ceres–Vesta ingår inte i figurerna (R1), asteroidkontakterna (R2) eller
ASC/MC-mittpunkten (R9). I bilagan står de kvar i asteroidtabellen, inte i
positionstabellen. Saknar en av dem position (filen saknas, eller
asteroidlistan saknas) består blocket bara av raden "Position: ingen, …
(R16)".

### R17 Mindre aspekter

Halvsextil 30°, halvkvadrat 45°, kvintil 72°, sesquikvadrat 135°, bikvintil
144° och kvinkunx 150°, högst 2°30′ (härlett ur Astro-Seeks listor för
referensdiagrammet: 2°28′ med, 2°34′ inte med), samma gräns med Solen eller
Månen. Gränsen är inklusiv. Orben står inte i Astro-Seeks FAQ. Den är
härledd ur listorna: Nordnoden tri-octile Lilith 2°28′ är med, men varken
Vertex kvintil Juno 2°34′ eller Uranus sesquikvadrat Ceres 2°36′, och det
gäller även utan Solen eller Månen. Den första versionen av R17 hade 2°00′.

De räknas mellan alla faktorer, Ceres–Vesta inräknade, och DSC och IC.
Axlarna aspekterar inte varandra. Applicerande eller separerande som i R16.
I varje block står de i en egen lista, "Mindre aspekter", sorterade efter
orb. De ingår inte i figurerna.

### R18 Tyngdpunkter

Ett eget underavsnitt, "Tyngdpunkter", först i avsnitt 3. Det sammanställer
bara det som redan beräknas: inga nya beräkningar, inga vikter och inga
poäng. Alla rader märks "(R18)". I denna ordning:

1. **Solen, Månen och ASC:** position och hus för Solen och Månen,
   position för ASC.
2. **Horoskopets härskare** (ASC-tecknets härskare) och **MC:s härskare**
   (MC-tecknets härskare), med moderna härskare enligt tabellen i R6, samma
   som i resten av faktaarket. Position, hus, rörelse (direkt eller
   retrograd) och värdighet (R6), samt solnärhet (R4) och ömsesidig
   reception (R8) när de finns.
3. **Snäva aspekter, högst 1°00′:** aspekter mellan faktorerna med exakt
   orb högst 1°00′, inklusivt och jämfört med det exakta värdet (orben
   skrivs trunkerad som vanligt, så 1°00′32″ står som 1°00′ i blocken men
   är inte med här). Två listor:
   - "Snäva stora aspekter": källan (beräknat) eller (R16). R16 hör hit
     eftersom det är samma stora aspekter, bara med Ceres–Vesta.
   - "Snäva mindre aspekter": källan (R17), för sig, eftersom de mindre
     aspekterna har en annan och härledd orb.

   R2-kontakterna tas inte med. Varje par står en gång, med den första
   punkten i punktordningen, inte i båda blocken. Sortering och lika orb
   som i övriga listor. Radtexten är densamma som i faktorblocken, med R14
   och R15. DSC och IC slås ihop med ASC och MC: finns paret X–ASC skrivs
   X–DSC inte som egen rad utan som tillägget "; alltså X <spegelaspekt>
   DSC (R18)", med spegeltabellen i R15; likadant X–MC och X–IC. Skälet är
   att DSC och IC alltid ligger mitt emot ASC och MC, så raden mot DSC
   eller IC säger inget nytt. Kvintil och bikvintil speglas inte, så en
   kvintil mot ASC får inget tillägg, och en kvintil mot DSC står som egen
   rad.
4. **Stora aspekter mellan planeterna:** för var och en av Solen–Pluto
   antalet aspekter med källan (beräknat) mot någon annan av Solen–Pluto,
   sorterat efter antal (fallande) och vid lika antal i punktordning.
   "Utan stora aspekter mot andra planeter" är de med antal 0. Definitionen
   avser planeterna sinsemellan, så att aspekter mot axlar, noder,
   punkter och asteroider inte räknas.
5. **Planeter i hörnhus:** Solen–Pluto i hus 1, 4, 7 och 10 (R13), per hus
   i husordning, bara hus med planeter.
6. **Element, modalitet och polaritet:** de element, modaliteter och
   polariteter som har 0 planeter (saknas) eller exakt 1 planet (ensam, med
   planetens namn), räknat som i R7 (Solen–Pluto).

En del som inte gav något skrivs "inga". Gränsen 1°00′ står i `rules.py`
(`FOCUS_ORB_ARCMIN`), liksom hustypen och sammanslagningen av axlarna.

### R19–R22: princip

R19–R22 gäller för varje datum, tid och ort och antar ingenting om
referensdiagrammet. De bygger bara på värden som faktaarket redan har:
kusparna, longituderna, farterna, husen, härskartabellen och värdigheterna
(R6), de inneslutna tecknen (R8) och månfasen från `natal/chart.py`. Alla
dessa beroenden har redan använts och redovisats i tidigare rapporter, och
inga nya anrop till efemeriden görs.

### R19 Hus

Ett eget underavsnitt, "Hus", i avsnitt 3 direkt efter "Härskare". Alla
rader märks "(R19)". Det fungerar med både Placidus och Porphyry, eftersom
det bara läser de tolv kusparna. En rad per hus:

    - Hus N (kusp <grad> <tecken>, <storlek>): härskare <planet>[, retrograd][, <värdighet>], i <tecken> i hus <M>; planeter: <…>; övriga: <…> (R19)

- **Storlek:** nästa kusp − kuspen, mod 360 (så att ett hus över 0° blir
  rätt), trunkerad.
- **Härskare:** kusptecknets härskare enligt R6 (moderna härskare), med
  "retrograd" om farten är negativ och värdigheten (R6) om den har någon;
  flera värdigheter skrivs med "och", till exempel "exil och fall".
- **Planeter:** Solen–Pluto i huset, i punktordning, annars "inga".
- **Övriga:** Nordnoden, Sydnoden, Lilith, Chiron, Ceres, Pallas, Juno,
  Vesta, Lyckopunkten och Vertex i huset, i punktordning, annars "inga".
  Ceres–Vesta utan position står inte med.
- **Inneslutna tecken:** för varje inneslutet tecken i huset läggs
  "; innesluter <tecken>, härskare <planet>[, retrograd][, <värdighet>],
  i <tecken> i hus <M>" till före "(R19)", med samma form för härskaren som
  i husraden. Tecknen står i den ordning zodiaken passerar dem från kuspen,
  så att ett hus över 0° får Fiskarna före Väduren.

En punkt exakt på en kusp hör till huset som börjar där, som i resten av
faktaarket. Därefter fyra rader, var och en "inga" när de är tomma:

- "Tecken på två kuspar": varje tecken med mer än en kusp, med husen. Vid
  höga latituder kan ett tecken ha tre kuspar; de står då alla.
- "Härskare i eget hus": hus vars kusphärskare står i huset.
- "Ömsesidigt husutbyte": två hus vars kusphärskare står i varandras hus,
  "hus X och hus Y", varje par en gång med det lägsta husnumret först.
- "Hus utan planeter": husen utan någon av Solen–Pluto.

### R20 Månfas

Vinkeln (Månen − Solen) mod 360, samma som `Chart.moon_phase`, skriven
trunkerad. Fasen tas med `chart.phase_index` ur `PHASE_NAMES` och
`PHASE_START` (oförändrade): åtta faser om 45° från 0°, och en gräns hör
till fasen som börjar där. Svenska namn: nymåne, tilltagande skära, första
kvarteret, tilltagande gibbös måne, fullmåne, spridande fas, sista
kvarteret och balsamisk fas. Raden "- Månfas: <vinkel>, <fas> (R20)" står
i både Solens och Månens block. Fasen avgörs av den exakta vinkeln, inte
den trunkerade: 269°59′59″ är spridande fas. Referensdiagrammet har
270°03′, sista kvarteret, nära gränsen 270°.

### R21 Morgon- eller aftonstjärna

För Merkurius och Venus: elongationen planeten − Solen på longitud, i
−180…+180°. Negativ: morgonstjärna (står väster om Solen och går upp före
den). Positiv: aftonstjärna (står öster om Solen och går ner efter den).
Exakt 0: i konjunktion med Solen. Avståndet skrivs trunkerat, till exempel
"- Morgon- eller aftonstjärna: aftonstjärna, 18°53′ öster om Solen (R21)".

R21 säger ingenting om huruvida planeten syns. Om en planet nära Solen
syns beror på latitud, ekliptikans lutning mot horisonten, planetens
latitud och ljusstyrka och himlens ljus; att läsa synlighet ur
elongationen är ett känt fel, och därför står det uttryckligen i regeln.

### R22 Grad 0° eller 29°

För Solen–Pluto, Nordnoden, Sydnoden, Lilith, Chiron, ASC och MC: när den
trunkerade graden i tecknet är 0 eller 29, samma grad som positionen
skrivs med, står raden "- Grad: 29° i tecknet (R22)" eller "- Grad: 0° i
tecknet (R22)" i faktorns block. Sydnodens rad står i Nordnodens block som
"- Grad, Sydnoden: …". Raden står bara när regeln gäller. Asteroiderna,
Lyckopunkten och Vertex omfattas inte. 28°59′ är alltså inte med, så
Merkurius 28°59′ Stenbocken i referensdiagrammet får ingen rad, men
Neptunus 29°53′ Skorpionen får det.

### R23 Fixstjärnor

Sexton stjärnor, i denna ordning, med namn och beteckning i
`sefstars.txt`: Algol (bePer), Alcyone (etTau), Aldebaran (alTau), Capella
(alAur), Sirius (alCMa), Procyon (alCMi), Regulus (alLeo), Alkaid (etUMa),
Algorab (deCrv), Spica (alVir), Arcturus (alBoo), Alphecca (alCrB), Antares
(alSco), Vega (alLyr), Deneb Algedi (deCap) och Fomalhaut (alPsA). De slås
upp med beteckningen (`,alLeo`), inte med namnet, eftersom katalogen har
flera namn för samma stjärna (Regulus och Magha, Alkaid och Benetnash).
Namnet som biblioteket returnerar måste sluta med den beteckning som
begärdes.

- **Källa:** `data/ephe/sefstars.txt` från github.com/aloistr/swisseph,
  commit `e28c26536716e03c4530c93d08996e8d1fbb6a23`, SHA-256
  `a9e3fbc1ac121f36458e2829848b41913d5d13b90c2b8c905bfb3811cea55599`.
  Filen är obligatorisk: saknas den eller har den en annan kontrollsumma
  startar appen inte. Positionen är skenbar, geocentrisk och tropisk, som
  för planeterna (`swe.fixstar2_ut` med `FLG_MOSEPH`).
- **Aspekt:** bara konjunktion, och bara på longitud. Latitud, deklination,
  parallell och paran används inte.
- **Gräns:** 1°00′ (`FIXED_STAR_ORB_ARCMIN`), inklusiv, jämförd med den
  exakta orben.
- **Mot:** samma punkter som asteroidernas konjunktioner i R2
  (`FIXED_STAR_TARGETS = ASTEROID_TARGETS[CONJUNCTION]`): ASC, MC, DSC, IC,
  Solen–Pluto, Nordnoden, Sydnoden, Lilith, Chiron, Lyckopunkten och
  Vertex. Ceres–Vesta prövas inte.
- **Före, efter och på** som i avsnitt 2, med faktorn mot stjärnan:
  `d = difference(faktor, stjärna)`. "Regulus 0°34′ före" betyder att
  faktorn står 0°34′ före Regulus, alltså lägre i zodiaken.
- **Sortering:** efter orben som den skrivs (hela minuter), sedan i
  ordningen ovan.
- **R14:** står stjärnan i ett annat tecken än faktorn får den
  ", över teckengräns (R14)", som alla kontakter i faktaarket.

I faktorblocket står raden direkt efter "Asteroider kring [faktorn]" (R2),
i samma block som den:

    - Fixstjärnor: Regulus 0°34′ före; Spica 0°12′ efter (R23)

DSC, IC och Sydnoden redovisas i ASC-, MC- och Nordnodens block, som i R2,
på en egen rad: "- Fixstjärnor, DSC: …", som Sydnodens rad i R22. En rad
står bara när någon stjärna är inom gränsen; finns ingen står ingen rad,
till skillnad från de flesta andra regler.

I referensdiagrammet står bara Alkaid inom gränsen: Pluto 27°23′ Jungfrun
står 0°52′ efter den. Närmast därefter är Sirius 1°28′ från MC. Självtestet
kontrollerar att Regulus står på 29°25′ Lejonet (149,4171°, trunkerat).

RULES_VERSION förblir 1, som när R19–R22 lades till.

**Beslut (R16 och R17):** DSC och IC ingår i båda, som i aspektberäkningen,
och redovisas i ASC- respektive MC-blocket. "Samma undantag för axlarna
som i dag" betyder att inget par av ASC, MC, DSC och IC sinsemellan räknas.

## 4. Faktaarkets form

Raderna i avsnitt 3–6 märks "(beräknat)" när värdet kommer direkt från
beräkningen, och annars med regeln de bygger på, till exempel "(R6)".
Huvudet och reglerna är metadata och märks inte. En regel som inte gav
något skrivs ut som "ingen" eller "inga", så att läsaren ser att regeln är
prövad.

1. **Huvud:** alias, lokal tid med förkortning och UTC-offset, UTC, ort,
   koordinater, tidszon, hussystem, regelversion och appversion. Huvudet
   innehåller inget dagens datum, så samma indata ger samma fil.
2. **Regler:** en rad per regel R1–R23. Varje värde, till exempel gränser,
   medelvärden och tabeller, genereras ur `rules.py`.
3. **Horoskopets struktur:**
   - tyngdpunkter (R18);
   - figurer;
   - stellium;
   - härskarkedjornas ändpunkter och ömsesidig reception;
   - inneslutna tecken;
   - hus (R19): en rad per hus, tecken på två kuspar, härskare i eget hus,
     ömsesidigt husutbyte och hus utan planeter;
   - element, modalitet och polaritet (plus ASC och MC);
   - hemisfärer;
   - dag eller natt;
   - ASC/MC-mittpunkten.
4. **Faktorer:** ett block per faktor i faktorordningen. Varje rad står med
   bara där den gäller:

   | Rad | Gäller |
   |---|---|
   | position (tecken, grad), hus | alla; ASC och MC utan hus; Ceres–Vesta utan position: bara den raden (R16) |
   | DSC respektive IC | ASC, MC |
   | Sydnoden (R15) | Nordnoden |
   | grad 0° eller 29° i tecknet (R22), bara när den gäller | Solen–Pluto, Nordnoden (även Sydnoden), Lilith, Chiron, ASC, MC |
   | rörelse: direkt eller retrograd, fart per dygn | Solen–Pluto, Nordnoden, Lilith, Chiron, Ceres–Vesta |
   | hastighetsklass och kvot (R5) | Merkurius–Pluto |
   | närmaste station (R5) | Merkurius–Pluto, Chiron |
   | värdighet (R6) | Solen–Pluto |
   | sekt (R11) | de sju klassiska |
   | glädje (R12) | de sju klassiska |
   | husets typ (R13) | alla utom ASC och MC |
   | axel- och husgräns (R3) | alla |
   | solnärhet (R4) | Merkurius–Saturnus |
   | morgon- eller aftonstjärna (R21) | Merkurius, Venus |
   | månfas (R20) | Solen, Månen |
   | härskar över (R8) | Solen–Pluto |
   | härskare och kedja (R8) | alla |
   | aspekter, sorterade efter orb (beräknat, R14, R15, R16) | alla; ASC-blocket även DSC:s, MC-blocket även IC:s |
   | mindre aspekter, sorterade efter orb (R14, R15, R17) | alla; ASC-blocket även DSC:s, MC-blocket även IC:s |
   | asteroider kring faktorn: konjunktioner (R2) | alla utom Ceres–Vesta; ASC även DSC, MC även IC, Nordnoden även Sydnoden |
   | fixstjärnor inom 1°00′ (R23), bara när någon finns | som ovan; DSC, IC och Sydnoden på egna rader |
   | asteroidaspekter: övriga (R2) | som asteroider kring faktorn |

5. **Asteroidkontakter samlade:** först konjunktionerna, sedan övriga
   aspekter, båda sorterade efter orb (lika orb: punktordning, sedan
   asteroidens namn).
6. **Bilaga:**
   - alla positioner: faktorerna utom Ceres–Vesta, Sydnoden, DSC, IC och de tolv kusparna,
     med longitud, tecken, grad, hus och fart. Lyckopunkten, Vertex och
     axlarna följer husen och vrider sig ett varv per dygn, så deras fart
     skrivs "–";
   - alla 196 asteroidrader i listans ordning, med grupp, namn, MPC-nummer,
     position, hus och status.

## 5. Tester

Förväntade värden räknas för hand eller med oberoende kod i testet. De
räknas aldrig genom att köra `factsheet.py` för att få fram facit.

- `test_rules.py`:
  - varje tecken har exakt en härskare;
  - exil och fall står i motsatt tecken till eget tecken och upphöjelse;
  - Uranus, Neptunus och Pluto har ingen upphöjelse;
  - glädje och sekt följer R11–R12;
  - hustyperna täcker hus 1–12 exakt en gång.
- `test_factsheet_rules.py`: varje regel prövas med påhittade positioner,
  med gränsfall exakt på gränsen och strax över, och över 0°/360°. R1 har
  ett test per figurtyp, ett för var och en av A–E, och ett som visar att
  benet mäts från den gruppunkt som ger minst orb. R16 och R17 prövas för
  varje aspekt på gränsen och strax över, åt båda hållen, med och utan
  Solen och Månen, med axlarna och med R14 för halvsextil och kvinkunx.
  Applicerande eller separerande jämförs dessutom med `natal/aspects.py`.
  R18 prövas för gränsen exakt 1°00′ och 1e-9° utanför åt båda hållen,
  sammanslagningen ASC/DSC och MC/IC (även att kvintil och bikvintil mot en
  axel inte får tillägg), ett par en gång, lika orb, saknas och ensam, en
  planet utan stora aspekter och härskare med och utan solnärhet och
  reception.
- `test_factsheet_r19_r22.py`: yod (inom orb, kvinkunx 2°31′, sextil
  5°01′ genom en grupp, D med två spetsar, yod bredvid en liten
  stortrigon); R19 med ett och två inneslutna tecken i samma hus, över 0°,
  samma tecken på två och tre kuspar, härskare retrograd, i eget tecken, i
  upphöjelse, i exil och i fall, härskare i eget hus, ömsesidigt husutbyte
  (varje par en gång), hus utan planeter men med övriga punkter, Ceres–Vesta
  utan position och en punkt exakt på en kusp; R20 varje fas, exakt på och
  1e-9° före varje gräns; R21 negativ, positiv och exakt 0, över 0°/360°;
  R22 0°00′, 0°59′, 1°00′, 28°59′, 29°00′, 29°59′ och Sydnoden; och ett
  påhittat diagram norr om polcirkeln (Tromsø 2001-06-21 12.00 lokal tid,
  Porphyry) som byggs utan fel.
- `test_factsheet_rules.py`, R23: gränsen 1°00′ exakt och 1e-9° utanför
  åt båda hållen, före, efter och på, över 0°/360° med R14, lika skriven
  orb (ordningen i `FIXED_STARS`), målen (inte Ceres–Vesta) och att bara
  konjunktionen räknas. `test_factsheet.py`: raderna i blocken, DSC och
  Sydnoden på egna rader och ingen rad utan träff.
- `tests/core/test_ephemeris.py`: saknad katalog (`EphemerisFileMissing`),
  okänd beteckning (`EphemerisError`), fel stjärna tillbaka och Regulus i
  referensdiagrammet. `test_selftest.py`: katalogen är obligatorisk och
  fäst med sin kontrollsumma.
- `test_factsheet_astroseek.py`: acceptanstest för R16 och R17 mot två
  listor från Astro-Seek för referensdiagrammet, med standardinställningar
  och alla mindre aspekter påslagna, enligt jämförelseregeln 1.8:
  - `fixtures/astroseek_1970_minor.txt` (horoskopsidan): faktaarkets mindre
    aspekter utan Ceres–Vesta är exakt dess 15 rader, med par, aspekt, orb
    och riktning. Sidan listar inga aspekter mot Sydnoden, så
    R15-speglingarna jämförs inte här.
  - `fixtures/astroseek_1970_asteroid_aspects.txt` (asteroidsidan): varje
    rad finns i faktaarket med samma par, aspekt och orb (raden mot
    S.Node som R15-spegling), och omvänt varje R16- och R17-rad med
    Ceres–Vesta, utom mot DSC och IC, som sidan inte listar. Riktningen
    jämförs inte: asteroidsidan anger den omvänt jämfört med horoskopsidan
    för samma par (till exempel Mercury Octile Mars, Fortune Conjunction
    Sun), och en oberoende kontroll ger horoskopsidan rätt. Ett uttryckligt
    gränsfall, som Enterprise: Ceres sextil Vertex, vår orb 1°51′57″ mot
    Astro-Seeks 1°52′ (Vertex rör sig snabbt). Både 1°51′ och 1°52′ godtas,
    bara för det paret, och fallet redovisas.
  - riktningen för varje R16- och R17-rad (speglingarna inräknade) prövas
    oberoende: orben räknad 10 minuter före och 10 minuter efter födelsen.
- `test_stations.py`:
  - sökningen mot en påhittad hastighetsfunktion (teckenbyte på känd tid,
    båda sidor, lika avstånd);
  - referensdiagrammets stationer mot oberoende stegning i testet;
  - R5-kvoterna för referensdiagrammet mot Astro-Seeks.
- `test_factsheet.py`:
  - facitfilen `tests/natal/fixtures/faktaark_1970.md` byte för byte;
  - samma indata ger samma text två gånger;
  - avsnittet "Regler" stämmer med konstanterna (ändras en konstant ändras
    texten);
  - Markdown-skydd av alias.
- `test_api.py`: faktaarket i resultatet, huvudet och filnamnet `.md`,
  även utan asteroidlista.
- `tools/verify/browser_flow.py` (körs för hand): fliken, texten och
  nedladdningen.

Facitfilen är ett lås mot oavsiktliga ändringar, inte ett bevis på att
reglerna är rätt tillämpade; det beviset är enhetstesterna. Den innehåller
appversionen, så den genereras om när versionen höjs. Inga kunddata finns i
repot, bara referensdiagrammet och påhittade positioner.

## 6. Kontroller mot referensdiagrammet (gjorda före bygget)

- **Stationer** (stegning per dygn, inte förfinad):
  - Merkurius +4 dygn, Venus −247, Mars −177, Jupiter +50, Saturnus +3,
    Uranus +13, Neptunus +62, Pluto −2;
  - alla ligger inom ±400 dygn, och sökningen tar under 0,1 s.
- **R5-kvoterna:** se G1 nedan.

## 7. Det som inte ändras

- Ingen nätåtkomst, och `test_security.py` går igenom.
- Ingen ändring av säkerhetsmodellen, aspektberäkningen eller exporterna
  i Astro-Seeks format.
- Värden trunkeras och avrundas aldrig.

## 8. Frågor och beslut

**G1. R5-medelvärdena återger inte Astro-Seeks kvoter från de exakta
hastigheterna.**

| Planet | Vår fart (°/dygn) | Kvot exakt | Kvot med fart trunkerad till hela ″ | Astro-Seek |
|---|---|---|---|---|
| Merkurius | 0,568179 | 0,4108 | 0,4107 | 0.41 |
| Venus | 1,258316 | 1,0503 | 1,0501 | 1.05 |
| Mars | 0,745761 | 1,4232 | 1,4228 | 1.42 |
| Jupiter | 0,136847 | 1,6527 | 1,6506 | 1.65 |
| Saturnus | −0,005500 | 0,1642 | 0,1575 | 0.16 |
| Uranus | 0,011662 | **1,0141** | 0,9903 | 0.99 |
| Neptunus | 0,030471 | **4,7611** | 4,7309 | 4.73 |
| Pluto | −0,000920 | **0,2421** | 0,2193 | 0.22 |

Våra farter stämmer med Astro-Seeks till bågsekunden (trunkerat). Med
medelvärdena i uppdraget och den exakta farten blir Uranus 1,01, Neptunus
4,76 och Pluto 0,24 efter avrundning. Med farten trunkerad till hela
bågsekunder, som Astro-Seek skriver den, stämmer alla åtta. Medelvärdena
är alltså räknade ur de utskrivna farterna. Klassen (nära station, långsam)
blir densamma i referensdiagrammet med båda sätten.

**Beslut G1:** kvoten räknas på farten trunkerad till hela bågsekunder.
Medelvärdena i uppdraget behålls.

**G2. Gäller C bara ASC–MC, eller alla par av axlar?** När DSC eller IC
ingår i en grupp (steg B) kan ett ben få orb 0°00′ från paret ASC–DSC
eller MC–IC, eller en exakt kvadrat från ASC–IC eller MC–DSC. Axlarna
aspekterar inte varandra i appens aspektberäkning. Referensdiagrammet påverkas
inte: där bildar bara Uranus och ASC en grupp, och DSC och IC tas bort.

**Beslut G2 (ändrat efter granskningen av facitfilen):** inga par av axlar
räknas, alltså varken ASC–MC, ASC–DSC, MC–IC, ASC–IC, MC–DSC eller DSC–IC.
Annars får en punkt nära IC ett skenbart exakt ben mot MC, till exempel
"Månen/IC opposition MC 0°00′ (mätt IC–MC)", när den verkliga oppositionen
Månen–MC är 0°43′. Ändringen påverkar inga figurer i referensdiagrammet.
RULES_VERSION förblir 1, eftersom ingen rapport har tagits fram med det
tidigare regelverket.
