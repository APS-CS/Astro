# Disposition

Rapportens delar, i den ordning de skrivs och sammanställs, med rubriker, innehåll och riktvärden för längd. Förebilden är en levererad och redigerad rapport. Stilen står i `stil.md`, tolkningen i `tolkning.md`.

## Innehåll

1. Översikt
2. Arbetsordning
3. Röda trådar
4. Helhetsbilden
5. Mall för fristående texter
6. Planeterna
7. Hörnen
8. Husen
9. Månens noder
10. Punkterna
11. De främsta asteroiderna
12. Helheten
13. Frågorna
14. Det som inte ingår

## 1. Översikt

| # | Avsnitt | Skrivs av | Riktvärde |
|---|---|---|---|
| 1 | Försättssida | Användaren | |
| 2 | Inledning | Användaren (fast text) | |
| 3 | Helhetsbilden | Skillen | 3 500–4 500 ord |
| 4 | Planeterna | Skillen | 700–900 ord per planet |
| 5 | Hörnen | Skillen | 700–900 ord per axel |
| 6 | Husen | Skillen | 100–150 ord per hus, plus inledning |
| 7 | Månens noder | Skillen | 1 000–1 300 ord |
| 8 | Punkterna | Skillen | 300–600 ord per punkt |
| 9 | De främsta asteroiderna | Skillen | 150–400 ord per asteroid, plus inledning |
| 10 | Helheten | Skillen | 600–800 ord |
| 11 | Frågorna (från beställningen) | Skillen | 1 000–1 400 ord per fråga |
| 12 | Avslutande ord | Användaren | |

Avsnitt 3–10 är grundutbudet och ingår alltid i en hel rapport. Frågorna (avsnitt 11) och tillägg som visdomsord skrivs när beställningen innehåller dem. Riktvärdena är uppskattade ur förebilden och gäller när beställningen inte säger något om längd.

Tabeller, horoskophjul och bilder görs när dokumentet sammanställs och hör inte till skillen.

## 2. Arbetsordning

1. Föreslå röda trådar och temat för Helhetsbilden (avsnitt 3 och 4), med hänvisning till regelnumren. Vänta på godkännande. Det är det enda stoppet.
2. Skriv sedan alla avsnitt som beställningen omfattar, i ordningen i avsnitt 1, utan att vänta mellan dem. Varje avsnitt får ett arbetsunderlag i en separat fil. Underlaget hör inte till leverabeln.
3. Kontrollera varje avsnitt (`kontrollera_text.py`, språkgranskningen, läsarläsningen) innan nästa skrivs. Leverera hela leveransen samlat (`SKILL.md`, steg 4).

## 3. Röda trådar

En bra rapport har två till fyra budskap som återkommer i flera avsnitt och knyter ihop dem. Exempel på hur en röd tråd kan låta: "drömmen behöver en form", "glädjen är själva livsuppgiften".

- Trådarna hämtas ur horoskopet: det som flera oberoende faktorer pekar mot, till exempel ett saknat element, nodaxeln, horoskopets härskare och en figur.
- De föreslås i början och godkänns av användaren.
- De nämns i Helhetsbilden, återkommer där de hör hemma i de fristående texterna och knyts ihop i Helheten.
- En tråd får aldrig bygga på något som inte står i faktaarket.

## 4. Helhetsbilden

En sammanhängande text **utan delrubriker och utan fetstilta faktornamn**. Den rör sig i fem steg, i den här ordningen:

| Steg | Innehåll | Ur faktaarket |
|---|---|---|
| a. Arkitekturen | Solens och Månens läge, horoskopets härskare, figurerna, härskarkedjorna och reception, elementen, inneslutna tecken och hemisfärerna | R1, R7, R8, R18, R19 |
| b. Ljusen och de personliga planeterna | Solen, Månen, ascendenten, Merkurius och Venus, ett stycke var | Faktorblocken, R20, R21 |
| c. Det tematiska avsnittet | Horoskopets starkaste betoning, till exempel ett fullt hus, ett stellium eller en figur som binder ihop många faktorer | R1, R18, R19, stellium |
| d. Djupet och vägen | De planeter som inte tagits i b och c, noderna, Chiron, Lilith, inneslutna tecken och Lyckopunkten | Faktorblocken, R15 |
| e. Asteroiderna och fixstjärnorna | Asteroider bara när de står inom 1° från en axel, Solen, Månen eller en planet, och grupper om minst tre kring samma punkt. Fixstjärnor bara vid en axel, Solen eller Månen. Ordnade efter var de står, inte efter grupp. De fristående texterna tar med fler (avsnitt 5, punkt 7) | R2, R16, R23 |

Temat i steg c föreslås av Claude och godkänns av användaren innan något skrivs.

## 5. Mall för fristående texter

Varje fristående text följer samma ordning:

1. En mening om vad faktorn står för.
2. Tecknet, med mytologi som knyts till placeringen.
3. Huset.
4. Härskaren och var den står, och vilka hus faktorn själv härskar över (R8).
5. Faktorns tillstånd (R4, R5, R6, R11, R12, R13, R20, R21, R22) **vägs in**. Bara det som bär betydelse skrivs ut, med omskrivning enligt fackordslistan i `stil.md`. Oftast är det värdigheten, en station nära födelsen eller månfasen. Högst två tillstånd per text.
6. Aspekterna: de som bär mest, både stödjande och spänningsfyllda. Varje spänning följs av en väg ut som knyts till en placering (`tolkning.md`, avsnitt 5). Övriga aspekter vägs in.
7. Asteroiderna och fixstjärnorna: högst två asteroider, och bara i konjunktion med faktorn, valda enligt `asteroider.md`, avsnitt 8. Högst en fixstjärna ur faktorns rad i R23, läst enligt `fixstjarnor.md`.
8. En avslutande mening som knyter ihop. Den tillför något och upprepar inte (`fallor.md`, F34).

### Tak för det som skrivs ut

Taket gäller vad som står i löptexten. Allt annat vägs in och redovisas i arbetsunderlaget.

| Text | Stora aspekter | Mindre aspekter | Tillstånd | Asteroider | Fixstjärnor |
|---|---|---|---|---|---|
| Planet, hörn eller punkt | Högst 4 | Högst 1 | Högst 2 | Högst 2, i konjunktion | Högst 1 |
| Hus (avsnitt 8) | Inga, utom en som bär husets slutsats | Inga | Inga | Högst 1 | Inga |
| Nod | Högst 3 | Högst 1 | Inga | Högst 2, i konjunktion | Högst 1 |
| De sex asteroiderna | Högst 3 | Inga | Inga | Inga | Inga |
| Helhetsbilden | Bara de som bär en röd tråd eller ett tema | Inga | Sekt och månfas en gång var, med omskrivning | Enligt steg e | Enligt steg e |

En tung faktor, som horoskopets härskare, får överskrida taket med en aspekt.

### Upprepning

Texten ska kunna läsas för sig. Det som redan har stått i Helhetsbilden får därför stå igen, men med andra ord.

En väg ut berättas fullt ut en gång i leveransen, där den hör hemma. I andra avsnitt räcker en kort hänvisning med andra ord. Samma sak gäller de röda trådarna: de återkommer som tema, inte som upprepade meningar.

Mytologi som berättas i sin helhet berättas en gång i hela leverabeln, där den hör hemma. I andra avsnitt räcker en kort hänvisning. Samma sak gäller rättelser av populära myter.

## 6. Planeterna

Solen, Månen, Merkurius, Venus, Mars, Jupiter, Saturnus, Uranus, Neptunus och Pluto, i den ordningen.

Rubrik: "Solen i Väduren i 9:e huset".

## 7. Hörnen

Ascendenten, descendenten, MC och IC, i den ordningen.

Rubriker: "Ascendenten i Lejonet", "Descendenten i Vattumannen", "MC i Väduren", "IC i Vågen".

Utöver mallen: axelns motsatta punkt och horoskopets härskare (för ascendenten) eller MC:s härskare (för MC), ur R18.

## 8. Husen

En kort inledning om vad husen är, hussystemet och husens storlek, följd av en underrubrik per hus: "Första huset", "Andra huset" och så vidare.

Varje hus: tecknet på kusparna, vad huset beskriver, härskaren och var den står (R19), planeterna och övriga faktorer i huset och asteroiderna. Slutsatsen ryms i en eller två meningar. Ett hus utan planeter verkar genom sin härskare.

## 9. Månens noder

Tre underrubriker:

- "Noderna som helhet": vad noderna är, nodaxeln i tecken och hus.
- "Nordnoden i Oxen i 10:e huset": enligt mallen.
- "Sydnoden i Skorpionen i 4:e huset": enligt mallen, med R15 för aspekterna.

Namnen följer faktaarket (`stil.md`, avsnitt 7). Övriga faktorer i nodernas hus (R19) tas med.

Nodåterkomster och sanna noden tas inte med, eftersom de inte står i faktaarket.

## 10. Punkterna

Lilith, Vertex, Lyckopunkten och Chiron, i den ordningen.

Rubriker: "Lilith i Tvillingarna i 11:e huset", "Vertex i Skytten i 5:e huset", "Lyckopunkten i Vattumannen i 7:e huset", "Chiron i Tvillingarna i 11:e huset".

Lilith är Svarta månen (medelapogeum). Asteroiden Lilith skrivs inte om.

## 11. De främsta asteroiderna

En kort inledning om asteroiderna, följd av Ceres, Pallas, Juno, Vesta, Psyche och Eros, i den ordningen.

Rubrik: "Ceres i Jungfrun i 2:a huset".

Ceres, Pallas, Juno och Vesta har egna block i faktaarket (R16). För Psyche och Eros finns bara position, hus och asteroidkontakterna i R2.

## 12. Helheten

Den sammanfattande texten. Den knyter ihop de röda trådarna, nämner de återkommande lärdomarna och slutar i en jordad mening om glädje och form.

## 13. Frågorna

Frågorna kommer från beställningen och är olika för varje klient. Avsnittet skrivs bara om beställningen innehåller frågor.

- Varje fråga får en egen numrerad rubrik med frågan ordagrant som klienten ställde den, rättad bara för stavning.
- Svaret bygger på de placeringar som svarar mest direkt på frågan, och varje påstående förankras i en placering ur faktaarket.
- Svaret börjar med en kort mening om vad horoskopet kan säga om frågan, utan att gardera resten av texten.
- Svaret slutar i något konkret: vad klienten kan göra, öva på eller vara uppmärksam på.
- Underrubriker får användas när svaret har tydliga delar, till exempel "Det du redan bär" och "Det du behöver utveckla".
- Frågor om hälsa, juridik, ekonomi eller rätt till ersättning besvaras ur det astrologiska perspektivet, med friskrivningen i `stil.md` en gång.
- Frågor som kräver något som inte står i faktaarket, till exempel transiter, progressioner, solreturer eller en annan persons horoskop, besvaras inte i skillen. Säg det till användaren innan avsnittet skrivs.

## 14. Det som inte ingår

- Försättssida, inledning och avslutande ord, som användaren skriver.
- Tabeller, horoskophjul och bilder, som görs vid sammanställningen.
- Frågor som kräver transiter, progressioner, solreturer eller en annan persons horoskop.
- Asteroiden Lilith. Visdomsord och andra tillägg skrivs bara om beställningen ber om dem.
