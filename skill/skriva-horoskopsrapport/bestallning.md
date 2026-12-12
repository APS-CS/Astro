# Beställning

Mallen fylls i för varje beställning och bifogas tillsammans med faktaarket. Den innehåller bara det som inte står i faktaarket: inga namn, kontaktuppgifter eller födelsedata.

`kontrollera_faktaark.py` kontrollerar mallen: att alla fält finns, att värdena är giltiga och att aliaset stämmer med faktaarket.

## Så fylls mallen i

- Ett fält per rad, i formen `Fält: värde`. Fältnamnen skrivs exakt som i mallen.
- Fält med flera värden (Delar, Frågor, Tillägg) skrivs som en lista under fältet, ett värde per rad och med `- ` först.
- Ett fält som inte används får värdet `inga` (Delar, Frågor, Tillägg) eller `standard` (Längd).

## Fälten

| Fält | Giltiga värden | Används till |
|---|---|---|
| Alias | Samma alias som i faktaarkets huvud | Kontroll att beställningen och faktaarket hör ihop |
| Leveranstyp | `hel rapport` eller `enskilda texter` | En hel rapport är avsnitt 3–10 i `disposition.md` |
| Delar | `inga` vid hel rapport. Vid enskilda texter: namn ur listan nedan | Vilka texter som skrivs |
| Språk | `svenska`, `engelska (brittisk)` eller `engelska (amerikansk)` | Språk och stavning |
| Längd | `standard` (riktvärdena i `disposition.md`) eller ett antal ord, till exempel `cirka 600 ord per text` | Omfång |
| Tilltal | `du` eller `tredje person` | Hela leverabeln |
| Fokus | `inget` eller teman i fritext, till exempel `relationer, arbete` | Vad som betonas. Ändrar aldrig vad horoskopet säger |
| Frågor | `inga` eller klientens frågor ordagrant, en per rad | Avsnittet Frågorna |
| Tillägg | `inga` eller till exempel `visdomsord` | Utöver grundutbudet |

Giltiga namn under Delar: Helhetsbilden, Solen, Månen, Merkurius, Venus, Mars, Jupiter, Saturnus, Uranus, Neptunus, Pluto, Ascendenten, Descendenten, MC, IC, Husen, Månens noder, Lilith, Vertex, Lyckopunkten, Chiron, De främsta asteroiderna, Helheten.

## Mall

```
Alias:
Leveranstyp:
Delar:
Språk:
Längd:
Tilltal:
Fokus:
Frågor:
Tillägg:
```

## Exempel (påhittat)

```
Alias: Test-A
Leveranstyp: hel rapport
Delar: inga
Språk: svenska
Längd: standard
Tilltal: du
Fokus: arbete, vad som ger glädje
Frågor:
- Vad är min själs syfte i det här livet?
- Hur kan jag bäst använda min kreativitet i arbetet?
Tillägg:
- visdomsord
```
