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

## Abdeckung

Die dritte Ansicht zeigt Flächen statt Punkte und trennt, was sonst gleich aussieht: gesucht und nichts
gefunden, oder nicht nachgesehen. Gezählt wird immer, was **gefunden** wurde, nicht, was es gibt.

![Abdeckung: Kreise in Deutschland, viel Blau in Baden-Württemberg und Hessen, viel Sand in Bayern und im Osten](bilder/abdeckung.webp)

**Kreise** (bis Zoomstufe 7) haben die Farbe ihres Anteils an Grundschulen, für die ein Plan bekannt ist:
Sand für keine, dann Blau, je dunkler, desto mehr. Die Grenzen liegen bei 10, 25 und 50 Prozent, denn in
fast der Hälfte der Kreise ist es keine und nur in jedem zehnten mehr als die Hälfte.

**Gemeinden** (ab Zoomstufe 7) haben eine von vier Stufen:

| Fläche | heißt |
|---|---|
| blau | mindestens ein Plan, auch vom Landkreis oder Gemeindeverband |
| Sand | Webseite durchsucht, nichts gefunden |
| grau schraffiert | Webseite nicht lesbar (keine Antwort, für Robots oder Claude gesperrt), keine bekannt, oder ein Hinweis ist noch zu prüfen |
| sehr hell | keine Schule in der Gemeinde, das sind gut vier von zehn |

- **Grundschulen** sind die Schulen, die in OpenStreetMap so heißen oder als solche markiert sind. Das sind
  weniger als die amtliche Statistik zählt, der Anteil bleibt vergleichbar.
- **Ein Plan für „Alle Schulen“ oder eine digitale Karte** gilt für alle Grundschulen der Gemeinde, bei einem
  Kreis für alle darin. Pläne für einzelne Ortsteile zählen nur, wenn eine Schule daran hängt.
- **Der Tag der Suche** ist der, an dem die Webseite der Gemeinde zuletzt durchsucht wurde. Die Webseiten der
  Schulen kommen dazu, stehen hier aber nicht einzeln.
- **Der Zeitraum** aus den anderen Ansichten gilt nicht: Jeder Plan zählt, gleich wie alt.
- **Die Grenzen** sind stark vereinfacht, für die Lage einzelner Häuser taugen sie nicht.

## Lage der Schulen

Aus OpenStreetMap, zugeordnet über Namen und Adresse. Was nicht eindeutig passt, bleibt ohne Lage und
steht nur in der Liste der Kommune, ebenso Pläne für die ganze Stadt oder einen Ortsteil. Weit draußen
zeigt die Karte Kommunen, ab Zoomstufe 9 Schulen; Kommunen ohne verortete Schulen behalten ihren Punkt.
Ist für zwei Namen kein Platz, steht der der größeren Stadt da.

## Was sich daraus nicht ablesen lässt

- **Kein Punkt heißt nicht „kein Plan“.** Wo schon gesucht wurde, zeigt die Abdeckung, im Einzelnen steht
  es in [`pipeline/suche/protokoll.csv`](../pipeline/suche/protokoll.csv). Viele Pläne werden nur auf Papier
  verteilt, und manche Webseiten ließen sich nicht lesen.
- **Neu heißt nicht gut.** Die Karte sagt nichts über Inhalt und Qualität eines Plans.
