# Entwicklung

Regeln für jede Änderung: [CLAUDE.md](../CLAUDE.md).

## Aufbau

```
pipeline/                    uv-Paket `schulwegplaene`: Sammlung -> Kartendaten
  config/                      die Sammlung, von Hand gepflegt (Aufbau: config/README.md)
  suche/                       wo schon gesucht wurde: Kommunen und Protokoll (erzeugt)
  osm/                         alle Schulen der Kommunen mit Planliste in OpenStreetMap (erzeugt)
  lagen/                       Lage der Schulen mit Plan (erzeugt)
  src/schulwegplaene/          config (lesen und prüfen), suche (Kommunen), schulseiten (Schulen),
                               uebernahme (Funde -> config), planliste, daten (Datum im PDF), verorten,
                               schulabgleich (Vorschläge für offene Schulen), personen (keine Namen),
                               site (Bau), links (gehen sie noch?), abruf (robots.txt), cli
  tests/                       ohne Netz
public/data/index.json       die Kartendaten (erzeugt, im Git)
index.html, main.js          die Karte (Vite, MapLibre, Positron von OpenFreeMap)
  js/data/                     Modell, Laden
  js/map/                      Ebenen, Hintergrundkarten
  js/ui/                       Legende, Kommune, Schule, Säulen, Platz der Panels
  js/sprache/                  Texte Deutsch/Englisch
tests/                       unit/ (node --test), web/ (Playwright gegen den Build)
werkzeuge/                   veroeffentlichen.sh (intern -> öffentlich)
```

## Karte

```bash
pnpm install
pnpm dev                 # http://localhost:5173
pnpm test:unit
pnpm test:web            # baut dist/ und testet es im Browser
```

Einmal vorher: `pnpm exec playwright install chromium`, oder mit dem installierten Chrome testen:
`PW_KANAL=chrome pnpm test:web`. Läuft noch ein `pnpm preview`, startet `pnpm test:web` nicht.

## Pipeline

```bash
cd pipeline
uv sync
uv run schulwegplaene offen        # was noch fehlt: Pläne, Daten, Lagen
uv run schulwegplaene verorten --ohne-netz   # Schulen zuordnen, mit den Listen aus osm/
uv run schulwegplaene site         # Kartendaten nach public/data/
uv run pytest && uv run ruff check
```

## Workflows

| Workflow | Was er tut | Ergebnis |
|---|---|---|
| CI | Pipeline und Karte prüfen, auf `main` ausliefern | GitHub Pages, nur im öffentlichen Repo |
| Liste der Kommunen holen | Gemeinden, Kreise und Gemeindeverbände mit Webseite aus Wikidata | Branch `daten/liste` |
| Kommunen durchsuchen | die Webseiten auf dieser Liste der Größe nach auf Schulwegpläne absuchen | Branch `daten/suche` |
| Schulseiten durchsuchen | Webseiten der Schulen absuchen, je Land; Adressen aus dem Schulabgleich | Branch `daten/schulen` |
| Seiten lesen | bekannte Seiten mit Planlisten (auch in Rahmen) oder Sitemaps öffnen und ihre Links festhalten | Branch `daten/seiten` |
| Datum nachsehen | Pläne ohne sicheres Datum öffnen: Textstellen und Datum der PDF-Datei | Branch `daten/datum` |
| Schulen verorten | fehlende Schullisten aus OpenStreetMap holen und zuordnen | Branch `daten/lagen` |
| Links prüfen | jeden Link der Karte einmal öffnen: tot, Webseite statt Datei, keine Antwort | Zusammenfassung des Laufs |

Die Datenläufe starten nur von Hand und laufen auf GitHub, weil manche Entwicklungsumgebungen weder die
Seiten der Städte noch Overpass erreichen. Wer etwas auf einen Branch legt, läuft nur im internen Repo. Die
beiden Suchen heben frühere Funde auf, die übrigen Läufe ersetzen ihren Branch: erst übernehmen, dann den
nächsten starten. Viele Webseiten antworten beim ersten
Mal nicht. Dafür gibt es einen zweiten Versuch, der auch andere Schreibweisen der Adresse probiert:
`unfertig` bei den Kommunen, `nochmal` bei den Schulen. `nochmal` bei den Kommunen geht zusätzlich alle ohne
Treffer gründlicher durch.

Die Branches haben keine gemeinsame Geschichte mit `main` und werden nie gemergt. Übernommen wird nur, was
nach `main` gehört:

```bash
git fetch
git checkout origin/daten/liste -- pipeline/suche/kommunen.csv
git checkout origin/daten/suche -- pipeline/suche/protokoll.csv
git checkout origin/daten/lagen -- pipeline/osm pipeline/lagen
git show origin/daten/datum:pipeline/suche/daten.json > pipeline/suche/daten.json   # .gitignore hält sie draußen
```

**Die Funde** auf `daten/suche` und `daten/schulen` nennen je Kommune oder Schule die Seiten mit Titel, dem
Satz um das Wort „Schulwegplan“ und Links. Namen, Kontaktangaben und Fotos nimmt `suche.ohne_namen` heraus,
bevor etwas abgelegt wird. Rutscht doch ein Name durch, gehört der Vorname in die Liste in `personen.py`; der
nächste Lauf kürzt dann auch die alten Funde. Veröffentlicht werden nur Seiten und Links, die Sätze bleiben
intern: Dort stehen am ehesten noch Namen, die der Filter nicht kennt.

## Sammeln

1. **Suchen:** „Kommunen durchsuchen“ mit einer Größenklasse starten (`ab`, `bis`), schon durchsuchte
   Kommunen überspringt der Lauf. Oder „Schulseiten durchsuchen“ mit den Kürzeln der Länder.
2. **Übernehmen:** Funde ins Arbeitsverzeichnis holen, dann einen Entwurf für `config/` schreiben lassen:

   ```bash
   git archive origin/daten/suche pipeline/suche/funde | tar x
   git archive origin/daten/schulen pipeline/suche/schulen | tar x
   cd pipeline
   uv run schulwegplaene uebernehmen kommunen    # Kommunen, die noch fehlen oder nur Schulfunde haben
   uv run schulwegplaene uebernehmen schulen     # Schulen, die noch keinen Plan haben
   ```

   Der Bericht nennt jede Zeile. **Durchsehen gehört dazu:** Namen aus Dateinamen glätten, Verwechslungen
   herausnehmen ([config/README.md](../pipeline/config/README.md)).
3. **Verorten:** „Schulen verorten“ mit den neuen Codes starten, Zeilen mit `guete` unter 1 ansehen. Für
   offene Schulen stehen im Bericht Vorschläge aus dem Schulabgleich; was passt, kommt in die Spalte `osm`.
4. **Datum:** „Datum nachsehen“ mit den neuen Codes starten. Was im Plan gedruckt steht, von Hand mit
   `stand_aus: plan` eintragen, den Rest mit `uv run schulwegplaene daten-eintragen`.
5. `uv run schulwegplaene site`, Tests, Push.

## Veröffentlichen

Es gibt zwei Repos. Gearbeitet wird in `schulwegplaene-intern`, dort laufen auch die Suchen. Öffentlich ist
`schulwegplaene`: Es bekommt den fertigen Stand von `main`, `daten/suche` und `daten/schulen`, jeweils ohne die
interne Vorgeschichte. Grund sind die Funde: Was ein Lauf frisch ablegt, kann trotz Filter noch einen Namen
enthalten, und was einmal öffentlich war, lässt sich nicht zurückholen.

1. Neue Funde durchsehen. `uv run schulwegplaene namen` zeigt, wo der Filter noch anschlägt. Er kennt nicht
   jeden Namen, darum auch von Hand nachsehen.
2. Warten, bis die CI im internen Repo grün ist.
3. ```bash
   werkzeuge/veroeffentlichen.sh "Was sich geändert hat"
   ```

Das Skript lässt die Textauszüge weg und prüft Funde und Protokoll noch einmal auf Namen, bevor es etwas
schiebt. Danach baut die CI im
öffentlichen Repo die Karte und liefert sie aus. Meldungen und Pull Requests kommen im öffentlichen Repo an,
eingearbeitet werden sie im internen, sonst überschreibt sie die nächste Veröffentlichung.
