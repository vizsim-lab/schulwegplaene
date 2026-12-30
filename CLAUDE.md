# CLAUDE.md — schulwegplaene

Karte der Schulwegpläne in Deutschland: wo es sie gibt, von wann sie sind und wo man sie findet. Aufbau und
Stil wie `vizsim-lab/tempokarte` und `vizsim-lab/zaehlkarte`, von dort stammen auch Karten-, Such- und
Panel-Bausteine. Auswertungen zum Schulweg-Verdacht gehören in die Schulwege-Karte
(`vizsim/berlin-traffic-counts_schulwege`), nicht hierher.
Überblick: `README.md`. Einzelheiten: `docs/` (KARTE, QUELLEN, ENTWICKLUNG).
Diese Datei = die Regeln, die in jeder Session gelten.

## Harte Regeln

- **Zwei Repos:** Gearbeitet wird in `vizsim-lab/schulwegplaene-intern`, öffentlich ist
  `vizsim-lab/schulwegplaene`. Dorthin geht nur der geprüfte Stand über `werkzeuge/veroeffentlichen.sh`, ohne
  Vorgeschichte, nie ein direkter Push.
- **`pipeline/config/` ist die einzige Quellenliste** (Aufbau: `pipeline/config/README.md`). Im Frontend wird
  nichts nachgetragen.
- **Kein Datum ohne Herkunft, kein geschätztes Datum.** `stand` braucht `stand_aus`. Das Datum der PDF-Datei
  heißt `datei`, ein Hochladedatum `upload`; bei beiden sagt die Karte „der Plan kann älter sein“. Was nirgends
  steht, bleibt „ohne Datum“.
- **Pläne verlinken, nie spiegeln.** Keine PDFs, Bilder oder Ausschnitte im Repo: Die Rechte liegen bei den
  Kommunen. Auf Bitte der Zuständigen fliegt ein Link sofort raus (Formular „Link entfernen lassen“).
- **Die Sammlung steht unter der ODbL.** Nach `pipeline/config/` kommt nur, was dazu passt: selbst
  Nachgesehenes, OpenStreetMap (ODbL) und Gemeinfreies (CC0, etwa Wikidata). CC BY (GeoNames) und dl-de/by
  (BKG) passen nicht, „nur nichtkommerziell“ und Daten ohne Lizenz auch nicht.
- **Codes, Schulnamen und Zusätze sind Kennungen** in geteilten Links: `code` nie umbenennen, `schule` und
  `zusatz` nur, wenn sie falsch sind. Permalink-Kürzel (`js/utils/permalinkFormat.js`) nie umdeuten, nur
  ergänzen.
- **Erzeugte Dateien nicht von Hand ändern:** `public/data/` (`uv run schulwegplaene site`, die Flächen:
  Workflow „Flächen holen“), `pipeline/osm/` und `pipeline/suche/kommunen.csv` (`stammdaten`), `pipeline/lagen/`
  (`verorten`), der Rest von `pipeline/suche/` (`suchen`, `schulen`). Liegt eine Schule falsch, hilft die Spalte
  `osm` in der Planliste.
- **Unsichere Lagen bleiben leer.** Lieber keine Lage als eine geratene.
- **Funde werden veröffentlicht, darum ohne Namen:** Was die Läufe auf die Branches `daten/…` legen, geht vorher
  durch `suche.ohne_namen` (Regeln in `personen.py`): keine Beschäftigten, keine Kontaktangaben, keine Fotos, nur
  Links, die zu einem Plan führen können. Veröffentlicht werden Seiten und Links, keine Textauszüge. Nach
  `main` kommen Protokoll, Lagen und die geprüften Einträge in `config/`.
- **Lücken zeigen:** Das Protokoll der Suche nennt auch Kommunen ohne Treffer. „Nichts gefunden“ heißt nie
  „gibt es nicht“.
- **Abrufe nur über `schulwegplaene.abruf`** (robots.txt nach RFC 9309, Crawl-delay). Recherche (`suchen`,
  `schulen`, `lesen`) achtet zusätzlich auf Sperren für Claude (`abruf.auch_fuer`). Bot-Prüfungen nie umgehen. Eine
  Ausnahme in `config/robots.yaml` beschließt die Projektleitung.
- **Vertrag Pipeline–Karte:** Aufbau von `index.json` im Kopf von `pipeline/src/schulwegplaene/site.py`, der von
  `abdeckung.json` in `abdeckung.py`. Ändert er sich: `VERSION` dort und in `js/data/modell.js` oder
  `js/data/abdeckung.js` erhöhen, `tests/unit/daten.js` und `tests/unit/vertrag.test.js` mitziehen.
- **Keine Namen einzelner Beschäftigter** in Daten, Doku oder Issues.
- **OpenStreetMap nur als Auszug** vom Spiegel der GWDG, gefiltert mit osmium. Overpass nicht belasten.
- **Ohne API-Schlüssel:** Hintergrund OpenFreeMap (lokale `public/style.json`), Relief Mapterhorn, Suche Photon,
  Grenzen und Einwohner BKG (Quellenangabe in Karte und README). Die Karte wartet auf `style.load`, nicht auf
  `load`, und muss ohne Hintergrundkarte laufen.
- **MapLibre** nur über `js/lib/maplibre.js`, wird nicht gebündelt (`vite.config.js`); `appType: "mpa"` bleibt.
- **`data-tip` nur an ⓘ,** nie an Knöpfen oder Links: Der Tooltip fängt Klicks ab. Bedienelemente bekommen
  `title` und `aria-label`.
- **Fremde Texte** (Namen, Hinweise, Links) nur über `esc()` ins HTML, mit `lang="de"`.
- **Abdeckung heißt „gefunden“,** nie „vorhanden“. Flächen vom BKG bleiben eine eigene Datei außerhalb der
  Sammlung (dl-de/by-2-0).
- **Ohne DOM halten:** `js/data/modell.js`, `js/data/abdeckung.js`, `js/ui/diagramme.js`,
  `js/utils/permalinkFormat.js`, `js/utils/platzRechnung.js`, `js/sprache/texte.js`.

## Konventionen

- **pnpm**, nie npm (`packageManager` in `package.json`, CI mit `--frozen-lockfile`). **uv**, nie `pip`.
- **Sprache:** Deutsch in Doku, Kommentaren und Bezeichnern. Oberfläche Deutsch und Englisch: jeder neue Text in
  beiden Sprachen in `js/sprache/texte.js`, der deutsche auch im HTML (Tests prüfen beides). Hinweise aus der
  Sammlung bleiben deutsch.
- **Farben:** Blau bis drei Jahre, Orange darüber, hohl ohne Datum, Ring für digitale Karten. Nie nur Farbe als
  Träger einer Aussage. Neue Stufen gegen Farbfehlsichtigkeit prüfen.
- **Tests:** Browser-Tests laufen mit den kleinen Daten aus `tests/unit/daten.js`, damit neue Kommunen nichts
  brechen. Vor jedem Push `pnpm test:unit`, `pnpm test:web`, in `pipeline/` `uv run pytest` und
  `uv run ruff check`.
- Die Grenze des Handy-Layouts (760 px, `MOBIL_BIS`) steht auch in `index.html` und `style.css`.
- Ausgeliefert wird aus dem öffentlichen Repo, nach grünen Tests. Größere Umbauten auf einem Branch mit PR.
