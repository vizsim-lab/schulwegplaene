# Was die Karte zeigt

## Alter der Pläne

Gerechnet wird in Kalenderjahren, das laufende Jahr zählt als null. Blau heißt höchstens drei Jahre
alt, je jünger, desto dunkler. Orange heißt älter.

| Farbe | Alter | Anfang 2027 heißt das |
|---|---|---|
| dunkelblau | aus diesem Jahr | 2027 |
| blau | 1 Jahr | 2026 |
| hellblau | 2 bis 3 Jahre | 2024 bis 2025 |
| orange | 4 bis 6 Jahre | 2021 bis 2023 |
| dunkelorange | älter | 2020 und älter |
| hohl | ohne Datum | |

Die Grenze von drei Jahren kommt aus Baden-Württemberg: Dort müssen die allgemeinbildenden Schulen
Schulwegpläne haben und sollen sie alle drei Jahre aktualisieren
([Landtag, Drucksache 17/8078](https://www.landtag-bw.de/resource/blob/555576/d1727299e3fc66282e24ff773612b389/17_8078_D.pdf)).
Eine bundesweite Frist ist nicht bekannt.

**Eine Kommune** hat die Farbe ihres mittleren Plans: Die Hälfte ihrer Pläne ist so alt oder älter. Ist
bei mehr als der Hälfte kein Datum bekannt, bleibt sie hohl. Der Punkt wächst mit der Zahl der Pläne.
**Eine Schule** mit mehreren Plänen hat die Farbe des jüngsten.

Kommunen ohne einzelne Pläne stehen extra: ein blauer Ring, wo es statt Plänen eine digitale Karte gibt
(die hat kein Erstellungsjahr), ein grauer Punkt, wo die Pläne noch nicht einzeln erfasst sind oder nicht
im Netz stehen. Gibt es neben der digitalen Karte Pläne einzelner Schulen, zählen deren Jahre.

## Woher ein Datum kommt

Jeder Plan nennt die Herkunft seines Datums. Am besten ist, was im Plan selbst steht. Am schwächsten sind
das Datum der PDF-Datei und das vom Hochladen: Der Plan kann älter sein, etwa ein alter Plan, der neu
gescannt wurde. Steht nirgends etwas, bleibt er ohne Datum, geschätzt wird nichts. Reihenfolge und
Bedeutung: [pipeline/config/README.md](../pipeline/config/README.md).

## Zugang

Die zweite Ansicht färbt Kommunen und Schulen danach, wie man an die Pläne kommt: im Netz je Schule, nur
für einzelne Schulen, als digitale Karte oder Geodienst, auf Anfrage, oder noch zu prüfen.

## Lage der Schulen

Aus OpenStreetMap, zugeordnet über Namen und Adresse. Was nicht eindeutig passt, bleibt ohne Lage und
steht nur in der Liste der Kommune, ebenso Pläne für die ganze Stadt oder einen Ortsteil. Weit draußen
zeigt die Karte Kommunen, ab Zoomstufe 9 Schulen; Kommunen ohne verortete Schulen behalten ihren Punkt.
Ist für zwei Namen kein Platz, steht der der größeren Stadt da.

## Was sich daraus nicht ablesen lässt

- **Kein Punkt heißt nicht „kein Plan“.** Wo schon gesucht wurde, steht in
  [`pipeline/suche/protokoll.csv`](../pipeline/suche/protokoll.csv). Viele Pläne werden nur auf Papier
  verteilt, und manche Webseiten ließen sich nicht lesen.
- **Neu heißt nicht gut.** Die Karte sagt nichts über Inhalt und Qualität eines Plans.
