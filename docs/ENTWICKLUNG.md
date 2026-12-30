# Entwicklung

Regeln für jede Änderung: [CLAUDE.md](../CLAUDE.md).

## Aufbau

```
pipeline/                    uv-Paket `schulwegplaene`: Sammlung -> Kartendaten
  config/                      die Sammlung, von Hand gepflegt (Aufbau: config/README.md)
  suche/                       alle Kommunen und das Protokoll, wo schon gesucht wurde (erzeugt)
  osm/                         alle Schulen in OpenStreetMap, je Land, mit ihrer Gemeinde (erzeugt)
  lagen/                       Lage der Schulen mit Plan (erzeugt)
  src/schulwegplaene/          config (lesen und prüfen), stammdaten (Gemeinden, Kreise, Schulen),
                               suche (Kommunen), schulseiten (Schulen), suchfeld (Suche einer Webseite),
                               spuren (Common Crawl), dokument (HTML), zuordnung (Webseite ->
                               Gemeinde und Schule), vorpruefung (Dateien öffnen und vergleichen),
                               uebernahme und einordnen (Funde und Dateien -> config), durchsicht
                               (was ist neu, Zahlen der Doku), abdeckung und flaechen (Ansicht
                               „Abdeckung“), planliste, daten (Datum im PDF),
                               verorten, schulabgleich (Vorschläge für offene Schulen), personen
                               (keine Namen), site (Bau), links (gehen sie noch?),
                               abruf (robots.txt), cli
  tests/                       ohne Netz
public/data/                 die Kartendaten (erzeugt, im Git): index.json, abdeckung.json,
                             flaechen.json (Grenzen vom BKG). Die letzten beiden lädt die Karte
                             erst, wenn jemand die Abdeckung wählt
index.html, main.js          die Karte (Vite, MapLibre, Positron von OpenFreeMap)
  js/data/                     Modell, Laden
  js/map/                      Ebenen, Hintergrundkarten
  js/ui/                       Legende, Kommune, Schule, Gebiet, Säulen, Platz der Panels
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
uv run schulwegplaene verorten     # Schulen zuordnen, ohne Netz mit den Listen aus osm/
uv run schulwegplaene site         # Kartendaten nach public/data/, außer den Flächen
uv run schulwegplaene durchsehen   # was in config/ neu ist, gleiche Namen, falscher umfang
uv run schulwegplaene zahlen       # Zahlen in README und QUELLEN nachziehen
uv run pytest && uv run ruff check
```

## Workflows

| Workflow | Was er tut | Ergebnis | von allein |
|---|---|---|---|
| CI | Pipeline und Karte prüfen, auf `main` ausliefern | GitHub Pages, nur im öffentlichen Repo | bei jedem Push |
| Stammdaten holen | alle Gemeinden, Kreise und Gemeindeverbände (BKG, Webseiten und Lage aus Wikidata) und alle Schulen (OpenStreetMap) | Branch `daten/stamm` | – |
| Flächen holen | Grenzen der Gemeinden und Kreise vom BKG, vereinfacht für die Karte | Branch `daten/flaechen` | – |
| Kommunen durchsuchen | die Webseiten auf dieser Liste der Größe nach auf Schulwegpläne absuchen | Branch `daten/suche` | – |
| Schulseiten durchsuchen | Webseiten der Schulen absuchen, je Land; Adressen aus dem Schulabgleich, mit `weitere` die übrigen aus JedeSchule und von den Kommunen, mit `alle` beide, mit `spuren` nur die aus „Spuren suchen“ | Branch `daten/schulen` | am 28. September |
| Spuren suchen | im Verzeichnis von Common Crawl deutsche Adressen mit „Schulweg“ und Ähnlichem finden | Branch `daten/spuren`, bleibt intern | am 2. jedes Monats |
| Dateien vorprüfen | die Plandateien darunter, die noch fehlen, öffnen: tot, doppelt, für welche Schule, Datum | Branch `daten/pruefung`, bleibt intern | nach „Spuren suchen“ |
| Seiten lesen | bekannte Seiten mit Planlisten (auch in Rahmen) oder Sitemaps öffnen und ihre Links festhalten | Branch `daten/seiten` | – |
| Datum nachsehen | Pläne ohne sicheres Datum öffnen: Textstellen und Datum der PDF-Datei | Branch `daten/datum` | – |
| Links prüfen | jeden Link der Karte einmal öffnen: tot, Webseite statt Datei, keine Antwort | Zusammenfassung des Laufs | am 6. jedes Monats, nur im öffentlichen Repo |

Die Datenläufe laufen auf GitHub, weil manche Entwicklungsumgebungen weder die Seiten der Städte noch die
Downloads erreichen. Von Hand starten lassen sich alle. Wer etwas auf einen Branch legt, läuft nur im internen
Repo; „Links prüfen“ legt nichts ab und läuft darum im öffentlichen, wo die Minuten nichts kosten. Die beiden
Suchen heben frühere Funde auf, die übrigen Läufe ersetzen ihren Branch: erst übernehmen, dann den nächsten
starten. In die Karte kommt nichts von allein, übernehmen und durchsehen muss ein Mensch. In öffentlichen
Repos schaltet GitHub Zeitpläne ab, wenn sich dort 60 Tage nichts tut.

**Ohne Minuten zu verbrauchen:** „Schulseiten durchsuchen“ lässt sich von Hand auch im öffentlichen Repo
starten, dort sind Läufe kostenlos. Die Funde hat dann noch niemand auf Namen durchgesehen, darum landen sie
nicht auf `daten/schulen`, sondern verschlüsselt auf `daten/verschluesselt`. Lesen kann sie nur, wer den
Schlüssel zu `werkzeuge/funde.pem` hat. Wer ihn nicht hat, macht ein neues Paar und veröffentlicht das neue
Zertifikat vor dem Lauf:

```bash
openssl req -x509 -newkey rsa:3072 -nodes -days 3650 -subj "/CN=schulwegplaene Funde" \
  -keyout ~/funde.key -out werkzeuge/funde.pem      # der Schlüssel gehört nicht ins Repo
git fetch https://github.com/vizsim-lab/schulwegplaene daten/verschluesselt
mkdir /tmp/lauf
git show FETCH_HEAD:funde.cms | openssl cms -decrypt -inform DER -inkey ~/funde.key | tar xz -C /tmp/lauf
uv run schulwegplaene schulen-ergaenzen /tmp/lauf/pipeline/suche/schulen    # aus pipeline/
```

Viele Webseiten antworten beim ersten Mal nicht. Dafür gibt es einen zweiten Versuch, der auch andere
Schreibweisen der Adresse probiert: `unfertig` bei den Kommunen, `nochmal` bei den Schulen. `nochmal` bei
den Kommunen geht zusätzlich alle ohne Treffer gründlicher durch.

„Stammdaten holen“ braucht es nur alle paar Monate, für neue Schulen, Gebietsreformen und geänderte
Webseiten. Die Schulen kommen aus dem Auszug für Deutschland (rund 4,5 GB): Die Geofabrik sperrt ihn in
robots.txt, der [Spiegel der GWDG](https://ftp5.gwdg.de/pub/misc/openstreetmap/) nicht. Overpass bleibt außen
vor, das ist ein Gemeinschaftsdienst für kleine Fragen. Wechselt eine Gemeinde ihren Schlüssel, bekommt sie in
`config/` von Hand den neuen `ags`.

Die Branches haben keine gemeinsame Geschichte mit `main` und werden nie gemergt. Übernommen wird nur, was
nach `main` gehört:

```bash
git fetch
git checkout origin/daten/stamm -- pipeline/osm pipeline/lagen pipeline/suche/kommunen.csv
git checkout origin/daten/suche -- pipeline/suche/protokoll.csv
git checkout origin/daten/flaechen -- public/data/flaechen.json      # einmal im Jahr, nach „Stammdaten holen“
git show origin/daten/datum:pipeline/suche/daten.json > pipeline/suche/daten.json   # .gitignore hält sie draußen
```

**Die Funde** auf `daten/suche` und `daten/schulen` nennen je Kommune oder Schule die Seiten mit Titel, dem
Satz um das Wort „Schulwegplan“ und Links. Namen, Kontaktangaben und Fotos nimmt `suche.ohne_namen` heraus,
bevor etwas abgelegt wird. Rutscht doch ein Name durch, gehört der Vorname in die Liste in `personen.py`; der
nächste Lauf kürzt dann auch die alten Funde. Veröffentlicht werden nur Seiten und Links, die Sätze bleiben
intern: Dort stehen am ehesten noch Namen, die der Filter nicht kennt.

## Sammeln

1. **Suchen:** Einmal im Monat fragt „Spuren suchen“ nach neuen Adressen, „Dateien vorprüfen“ öffnet sie.
   Das bringt am meisten für wenig Aufwand. Gründlicher, aber langsam: „Kommunen durchsuchen“ mit einer
   Größenklasse (`ab`, `bis`), schon durchsuchte Kommunen überspringt der Lauf, oder „Schulseiten
   durchsuchen“ mit den Kürzeln der Länder.
2. **Übernehmen:** Funde ins Arbeitsverzeichnis holen, dann einen Entwurf für `config/` schreiben lassen:

   ```bash
   git archive origin/daten/suche pipeline/suche/funde | tar x
   git archive origin/daten/schulen pipeline/suche/schulen | tar x
   git archive origin/daten/pruefung pipeline/suche/pruefung.json | tar x
   cd pipeline
   uv run schulwegplaene uebernehmen dateien     # zuerst: vorgeprüfte Dateien aus Common Crawl
   uv run schulwegplaene gemeinden               # Schulen ohne Eintrag in OpenStreetMap zuordnen
   uv run schulwegplaene uebernehmen kommunen    # Kommunen, die noch fehlen oder nur Schulfunde haben
   uv run schulwegplaene uebernehmen schulen     # Schulen, die noch keinen Plan haben
   uv run schulwegplaene durchsehen              # alles Neue in einer Liste
   ```

   `uebernehmen dateien` trägt ein, was neu ist, ersetzt eine ältere Fassung nur mit sicherem Datum und nennt
   unter „Ansehen“, was ein Mensch entscheiden muss. **Durchsehen gehört immer dazu:** Namen aus Dateinamen
   glätten, Verwechslungen herausnehmen ([config/README.md](../pipeline/config/README.md)). Was herausfällt,
   kommt mit Grund nach `config/verworfen.csv`, sonst bringt es das nächste Übernehmen wieder. Lässt sich eine
   Webseite keiner Gemeinde zuordnen, hilft eine Zeile in `config/webseiten.csv`.
3. **Verorten:** `uv run schulwegplaene verorten`, Zeilen mit `guete` unter 1 ansehen. Für offene Schulen
   nennt „Stammdaten holen“ im Bericht Vorschläge aus dem Schulabgleich, oder man sucht sie in
   `osm/<LAND>.csv`; was passt, kommt in die Spalte `osm`.
4. **Datum:** „Datum nachsehen“ mit den neuen Codes starten. Was im Plan gedruckt steht, von Hand mit
   `stand_aus: plan` eintragen, den Rest mit `uv run schulwegplaene daten-eintragen`.
5. `uv run schulwegplaene site` und `zahlen`, Tests, Push.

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
schiebt. Danach baut die CI im öffentlichen Repo die Karte und liefert sie aus. Meldungen und Pull Requests
kommen im öffentlichen Repo an, eingearbeitet werden sie im internen, sonst überschreibt sie die nächste
Veröffentlichung.
