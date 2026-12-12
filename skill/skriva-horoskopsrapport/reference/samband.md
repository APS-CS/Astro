# Samband

De fasta sambanden mellan tecken, planeter, hus och aspekter, och reglerna för hur de kombineras i en tolkning. Sambanden är desamma i alla horoskop. Det som skiljer horoskopen åt står i faktaarket.

Tabellerna i avsnitt 1 följer `rules.py` i AstroNatal (R6, R7, R11–R13). Om en uppgift här och i faktaarket skiljer sig åt gäller faktaarket. Betydelserna för varje planet, tecken, hus och punkt står i `planeter.md`, `tecken.md`, `hus.md`, `aspekter.md` och `punkter.md`.

## Innehåll

1. Tecknen
2. Planeterna
3. Husen och axlarna
4. Aspekterna och figurerna
5. Kombinationsregler
6. Tillstånd som ändrar hur en planet verkar
7. Övriga regler i faktaarket

## 1. Tecknen

Härskare enligt R6 (moderna härskare). Exil är tecknet mitt emot ett tecken planeten härskar över. Upphöjelse och fall följer traditionen: fall är tecknet mitt emot upphöjelsen. Uranus, Neptunus och Pluto har ingen upphöjelse.

| Tecken | Element | Modalitet | Polaritet | Härskare | Upphöjd | Exil | Fall | Naturligt hus | Mittemot |
|---|---|---|---|---|---|---|---|---|---|
| Väduren | eld | kardinal | maskulin | Mars | Solen | Venus | Saturnus | 1 | Vågen |
| Oxen | jord | fast | feminin | Venus | Månen | Pluto | ingen | 2 | Skorpionen |
| Tvillingarna | luft | rörlig | maskulin | Merkurius | ingen | Jupiter | ingen | 3 | Skytten |
| Kräftan | vatten | kardinal | feminin | Månen | Jupiter | Saturnus | Mars | 4 | Stenbocken |
| Lejonet | eld | fast | maskulin | Solen | ingen | Uranus | ingen | 5 | Vattumannen |
| Jungfrun | jord | rörlig | feminin | Merkurius | Merkurius | Neptunus | Venus | 6 | Fiskarna |
| Vågen | luft | kardinal | maskulin | Venus | Saturnus | Mars | Solen | 7 | Väduren |
| Skorpionen | vatten | fast | feminin | Pluto | ingen | Venus | Månen | 8 | Oxen |
| Skytten | eld | rörlig | maskulin | Jupiter | ingen | Merkurius | ingen | 9 | Tvillingarna |
| Stenbocken | jord | kardinal | feminin | Saturnus | Mars | Månen | Jupiter | 10 | Kräftan |
| Vattumannen | luft | fast | maskulin | Uranus | ingen | Solen | ingen | 11 | Lejonet |
| Fiskarna | vatten | rörlig | feminin | Neptunus | Venus | Merkurius | Merkurius | 12 | Jungfrun |

Merkurius är både härskare och upphöjd i Jungfrun, och både i exil och i fall i Fiskarna.

## 2. Planeterna

| Planet | Härskar över | Upphöjd i | Sekt (R11) | Glädje i hus (R12) |
|---|---|---|---|---|
| Solen | Lejonet | Väduren | dag | 9 |
| Månen | Kräftan | Oxen | natt | 3 |
| Merkurius | Tvillingarna, Jungfrun | Jungfrun | dag om den går upp före Solen, annars natt | 1 |
| Venus | Oxen, Vågen | Fiskarna | natt | 5 |
| Mars | Väduren | Stenbocken | natt | 6 |
| Jupiter | Skytten | Kräftan | dag | 11 |
| Saturnus | Stenbocken | Vågen | dag | 12 |
| Uranus | Vattumannen | ingen | ingen | ingen |
| Neptunus | Fiskarna | ingen | ingen | ingen |
| Pluto | Skorpionen | ingen | ingen | ingen |

## 3. Husen och axlarna

| Hus | Naturligt tecken | Typ (R13) | Hemisfär | Axelpar och dess tema |
|---|---|---|---|---|
| 1 | Väduren | hörnhus | östra, under horisonten | 1–7: jag och den andre |
| 2 | Oxen | följande hus | östra, under horisonten | 2–8: egna och delade resurser |
| 3 | Tvillingarna | fallande hus | östra, under horisonten | 3–9: det nära och det vida |
| 4 | Kräftan | hörnhus | västra, under horisonten | 4–10: rötter och kallelse |
| 5 | Lejonet | följande hus | västra, under horisonten | 5–11: eget skapande och gemenskap |
| 6 | Jungfrun | fallande hus | västra, under horisonten | 6–12: vardagens arbete och det dolda |
| 7 | Vågen | hörnhus | västra, över horisonten | 1–7 |
| 8 | Skorpionen | följande hus | västra, över horisonten | 2–8 |
| 9 | Skytten | fallande hus | västra, över horisonten | 3–9 |
| 10 | Stenbocken | hörnhus | östra, över horisonten | 4–10 |
| 11 | Vattumannen | följande hus | östra, över horisonten | 5–11 |
| 12 | Fiskarna | fallande hus | östra, över horisonten | 6–12 |

Hörnhus verkar mest synligt och direkt, följande hus bygger och befäster, och fallande hus bearbetar och förbereder (tradition).

## 4. Aspekterna och figurerna

| Aspekt | Vinkel | Tecken isär | Karaktär |
|---|---|---|---|
| Konjunktion | 0° | 0 | förenar: funktionerna verkar som en |
| Halvsextil | 30° | 1 | grannar som behöver lära känna varandra |
| Halvkvadrat | 45° | ingen hel | lätt friktion som håller i rörelse |
| Sextil | 60° | 2 | möjlighet som kräver ett första steg |
| Kvintil | 72° | ingen hel | talang, skapande förmåga |
| Kvadrat | 90° | 3 | spänning som driver till handling |
| Trigon | 120° | 4 | lätthet och flöde |
| Sesquikvadrat | 135° | ingen hel | friktion som kräver justering |
| Bikvintil | 144° | ingen hel | talang som mognar |
| Kvinkunx | 150° | 5 | olika behov som kräver ständig justering |
| Opposition | 180° | 6 | motpoler som behöver balans |

Kolumnen "Tecken isär" är grunden för R14: en aspekt över teckengräns har inte tecknens vanliga förhållande och är svagare.

| Figur | Struktur | Läsning |
|---|---|---|
| Spänningsfigur (T-kvadrat) | Opposition med en tredje punkt i kvadrat mot båda | Spänningen samlas i spetsen. Punkten mitt emot spetsen är tom, och dess tecken och hus visar vägen ut |
| Stort kors | Två oppositioner i kvadrat mot varandra | Spänning åt fyra håll som ger uthållighet när den bärs |
| Stortrigon | Tre trigoner i samma element | Lätthet i elementets område, som behöver en riktning för att inte bli passiv |
| Liten stortrigon | Trigon med en tredje punkt i sextil mot båda | Talang som spetsen gör användbar |
| Drake | Stortrigon med en opposition mot en av punkterna | Stortrigonets lätthet får en riktning genom oppositionen |
| Mystisk rektangel | Två oppositioner förbundna av trigoner och sextiler | En stomme där spänningen hålls i balans |
| Yod | Två kvinkunxer mot en spets, med en sextil mellan basens punkter | Spetsen kräver ständig justering. Ingen förutbestämd uppgift |
| Stellium | Många faktorer i samma tecken | Koncentration till tecknets område |

## 5. Kombinationsregler

Varje tolkning sätts ihop ur kontrollerade delar. Regeln anger hur delarna förenas, och betydelsen av varje del hämtas ur respektive betydelsefil.

| Nr | Samband i faktaarket | Regel |
|---|---|---|
| K1 | Planet i tecken i hus | Planeten är **vad** (kraften), tecknet **hur** (sättet) och huset **var** (livsområdet) |
| K2 | Härskaren över hus X står i hus Y (R19) | X:s område tar sig uttryck genom Y:s område, eller leds därifrån |
| K3 | Härskare i eget hus (R19) | Området står stadigt på egen grund |
| K4 | Ömsesidigt husutbyte (R19) | De två områdena är sammanflätade och stöder varandra |
| K5 | Tecken på två kuspar, eller inneslutet tecken (R8, R19) | En planet styr två områden, eller ett tecken saknar egen ingång. Härskaren blir nyckeln, och uttrycket kan ta tid att hitta |
| K6 | Hus utan planeter (R19) | Huset är inte tomt. Det verkar genom sin härskare |
| K7 | Aspekt mellan A och B | A:s och B:s funktioner samverkar (konjunktion, trigon, sextil) eller måste förhandlas (kvadrat, opposition, kvinkunx). Ju snävare orb, desto tydligare |
| K8 | Applicerande eller separerande | En applicerande aspekt är under utveckling. En separerande har redan satt sin prägel |
| K9 | Ömsesidig reception (R8) | Planeterna samarbetar som om de hade bytt plats, även om båda står svagt |
| K10 | Härskarkedja, slutdispositor, sluten krets (R8) | Kedjans slut, eller den slutna kretsen, är horoskopets centrum |
| K11 | Figur (R1) | Läs figuren som helhet först (avsnitt 4) och därefter varje punkt i den |
| K12 | Tecknet på kuspen är mitt emot husets naturliga tecken | Husets naturliga motiv och tecknets ton byter plats. Området levs genom motsatsen |
| K13 | Spänning av vilket slag som helst | Följs alltid av en väg ut som går att peka ut i horoskopet: ett tomt ben, en harmonisk aspekt, härskarens placering eller ett element som saknas (`tolkning.md`) |

## 6. Tillstånd som ändrar hur en planet verkar

| Tillstånd | Regel | Läsning (tradition, jordad) |
|---|---|---|
| Eget tecken, upphöjelse | R6 | Verkar med lätthet och självklarhet |
| Exil, fall | R6 | Verkar på ett annat sätt än det vanliga, inte sämre. Kräver medvetenhet och ger ofta ett eget uttryck |
| Retrograd | Faktorblocket | Verkar inåt: bearbetar, återkommer och fördjupar |
| Nära station, långsam | R5 | Förstärkt och koncentrerad |
| Cazimi | R4 | Stärkt, i solens hjärta |
| Förbränd, under strålarna | R4 | Verkar i det tysta och tar tid att visa sig |
| I sekt, utanför sekt | R11 | I sekt verkar planeten konstruktivt. Utanför sekt behöver den tydligare form |
| Glädje | R12 | Verkar naturligt i huset |
| Nära axel eller kusp | R3 | Färgas också av axeln eller grannhuset. Står planeten nära nästa kusp kan den nämnas som verksam även där, men huset i faktaarket gäller |

## 7. Övriga regler i faktaarket

| Regel | Läsning |
|---|---|
| Månfas (R20) | Förhållandet mellan medvetet och känslomässigt: från nymånens början till fullmånens medvetenhet om motsatser och den balsamiska fasens avslut. Faserna enligt Rudhyar |
| Morgon- eller aftonstjärna (R21) | Morgonstjärnan går före: initiativ och förväntan. Aftonstjärnan följer efter: eftertanke och erfarenhet. Säger inget om synlighet (`fallor.md`, F23) |
| Grad 0° eller 29° (R22) | 0°: något börjar, tecknet i sin renaste form. 29°: något vill fullbordas, en känsla av angelägenhet |
| Element saknas eller ensam (R7, R18) | Ett saknat element kommer inte av sig självt och behöver byggas medvetet. En ensam planet i ett element bär hela elementet |
| Hemisfärer (R7) | Östra: självständigt initiativ. Västra: formas i mötet med andra. Över horisonten: utåtriktat. Under horisonten: inåtriktat |
| Sydnoden (R15) | Det välbekanta och invanda. Nordnoden visar riktningen framåt |
