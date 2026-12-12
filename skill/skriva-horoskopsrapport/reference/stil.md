# Stil

Stilreglerna för horoskopsrapporter: hela rapporter, rapportdelar och temaessäer utifrån ett horoskop. Filen är den enda källan för stilen. Projektinstruktionen hänvisar hit.

Regler märkta **[K]** kontrolleras av `kontrollera_text.py`. Övriga språkfel fångas av skillen *svensk-sprakgranskning*, som körs på all svensk text innan leverans.

Arbetssvar (beräkningar, kontroller, jämförelser och frågor till användaren) följer inte den här filen. De får ha rubriker, tabeller, gradtal och tankstreck.

## Innehåll

1. Språk och stavning
2. Svensk löptext
3. Engelsk löptext
4. Ton och röst
5. Form
6. Gradtal och andra tal
7. Namn och begrepp
8. Friskrivningar
9. Snabbkontroll före leverans

## 1. Språk och stavning

- Språket står i beställningen. Skriv aldrig på ett annat språk än det beställda.
- Engelska: brittisk eller amerikansk stavning enligt beställningen. Blanda dem aldrig.
- Översätt litterärt och inte ordagrant. En översatt text ska låta som om den skrivits på målspråket.

## 2. Svensk löptext

- Inga tankstreck (–), långa streck (—) eller bindestreck med mellanslag ( - ) i löptexten. **[K]** Skriv om meningen med komma, punkt eller ett bindeord.
- Intervall skrivs med ord: "mellan 1560 och 1630", "från tredje till femte huset". Tankstreck i intervall hör till arbetssvaren, inte leverablerna.
- Svensk kommatering och svensk satsrytm. Ingen seriekomma före "och" i en uppräkning. Ingen engelsk satsbyggnad i översatt text.
- Husregel: inget kommatecken före "och" eller "men" när de binder ihop två huvudsatser. Skriv "Det är små himlakroppar men de står så exakt", inte "Det är små himlakroppar, men de står så exakt". Husregeln gäller före allmänna skrivregler.
- Inga anglicismer. Lånord böjs på svenska ("asteroiden", "asteroidernas").
- Genitiv utan apostrof ("Chirons myt", "Venus härskare").
- Decimalkomma, mellanslag som tusentalsavgränsare och före procenttecken: "2,5", "2 200", "40 %".

## 3. Engelsk löptext

- Inga långa streck (— eller –) i löptexten. **[K]**
- Stavning enligt beställningen (avsnitt 1).
- Samma krav på ton och form som den svenska texten.

## 4. Ton och röst

- Tilltal enligt beställningen: "du" eller tredje person. Byt aldrig tilltal i en leverabel.
- Rak, varm och konkret. Hellre en tydlig mening än en vacker men vag.
- Inget företagsspråk ("leverera värde", "potential att optimera", "nyckelfaktorer").
- Undvik de vanligaste tecknen på maskinskriven text:
  - mönstret "det är inte X, det är Y" som stilgrepp;
  - uppräkningar i tre led för rytmens skull;
  - flera retoriska frågor efter varandra;
  - avslutande stycken som bara upprepar det som redan sagts;
  - utsmyckade bilder som inte bär någon betydelse.
- En jordad mittläsning: varken tragik eller upphöjd mission. Hur tolkningen görs står i `tolkning.md`.

## 5. Form

- Flytande berättande prosa. Inga tabeller och inga punktlistor i en leverabel. **[K]**
- Rubriker får skilja delarna åt (en rubrik per del eller faktor), men inte bryta upp ett resonemang. Rubrikernas form står i `disposition.md`.
- Ordningstal i rubriker skrivs med kolon: "9:e huset", "2:a huset", "11:e huset".
- Varje stycke handlar om en sak. Teknik, symbolik och mytologi vävs ihop i samma stycke, inte i separata avsnitt.
- Längden följer beställningen.

## 6. Gradtal och andra tal

- Gradtal hör hemma i analysen, inte i löptexten. **[K: varje gradtal redovisas för granskning]**
- Undantag: när värdet bär betydelse, till exempel en exakt konjunktion, en förmörkelsegrad eller 0° och 29° i ett tecken.
- Skriv avstånd med ord som stämmer med värdet i faktaarket (se `fallor.md`, F12 och F13):

| Värde i faktaarket | Skriv |
|---|---|
| högst 0°10′ | "exakt" eller "i det närmaste exakt" |
| under 1°00′ | "mindre än en grad" |
| 1°00′ till 2°59′ | "ett par grader" |
| 3°00′ och mer | ingen precisering, eller "en vid aspekt" |

- Skriv aldrig ett tal som inte står i faktaarket. **[K]**

## 7. Namn och begrepp

- Samma namn som i faktaarket: Solen, Månen, Nordnoden, Sydnoden, Lilith, Chiron, Lyckopunkten, Vertex. Ett begrepp per sak genom hela leverabeln.
- Versal på planeter, punkter och tecken: Solen, Månen, Venus, Stenbocken.
- Lilith betyder Svarta månen (medelapogeum). Asteroiden skrivs "asteroiden Lilith" (`fallor.md`, F11).
- Hus skrivs med ord i löptexten: "det tredje huset". Hushänvisningar med siffra ("hus 3") hör till arbetssvaren.
- Aspekter skrivs på svenska: konjunktion, opposition, kvadrat, trigon, sextil, halvsextil, halvkvadrat, kvintil, sesquikvadrat, bikvintil och kvinkunx.
- Figurer: T-kvadrat skrivs "spänningsfigur" (till exempel "spetsen i spänningsfiguren"). Mystisk rektangel, stortrigon, liten stortrigon, drake, stort kors och yod får heta så, med en kort förklaring första gången.

## 8. Friskrivningar

- Att astrologin saknar vetenskapligt stöd skrivs aldrig i leverabeln. **[K: varje förekomst är fel]**
- Beslut om hälsa, juridik, ekonomi och rätt till ersättning ligger hos läkare och myndigheter. Säg det en gång när texten rör sådant, och håll sedan det astrologiska perspektivet.

## 9. Snabbkontroll före leverans

1. Kör `kontrollera_text.py` och rätta alla fel. Granska varje gradtal som skriptet redovisar.
2. Kör *svensk-sprakgranskning* på svensk text. Husregeln om kommatering (avsnitt 2) gäller före granskningens förslag.
3. Läs om varje mening som har ändrats, i sin helhet (`fallor.md`, F30).
4. Kontrollera att språk, stavning, tilltal och längd stämmer med beställningen.
