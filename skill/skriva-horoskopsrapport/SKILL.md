---
name: "skriva-horoskopsrapport"
description: Skriver skriftliga horoskopsrapporter (födelsehoroskop) på svenska eller engelska utifrån ett faktaark från AstroNatal och en ifylld beställning. Använd när användaren bifogar ett faktaark och vill ha en hel rapport, enskilda texter om planeter, hus, axlar, noder, punkter eller asteroider, eller svar på en klients frågor om horoskopet.
---

# Skriva horoskopsrapport

Skillen skriver rapportens texter fram till sammanställningen av dokumentet. All beräkning är redan gjord i faktaarket. Skillen väljer, tolkar och skriver.

## Underlag

Två filer krävs:

- **Faktaarket** (`Faktaark …md`) från AstroNatal. Det är den enda källan till placeringar, aspekter, orbar och regler.
- **Beställningen**, ifylld enligt `bestallning.md`.

Saknas någon av dem: be om den. Ett faktaark kan inte ersättas av skärmbilder, inklistrade positioner eller egna beräkningar (`reference/fallor.md`, F1 och F2). Fråga aldrig efter födelsedata.

## Referensfiler

Läs dem när steget kräver det, inte alla på en gång.

| Fil | Innehåll | Läs |
|---|---|---|
| `reference/disposition.md` | Avsnitten, deras ordning, rubriker, mallen för fristående texter och längder | Steg 2 |
| `reference/tolkning.md` | Underlag, arbetsdelning, urval och vikt, läsart | Steg 2 |
| `reference/fallor.md` | Kända fel som inte får upprepas | Steg 2, och före varje avsnitt med myter |
| `reference/samband.md` | Fasta samband och kombinationsregler | Steg 3 |
| `reference/planeter.md`, `tecken.md`, `hus.md`, `aspekter.md`, `punkter.md`, `asteroider.md`, `fixstjarnor.md` | Betydelser och kontrollerade myter | Steg 3, för de faktorer avsnittet tar upp |
| `reference/stil.md` | Språk, form, stilregler och fackordslistan | Steg 3 |
| `examples/exempel-del.md` | En fristående text med sitt arbetsunderlag, och ett stycke före och efter omskrivning | Före första avsnittet |

## Flöde

Det finns **ett** stopp: godkännandet av röda trådar och tema i steg 2. Därefter skrivs alla avsnitt som beställningen omfattar, i den ordning `disposition.md` anger, utan att vänta på "kör" mellan avsnitten.

Kopiera checklistan och bocka av:

```
- [ ] 1. Kontrollera faktaark och beställning
- [ ] 2. Föreslå röda trådar och tema, vänta på godkännande (enda stoppet)
- [ ] 3. För varje avsnitt i turordning: arbetsunderlag, text, kontroll, läsarläsning
- [ ] 4. Sammanställ och leverera hela leveransen
```

### 1. Kontrollera faktaark och beställning

```
python scripts/kontrollera_faktaark.py <faktaark.md> <beställning.md>
```

Vid FEL: stoppa och berätta för användaren vad som är fel. Gå inte vidare förrän skriptet ger exit 0.

### 2. Föreslå röda trådar och tema

Läs `disposition.md` (avsnitt 3 och 4) och `tolkning.md` (avsnitt 3). Utgå från faktaarkets avsnitt 3: Tyngdpunkter (R18), Figurer (R1), Stellium, Härskare (R8) och Hus (R19).

Föreslå i en kort tabell:

- två till fyra röda trådar, var och en med de faktaarksrader den bygger på;
- temat för Helhetsbildens steg c, med regelnumren;
- vilka av klientens frågor som inte går att besvara utifrån faktaarket (transiter, progressioner, andra horoskop);
- i vilken ordning avsnitten skrivs.

Vänta på godkännande. Det är det enda stoppet.

### 3. Skriv avsnitten i turordning

Skriv varje avsnitt till en egen fil (`01_helhetsbilden.md`, `02_solen.md` …) och arbetsunderlaget till `arbetsunderlag.md`. Arbetsunderlaget visas inte i chatten.

**a. Arbetsunderlag.** Läs faktorns block i faktaarket, inte minnet av det (`fallor.md`, F36). En rad per rad i blocket och per rad i Tyngdpunkter (R18) som rör faktorn:

| Faktaarksrad | Källa | Beslut | Motivering |
|---|---|---|---|

Beslutet är ett av tre:

- **i texten**: nämns i löptexten;
- **vägs in**: påverkar tolkningen men nämns inte;
- **utelämnas**: med motivering.

Allt med orb högst 1°00′ och alla tillstånd (R4, R5, R6, R11, R20, R21, R22) får ett beslut. Taket för vad som får stå i texten finns i `disposition.md`, avsnitt 5. Det mesta ska *vägas in*, inte skrivas ut.

**b. Text.** Skriv avsnittet enligt `disposition.md` och `stil.md`. Regler som alltid gäller:

- Varje placering, aspekt och orb hämtas ur faktaarket. Räkna aldrig själv.
- Betydelser hämtas ur referensfilerna och kombineras enligt `samband.md`, avsnitt 5.
- Myter och historiska uppgifter får bara användas om de står i referensfilerna eller har kontrollerats mot en källa. Kontrollera `fallor.md`, avsnitt 4, först.
- Innebörden först, tekniken som förankring (`stil.md`, avsnitt 4).
- Varje spänning följs av en väg ut som knyts till en placering. Samma väg ut berättas fullt ut en gång i leveransen.
- Kundens födelsetid gäller. Inga reservationer om tiden.

**c. Kontroll.**

```
python scripts/kontrollera_text.py <faktaark.md> <avsnitt.md> --sprak sv|en
```

- **FEL:** rätta texten och kör igen tills skriptet ger 0 FEL.
- **GRANSKA:** läs varje fynd. Rätta om det är fel. Behåll texten om den är rätt.
- **GRANSKA [täckning]:** kontrollera att raden har ett beslut i arbetsunderlaget. Den ska *inte* skrivas in i texten bara för att skriptet nämner den.

För svensk text kör sedan skillen *svensk-sprakgranskning*. Husregeln om kommatering i `stil.md`, avsnitt 2, gäller före granskningens förslag. Läs om varje ändrad mening i sin helhet (`fallor.md`, F30).

**d. Läsarläsning.** Läs avsnittet som en klient utan förkunskaper i astrologi. Gå igenom fackordslistan i `stil.md`, avsnitt 7. Skriv om eller stryk varje mening som kräver astrologisk kunskap för att förstås, och varje formel som redan har använts två gånger.

Gå sedan direkt vidare till nästa avsnitt.

### 4. Sammanställ och leverera

- Slå ihop avsnitten i rätt ordning till en fil, `Horoskopsrapport <alias>.md`, och skicka den tillsammans med `arbetsunderlag.md`.
- I chatten: en kort sammanfattning med antal ord per avsnitt jämfört med riktvärdena, kontrollskriptens resultat och det som behöver användarens bedömning.
- Leveransen är ren text, klar att sammanställas. Inga tabeller i rapportfilen.
- Om svaret bryts innan allt är skrivet: säg vilket avsnitt som är nästa. När användaren skriver "fortsätt" fortsätter arbetet därifrån, med de filer som redan finns.

## Det skillen inte gör

- Räknar inga positioner, aspekter, tider eller cykler.
- Skriver inte om transiter, progressioner, solreturer, synastri eller andra personers horoskop.
- Skriver inte om andra fixstjärnor eller kontakter än konjunktionerna i R23.
- Skriver inte om numerologi, ayurveda eller human design.
- Sammanställer inte dokumentet och gör inga tabeller, horoskophjul eller bilder.
- Använder inga uppgifter från andra chattar eller tidigare kunder.
