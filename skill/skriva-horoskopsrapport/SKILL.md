---
name: skriva-horoskopsrapport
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
| `reference/planeter.md`, `tecken.md`, `hus.md`, `aspekter.md`, `punkter.md`, `asteroider.md` | Betydelser och kontrollerade myter | Steg 3, för de faktorer avsnittet tar upp |
| `reference/stil.md` | Språk, form och stilregler | Steg 3 och 4 |
| `examples/exempel-del.md` | En fristående text med sitt arbetsunderlag | Före första avsnittet |

## Flöde

Kopiera checklistan och bocka av:

```
- [ ] 1. Kontrollera faktaark och beställning
- [ ] 2. Föreslå röda trådar och tema, vänta på godkännande
- [ ] 3. Skriv ett avsnitt med arbetsunderlag
- [ ] 4. Kontrollera avsnittet och rätta tills det går igenom
- [ ] 5. Leverera avsnittet och vänta på "kör"
- [ ] 6. Upprepa 3–5 tills alla avsnitt är klara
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
- vilka av klientens frågor som inte går att besvara utifrån faktaarket (transiter, progressioner, andra horoskop).

Vänta på godkännande innan något skrivs.

### 3. Skriv ett avsnitt

Visa först ett **arbetsunderlag**. Läs faktorns block i faktaarket, inte minnet av det (`fallor.md`, F36). Underlaget är en tabell med en rad per rad i blocket och per rad i Tyngdpunkter (R18) som rör faktorn:

| Faktaarksrad | Källa | Används | Motivering om den utelämnas |
|---|---|---|---|

- Allt med orb högst 1°00′ och alla tillstånd (R4, R5, R6, R11, R20, R21, R22) används eller får en motivering.
- Under tabellen: vilka referensfiler tolkningen hämtas ur, och vilka myter som är kontrollerade.

Underlaget hör inte till leverabeln. Steg 2 och arbetsunderlaget hoppas aldrig över, inte heller i en provkörning.

Skriv sedan avsnittet enligt `disposition.md`. Regler som alltid gäller:

- Varje placering, aspekt, orb och gradtal citeras ur faktaarket. Räkna aldrig själv.
- Betydelser hämtas ur referensfilerna och kombineras enligt `samband.md`, avsnitt 5.
- Myter och historiska uppgifter får bara användas om de står i referensfilerna eller har kontrollerats mot en källa. Kontrollera `fallor.md`, avsnitt 4, först.
- Varje spänning följs av en väg ut som går att peka ut i horoskopet.
- Kundens födelsetid gäller. Inga reservationer om tiden.

### 4. Kontrollera avsnittet

```
python scripts/kontrollera_text.py <faktaark.md> <avsnitt.md> --sprak sv|en
```

- **FEL:** rätta texten och kör igen tills skriptet ger 0 FEL.
- **GRANSKA:** läs varje fynd. Rätta om det är fel. Behåll texten om den är rätt, till exempel ett kommatecken efter en inskjuten bisats.

För svensk text kör sedan skillen *svensk-sprakgranskning*. Husregeln om kommatering i `stil.md`, avsnitt 2, gäller före granskningens förslag. Läs om varje mening som har ändrats, i sin helhet (`fallor.md`, F30).

Skriptet hittar mönster, inte innebörd. Det fångar inte omskrivningar som "vågmånen". Det ersätter alltså inte regeln om att bara skriva det som står i faktaarket.

### 5. Leverera

Leverera avsnittet som ren text utan arbetsunderlag, klar att kopiera. Avsluta med en mening om vilket avsnitt som kommer härnäst och vänta på "kör".

## Det skillen inte gör

- Räknar inga positioner, aspekter, tider eller cykler.
- Skriver inte om transiter, progressioner, solreturer, synastri eller andra personers horoskop.
- Skriver inte om fixstjärnor, numerologi, ayurveda eller human design.
- Sammanställer inte dokumentet och gör inga tabeller, horoskophjul eller bilder.
- Använder inga uppgifter från andra chattar eller tidigare kunder.
