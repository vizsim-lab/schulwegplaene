# Schulwegpläne – wo es sie gibt und wie alt sie sind

Schulwegpläne zeigen Kindern den sichersten Weg zur Schule. Viele Städte haben welche, aber es gibt kein
Verzeichnis, und oft ist unklar, von wann ein Plan ist. Diese Karte sammelt sie: je Schule der Link zum
Original, das Datum und woher es stammt.

**[Zur Karte](https://vizsim-lab.github.io/schulwegplaene/)**

![Die Karte: Kommunen als Punkte in Deutschland, blau für neue und orange für alte Pläne, rechts die Legende mit den Jahren](docs/bilder/karte.webp)

## Was die Karte zeigt

- **Kommunen** (weit draußen), gefärbt nach dem Alter ihrer Pläne oder danach, wie man an sie kommt. Ein
  Klick zeigt alle Pläne mit Stand.
- **Schulen** (nah dran): je Schule der Plan, sein Datum und dessen Herkunft. Steht nur ein Hochladedatum
  fest, sagt die Karte das dazu.
- **Abdeckung:** für wie viele Grundschulen eines Kreises wir einen Plan gefunden haben, und in welchen
  Gemeinden die Suche leer ausging.
- **Zeitraum:** wie viele Pläne aus welchem Jahr stammen, mit Filter.
- **Suche** nach Schule, Ort oder Adresse, **CSV** der gezeigten Pläne, Oberfläche auf Deutsch und Englisch.

Derzeit sind es 3.903 Pläne aus 1.080 Kommunen und Kreisen. Durchsucht sind die Webseiten fast aller
Gemeinden und Kreise in Deutschland und von rund 28.000 Schulen. Vollständig ist die Sammlung trotzdem
nicht: Kein Punkt heißt nicht, dass es keinen Plan gibt.

## Mehr dazu

- [Was die Karte zeigt](docs/KARTE.md): Altersklassen, Herkunft der Daten, Grenzen
- [Quellen](docs/QUELLEN.md): was gesammelt ist, was als Nächstes kommt, wo es hakt
- [Entwicklung](docs/ENTWICKLUNG.md): Aufbau, Befehle, Workflows
- [Die Sammlung ergänzen](pipeline/config/README.md)
- Alles, was die Suche gefunden hat, auch noch nicht Eingetragenes: Branches
  [`daten/suche`](https://github.com/vizsim-lab/schulwegplaene/tree/daten/suche) (Kommunen) und
  [`daten/schulen`](https://github.com/vizsim-lab/schulwegplaene/tree/daten/schulen) (Schulen)

## Mitmachen

Fehlt ein Plan? Ort und Link über das Formular
[„Schulwegplan melden“](https://github.com/vizsim-lab/schulwegplaene/issues/new?template=plan-melden.yml)
genügen.

## Lizenz

- **Code:** AGPL-3.0-or-later. Oberfläche und Teile der Pipeline stammen aus der
  [Zählkarte](https://github.com/vizsim-lab/zaehlkarte) und der
  [Tempokarte](https://github.com/vizsim-lab/tempokarte).
- **Pläne:** Die Karte verlinkt sie nur, die Rechte liegen bei den Kommunen und Schulen. Zuständige können
  einen Link [entfernen lassen](https://github.com/vizsim-lab/schulwegplaene/issues/new?template=link-entfernen.yml).
- **Sammlung** (Links, Namen, Jahre in `pipeline/config/`):
  [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) (ODbL), die einzelnen Angaben
  darin [Database Contents License 1.0](https://opendatacommons.org/licenses/dbcl/1-0/). Alle dürfen sie
  nutzen und ändern, mit der Nennung „Schulwegpläne, vizsim-lab“ und einem Link hierher. Wer eine geänderte
  Fassung veröffentlicht, stellt sie wieder unter die ODbL. Nicht dazu gehören die Rohfunde auf den Branches
  `daten/…`: Titel und Linktexte darin stammen von den Webseiten der Kommunen und Schulen.
- **Kartendaten** (`index.json` und `abdeckung.json` in `public/data/`, CSV aus der Karte): Sammlung und
  Lage der Schulen zusammen, ebenfalls ODbL. Zu nennen sind beide Quellen, für Schlüssel und Einwohnerzahlen
  auch das BKG.
- **Flächen** (`public/data/flaechen.json`): Grenzen der Gemeinden und Kreise © BKG (2026)
  [dl-de/by-2-0](https://www.govdata.de/dl-de/by-2-0), Daten vereinfacht. Sie sind eine eigene Datei und
  nicht Teil der Sammlung.
- **Lage der Schulen** (`pipeline/osm/`, `pipeline/lagen/`): © OpenStreetMap-Mitwirkende,
  [ODbL](https://opendatacommons.org/licenses/odbl/1-0/), zum Teil gefunden mit dem
  [Schulabgleich](https://schulabgleich.osm-verkehrswende.org). Zu welcher Gemeinde eine Schule gehört, sagen
  die Grenzen des BKG.
- **Kommunen** (`pipeline/suche/kommunen.csv`): Schlüssel und Einwohnerzahl © BKG (2026)
  [dl-de/by-2-0](https://www.govdata.de/dl-de/by-2-0), Daten verändert,
  [Datenquellen](https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg_nuts.pdf); Namen,
  Webseiten und Lage aus Wikidata (CC0).
- Hintergrundkarte © OpenStreetMap-Mitwirkende, OpenFreeMap; Relief: Mapterhorn.
