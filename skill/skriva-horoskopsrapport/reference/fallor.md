# Fallor

Kända fel från tidigare rapporter och texter, med det som är rätt och hur felet förhindras. Läs filen innan du skriver en del, och läs avsnitt 4 innan du skriver något om myter eller historia.

Varje post har ett nummer (F1, F2 …) så att den kan nämnas i en kontroll. Kolumnen **Status** anger om felet har **inträffat** i en levererad eller granskad text, eller om det är en **risk** som ännu inte har lett till fel.

## Innehåll

1. Indata och beräkning (F1–F5, F36–F37)
2. Hus, tecken, aspekter och figurer (F6–F11, F48)
3. Mått och precision (F12–F15)
4. Mytologi och historia (F16–F22, F31, F39, F45–F46)
5. Astronomi (F23–F25, F32)
6. Tolkning och person (F26–F28, F35, F38, F40–F42, F47)
7. Språk (F29–F30, F33–F34, F43–F44)

## 1. Indata och beräkning

| Nr | Fel | Rätt | Förhindras av | Status |
|---|---|---|---|---|
| F1 | Positioner, hus och aspekter lästes av från skärmbilder. Det gav fel hus för flera planeter, fel tecken på MC, en Merkurius som felaktigt kallades retrograd och aspekter som inte fanns | Använd bara faktaarket från AstroNatal. Be om ett faktaark om bara en bild finns | `kontrollera_faktaark.py` | Inträffat |
| F2 | Egna beräkningar i chatten blandades med källdata, och avrundningar gav orbar som skilde sig 1′ från källan | Räkna aldrig själv. Varje värde citeras ur faktaarket | Regel i SKILL.md, `kontrollera_text.py` | Inträffat |
| F3 | Traditionella härskare användes och byttes mot moderna mitt i arbetet, så att en bärande tolkning (horoskopets centrum) fick skrivas om | Härskare enligt R6 i faktaarket (moderna). Byt aldrig system i en rapport | Faktaarket (R6, R8, R18) | Inträffat |
| F4 | Riktningen för en ändrad födelsetid blev fel: en senare tid flyttar kusparna framåt i zodiaken, inte en tidigare. Takten 1° per 4 minuter gäller ungefär MC, inte ASC på nordliga breddgrader | Räkna inte på tidsförskjutningar. Kundens födelsetid gäller | tolkning.md, avsnitt 4 | Inträffat |
| F5 | Orbgränser angavs som belagda när de inte var det (mindre aspekter 2°00′ i stället för 2°30′) | Gränserna står i faktaarkets regler. Skriv inte om orbgränser ur minnet | Faktaarket (avsnitt 2) | Inträffat |
| F36 | En belagd uppgift ströks efter minnet av faktaarket (Saturnus station 2 dygn efter födelsen, R5) | Läs faktorns block i faktaarket innan en uppgift stryks eller läggs till | Arbetsunderlaget i SKILL.md, steg 3 | Inträffat (provkörning) |
| F37 | Det tomma benet i en spänningsfigur räknades fram i chatten och användes som väg ut | Citera det tomma benet ur T-kvadratens rad i faktaarket (R1). Räkna aldrig fram det själv | R1 (tomt ben), SKILL.md, "Räkna aldrig själv" | Inträffat (provkörning) |

## 2. Hus, tecken, aspekter och figurer

| Nr | Fel | Rätt | Förhindras av | Status |
|---|---|---|---|---|
| F6 | En sextil över teckengräns beskrevs som kvadrat, eftersom tecknen låg tre tecken isär | Aspekttypen står i faktaarket. Märkningen "över teckengräns (R14)" betyder att aspekten finns men går mot tecknens vanliga förhållande | Faktaarket (R14), `kontrollera_text.py` | Inträffat |
| F7 | En aspekt över teckengräns med vid orb nämndes, avfärdades sedan som obefintlig och visade sig till slut finnas | Den finns men är svag, inte oviktig. Skriv varken att den saknas eller att den är stark | Faktaarket (R14), tolkning.md | Inträffat |
| F8 | En asteroid placerades "strax före ascendenten, i husets slut" när den stod en bit in i huset | Läget mot kusp och axel står i faktaarket (R3, R2). Utan rad i R3 står faktorn inte vid gränsen | Faktaarket (R3), `kontrollera_text.py` | Inträffat |
| F9 | En punkt i kvadrat mot två planeter kallades T-kvadrat trots att ingen opposition fanns | Figurer bara enligt R1. Står figuren inte under Figurer finns den inte | Faktaarket (R1) | Inträffat |
| F10 | En aspekt som faktiskt fanns (Månen kvadrat Nordnoden) saknades i texten | Gå igenom faktorns hela aspektlista innan delen skrivs | Faktaarket (blocken, R18) | Inträffat |
| F11 | Asteroiden Lilith (MPC 1181) kan förväxlas med Lilith (Svarta månen, medelapogeum) | Lilith i faktaarket är medelapogeum. Asteroiden skrivs "asteroiden Lilith" | Faktaarket (namn, MPC-nummer) | Risk |
| F48 | En fixstjärna beskrivs i kvadrat eller trigon mot en faktor, eller med sitt eget tecken och gradtal | Faktaarket redovisar bara konjunktion på longitud (R23) och anger inte stjärnans position | Faktaarket (R23), `fixstjarnor.md`, `kontrollera_text.py` | Risk |

## 3. Mått och precision

| Nr | Fel | Rätt | Förhindras av | Status |
|---|---|---|---|---|
| F12 | "Några bågminuter" om ett avstånd på 0°43′ | Använd ett ord som stämmer med värdet: "mindre än en grad" | `kontrollera_text.py` (granska), stil.md | Inträffat |
| F13 | "På gränsen mot tredje huset" om en faktor som formellt stod i huset | Skriv vilket hus faktorn står i och sedan att den står nära gränsen | Faktaarket (R3) | Inträffat |
| F14 | Ett trunkerat värde vid en gräns lästes som innanför (1°00′ skrivet, 1°00′32″ exakt) | Gränser jämförs med det exakta värdet. Det har faktaarket redan gjort. Lägg inte till eller ta bort något efter eget avläsande | Faktaarket | Inträffat (i arbetet med regelverket) |
| F15 | En definition med två varianter (cazimi på longitud eller på verklig vinkel) skrevs som om det bara fanns en | Faktaarket följer R4 (longitud). Nämn varianten bara om den ändrar slutsatsen | Faktaarket (R4) | Inträffat |

## 4. Mytologi och historia

Bygg in rättelsen i texten när en populär version avviker från källorna. Uppgifter som inte står här eller i asteroider.md kontrolleras mot källor innan de används.

| Nr | Fel | Rätt | Källa (som kontrollerades) | Status |
|---|---|---|---|---|
| F16 | Hekate bar facklorna när Demeter sökte Persefone | I den homeriska hymnen till Demeter är det Demeter som söker med facklor i händerna. Hekate möter henne med ett ljus och följer henne till Helios, som har sett allt | Homeriska hymnen till Demeter | Inträffat |
| F17 | Acheron beskrevs som Asklepios flod och som platsen för rening före läkning | Acheron är en av underjordens floder och hör till Hades. Vid den låg Nekromanteion, de dödas orakel. Asklepios helgedomar låg i Epidauros, Kos, Pergamon och Trikka, och reningen skedde i deras källor | Översikt över antika källor | Inträffat |
| F18 | Achilles doppades i Acheron (en premiss i en fråga, inte ett fel i en text) | I den kända versionen doppar Thetis honom i Styx, en annan underjordsflod. Det finns andra varianter | Ej kontrollerad mot källa. Kontrollera innan användning | Risk |
| F19 | Chiron "fortsatte undervisa" efter såret, och såret framställdes som en gåva i myten | Såret läkte inte, och Chiron längtade efter att få dö (Apollodoros 2.5.4). Zeus lät honom dö och satte honom bland stjärnorna. Att såret blir en gåva är modern astrologisk tolkning och ska skiljas från myten. Det är omstritt vem som fick hans odödlighet, så låt bli den detaljen | Theoi (sammanställning), Apollodoros, Hyginus, Ovidius | Inträffat |
| F20 | Romarna gjorde Skorpionens klor till en våg | Redan babylonierna såg en våg i stjärnbilden. Grekerna kallade den länge Skorpionens klor, och under romersk tid blev vågen den vanliga bilden | Tidigare kontroll | Inträffat |
| F21 | Häxprocesserna dödade Europas katter, och därför spred råttorna pesten | Digerdöden nådde Europa 1347. Häxprocesserna kulminerade omkring 1560 till 1630. Det finns inga belägg för en samordnad kattutrotning, och smittan spreds också mellan människor via loppor och löss | Tidigare kontroll | Risk (rättat i texten innan leverans) |
| F22 | Häxprocesserna utplånade kvinnors örtkunskap | Helare och barnmorskor kunde misstänkas, men de var inte de typiska anklagade, och barnmorskor var oftare vittnen. Örtböcker trycktes under samma tid. Folklig läkekonst trängdes undan långsamt av utbildade läkare | Tidigare kontroll | Risk (rättat i texten innan leverans) |
| F31 | Skytten framställdes som kentaurtecken förknippat med Krotos | Kentaurbilden knyts oftast till Chiron, men i den grekiska stjärnmytologin hörde Chiron främst till stjärnbilden Kentauren. Eratosthenes såg Skytten som Krotos, Pans son, som var en satyr och inte en kentaur | Tidigare kontroll (Eratosthenes enligt sammanställning) | Inträffat (i slutredigeringen) |
| F39 | Fiskarna "bar Afrodite och Eros i säkerhet över floden Eufrat" | Hos Ovidius hoppar Afrodite med Eros ut i Eufrat, och två fiskar simmar in under dem och bär dem på ryggen. I andra versioner tar gudarna själva fiskarnas gestalt | Ovidius, Fasti 2.458 ff., och Hyginus, Astronomica 2.30 (Theoi) | Inträffat (provkörning) |
| F45 | Aldebaran, Regulus, Antares och Fomalhaut framställs som persernas fyra kungliga väktare, och de behenska stjärnorna som en lista för födelsehoroskop | Sammanställningen av de kungliga stjärnorna är sen och omstridd (Davis 1945), och persernas Tishtrya är Sirius. De behenska stjärnorna kommer från medeltidens talismanmagi | `fixstjarnor.md`, avsnitt 2 | Risk |
| F46 | Plejaden Alcyone blandas ihop med Alcyone, Keyx hustru, som blev en isfågel | Stjärnan är plejaden, en av Atlas och Pleiones döttrar | `fixstjarnor.md` | Risk |

## 5. Astronomi

| Nr | Fel | Rätt | Förhindras av | Status |
|---|---|---|---|---|
| F23 | Merkurius "syntes som morgonstjärna" nio dagar efter konjunktionen med Solen | Att planeten går upp före Solen betyder inte att den syns. Nära Solen syns den inte | Skriv inte om synlighet utan beräkning | Inträffat |
| F24 | "Några minuter efter att solen nått sin högsta punkt" när det var knappt tjugo minuter | Klocktid är inte soltid. Skriv inte om Solens högsta punkt utan beräkning | Skriv inte om det utan beräkning | Inträffat |
| F25 | Ett dekansystem framställdes som det enda | Det finns flera system (efter element, kaldeiskt). Ange systemet eller utelämna dekanen | tolkning.md | Inträffat |
| F32 | "Strax efter 12 på förmiddagen" om en födelse klockan 12.13 | Efter klockan 12 är det eftermiddag. Skriv "strax efter middag" eller "strax efter klockan tolv" | Faktaarkets lokala tid | Inträffat (i slutredigeringen) |

## 6. Tolkning och person

| Nr | Fel | Rätt | Förhindras av | Status |
|---|---|---|---|---|
| F26 | Biografiska uppgifter från samtalet antogs gälla den person som horoskopet tillhörde, fast det var någon annan | Utgå bara från faktaarket och beställningen. Anta inte vems horoskopet är | tolkning.md, beställningen (alias) | Inträffat |
| F27 | En symbolisk tråd byggdes på en sakuppgift som inte stämde (flodens och gudens samband i F17) | Kontrollera sakuppgiften först. Håll isär det som är belagt i myten och det som är en symbolisk koppling | Avsnitt 4, tolkning.md | Inträffat |
| F28 | Mörka arketyper framställdes antingen som hot eller som upphöjd mission | Jordad mittläsning: glädje, harmoni och verksamhet framför tragik och uppoffring | tolkning.md | Inträffat |
| F35 | Asteroider valdes efter vilken myt som var känd (Chariklo, 0°02′) i stället för efter orb (Ducrosa, 0°00′ utelämnades) | Ordna efter orb och vikt enligt `asteroider.md`. En asteroid utan kontrollerad myt nämns med det som är kontrollerat eller utelämnas med motivering i arbetsunderlaget | asteroider.md, arbetsunderlaget | Inträffat (provkörning) |
| F38 | Snäva tyngdpunkter utelämnades (Uranus konjunktion ASC 0°22′, Lyckopunkten kvadrat ASC 0°03′) och tillstånd som station, sekt och månfas saknades | Allt med orb högst 1°00′ i Tyngdpunkter och alla tillstånd i faktorns block tas med eller utelämnas med motivering | Arbetsunderlaget, täckningskontrollen i kontrollera_text.py | Inträffat (provkörning) |
| F40 | En spänning beskrevs utan väg ut i horoskopet ("behöver balanseras", "när du själv får välja det") | Varje spänning knyts till en namngiven placering som visar vägen ut | tolkning.md, avsnitt 5 | Inträffat (provkörning) |
| F41 | Katalogtext: varje aspekt, mindre aspekt, tillstånd och asteroidkontakt skrevs ut (112 mindre aspekter och 17 stycken med asteroidaspekter i en rapport om knappt 20 000 ord) | Allt vägs in men bara det som bär mest skrivs ut. Tak per avsnitt | disposition.md avsnitt 5, arbetsunderlagets tre beslut | Inträffat (provkörning TestB) |
| F42 | Text om texten: "det är rapportens tredje röda tråd", "faktaarket använder medelnoden" | En röd tråd märks genom att temat återkommer. Rapporten nämner inte sina egna källor eller delar | stil.md avsnitt 4 | Inträffat (provkörning TestB) |
| F47 | En fixstjärna läses som ett öde eller en olycka, till exempel Algol som våld eller Antares som fall | Jordad mittläsning: stjärnan färgar faktorn den står vid och förutsäger ingen händelse | `fixstjarnor.md`, tolkning.md | Risk |

## 7. Språk

| Nr | Fel | Rätt | Förhindras av | Status |
|---|---|---|---|---|
| F29 | Kongruens och genus: "hårda och girigt", "ett av himlens storcirklar", "teckens och husens" | "hårda och giriga", "en av himlens storcirklar", "tecknens och husens" | Skillen svensk-sprakgranskning | Inträffat |
| F30 | Felskriven mening efter omarbetning ("att huset Placidus-husen är olika stora") | Läs om hela meningen efter varje ändring | Skillen svensk-sprakgranskning | Inträffat |
| F33 | Mönstret "inte X, utan Y" som stilgrepp ("Det är inte en börda. Det är din väg.") | Säg det positiva direkt | stil.md, avsnitt 4 | Inträffat (provkörning) |
| F34 | Uppräkningar i tre led för rytmens skull ("ordning, nytta och ansvar") och avslutande stycken som upprepar | Ett eller två led med innehåll. Avsluta med något nytt eller inte alls | stil.md, avsnitt 4 | Inträffat (provkörning) |
| F43 | Samma formel i varje avsnitt ("blir som starkast när" 21 gånger) och samma väg ut upprepad (Ceres trigon MC 11 gånger) | Högst två gånger per formel. En väg ut berättas fullt ut en gång | stil.md avsnitt 4, disposition.md avsnitt 5 | Inträffat (provkörning TestB) |
| F44 | Fackord och mått i löptexten: applicerande, separerande, slutdispositor, sekt, glädjehus, teckengräns, gradavstånd och antal dygn | Fackordslistan med omskrivningar | stil.md avsnitt 6 och 7, läsarläsningen | Inträffat (provkörning TestB) |
