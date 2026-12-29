# Quellen

Stand 29.12.2026. Die maßgebliche Liste ist [`pipeline/config/`](../pipeline/config), hier steht das
Warum. Was gerade fehlt, sagt `uv run schulwegplaene offen`.

## Wie weit die Sammlung ist

2.921 Pläne aus 827 Kommunen und Kreisen. Durchsucht sind zwei Arten von Webseiten:

- **Kommunen:** 4.815 Webseiten, nämlich alle 3.234 Städte, Gemeinden und Kreise ab 5.000 Einwohnern, 687
  kleinere Gemeinden in Baden-Württemberg und Hessen und 894 Verbandsgemeinden, Samtgemeinden, Ämter und
  Verwaltungsgemeinschaften. 406 ließen sich nicht lesen: 237 antworteten nicht, 108 sperren Claude, 61
  sperren alle Robots.
- **Schulen:** 20.937 eigene Webseiten, die Adressen nennt der
  [Schulabgleich](https://schulabgleich.osm-verkehrswende.org). 2.763 antworteten nicht, 404 sperren
  Robots.

| Land | in der Karte | Pläne | Kommunen durchsucht | nicht lesbar | Schulen durchsucht | nicht lesbar |
|---|---|---|---|---|---|---|
| Baden-Württemberg | 442 | 1.392 | 1.131 | 32 | 2.707 | 342 |
| Nordrhein-Westfalen | 100 | 388 | 423 | 85 | 4.938 | 637 |
| Hessen | 115 | 326 | 446 | 34 | 1.737 | 573 |
| Bayern | 50 | 225 | 902 | 99 | 2.085 | 311 |
| Niedersachsen | 36 | 220 | 493 | 17 | 2.584 | 279 |
| Sachsen | 14 | 129 | 217 | 32 | 1.298 | 125 |
| Schleswig-Holstein | 36 | 83 | 195 | 8 | 712 | 72 |
| Berlin | 1 | 81 | 1 | 0 | 919 | 121 |
| Rheinland-Pfalz | 9 | 31 | 319 | 21 | 1.039 | 141 |
| Brandenburg | 12 | 25 | 190 | 7 | 686 | 83 |
| Mecklenburg-Vorpommern | 4 | 11 | 132 | 11 | 496 | 54 |
| Saarland | 1 | 4 | 58 | 7 | 260 | 26 |
| Hamburg | 1 | 2 | 1 | 1 | 449 | 27 |
| Thüringen | 3 | 2 | 173 | 18 | 594 | 233 |
| Bremen | 1 | 1 | 2 | 1 | 195 | 107 |
| Sachsen-Anhalt | 2 | 1 | 132 | 33 | 238 | 36 |

Dass Baden-Württemberg vorn liegt, passt zur Rechtslage: Dort sind Schulwegpläne Pflicht.

## Warum es keine fertige Liste gibt

Ein bundesweites Verzeichnis haben wir nicht gefunden. Selbst wo Pläne Pflicht sind, führt niemand die
Links: In Baden-Württemberg hatten 2024 in einer Umfrage des Landes 1.342 Schulen einen Plan, geantwortet
haben 1.969 von 3.472. Veröffentlicht wird meist auf den Seiten der Schulen und Schulträger
([Landtag, Drucksache 17/8078](https://www.landtag-bw.de/resource/blob/555576/d1727299e3fc66282e24ff773612b389/17_8078_D.pdf)).
„Alle“ ist deshalb ein Ziel, kein Zustand.

Wie viel fehlt, weiß niemand genau. Der ADAC schrieb 2016, etwa die Hälfte der Grundschulen habe einen Plan
([Pressemeldung vom 23.08.2016](https://presse.adac.de/meldungen/adac-ev/verkehr/schulwegplaene-orientierung-und-sicherheit-fuer-kinder.html)).
Viele werden nur gedruckt verteilt. Zur Kontrolle der Suche: Von mindestens 44 Kommunen, zu denen Websuchen
Ende 2026 Pläne zeigten, fehlten hier acht, nämlich Brannenburg, Gemmrigheim, Königsbrunn, Leichlingen, Marl,
Offenburg, Remscheid und Troisdorf. Sie sind nachgetragen.

## Welche Arten es gibt

| Art | Beispiele | In der Karte |
|---|---|---|
| ein PDF je Schule | Hannover, Nürnberg, Mannheim, Leipzig | ein Punkt je Schule |
| getrennt für Fuß und Rad | Bad Säckingen, Oberkirch, Bruchsal | ein Punkt je Schule, mehrere Pläne |
| ein Plan je Ortsteil oder für die ganze Stadt | Hamminkeln, Landsberg am Lech | Punkt der Kommune |
| Karte im Netz statt PDFs | München, Hamburg, Chemnitz, Düsseldorf | Ring |
| Schulwegplaner von schulwege.de | 22 Städte und Gemeinden, 8 Seiten für Schulen | Ring oder ein Punkt je Schule |
| Geodienst mit Schulwegen | Bielefeld, Schöneiche | Ring |
| als Bild auf einer Seite | Fröndenberg, Bad Orb | ein Punkt je Schule |
| auf Papier oder auf Anfrage | Hamburg, Ennigerloh | Punkt der Kommune |
| nur auf der Seite einer Schule | überall | ein Punkt je Schule |

Nicht jede Kommune sagt Schulwegplan. Gefunden sind auch Schulwegsicherungsplan (Limburg, Hungen),
Schulwegempfehlung (Waldshut-Tiengen), „Schulwegsicherung“ (Kaarst), Schulwegeleitplan (Gernsheim),
„Sicherer Schulweg“ (Meschede) und Kinderstadtplan (Marl).

## Wo es hakt

- **Datum:** Viele Seiten nennen keins, im Plan steht es klein in Legende oder Impressum. In Braunschweig
  steht dort „© Mai 2026“, die Seite sagt nichts. „Datum nachsehen“ öffnet deshalb jeden Plan ohne Datum
  einmal. Findet sich auch dort nichts, gilt das Datum der Datei.
- **Tote Links:** Schulen verlinken Pläne, die es nicht mehr gibt. In Kiel liefert die Stadt für die alten
  Adressen nur noch ihre Startseite aus. „Links prüfen“ öffnet jeden Link der Karte einmal. Ende 2026 waren
  von 3.051 sieben tot und einer umgeleitet, sie sind ersetzt oder herausgenommen; 446 ließen sich nicht
  prüfen, meist wegen robots.txt.
- **Neu hochgeladen heißt nicht neu:** Die Dateien des Kreises Lippe sind 2024 hochgeladen, erzeugt wurden
  sie 2010. In Baden-Baden liegen zwischen beidem elf bis zwölf Jahre.
- **Pläne hängen an einzelnen Büros:** In Berlin machte die CÖGA mbH seit 1998 Pläne für mehrere Bezirke, 2022
  noch für sieben. Sie hat die Arbeit eingestellt
  ([schulwegplaene-berlin.de](https://www.schulwegplaene-berlin.de/sites/inline.html)), ihre Sammlung im
  Netz ist fort.
- **Alte Pläne bleiben stehen:** Der älteste mit Datum ist von Oktober 2003 (Bad Orb). Oberhausen verlinkt
  29 Pläne, die Dateien sind alle vom 24. Juli 2009.
- **Alte Fassungen verschwinden:** Nürnberg hat die Pläne von 2023 mit denen von 2025 überschrieben,
  Hannover die von 2024 mit denen von 2026. Die Karte zeigt nur, was heute verlinkt ist.
- **Suchtreffer können veraltet sein.** Für München zeigten Suchmaschinen noch die alte PDF-Liste, die
  Seite leitet längst auf das digitale Portal. Jeder Eintrag braucht einen Blick auf die Seite selbst.
- **Gesperrt für Claude, für andere nicht:** unter anderem Frankfurt, Stuttgart, Lübeck, Kassel, Osnabrück,
  Offenbach und Reutlingen. Recherche mit Claude lässt diese Seiten aus, eintragen kann sie ein Mensch.
- **PDFs für alle Robots gesperrt:** 24 Kommunen, etwa Sindelfingen, Sinsheim, Albstadt und Meschede
  (`robots: pdf_gesperrt`). Verlinken geht, das Datum auslesen nicht.
- **Nicht erreichbar oder mit Bot-Prüfung:** Hamburg, Bonn, Wuppertal, Aachen, Chemnitz, Erfurt. Eine
  Prüfung wird nicht umgangen.
- **Namen in Dateinamen:** Tauberbischofsheim nennt Beschäftigte im Namen der PDF-Dateien. Verlinkt ist
  dort darum nur die Übersicht.

## Suche

Zwei Workflows gehen Webseiten durch, nur was robots.txt erlaubt und mit Pausen: „Kommunen durchsuchen“
(robots.txt, Sitemap, sonst Startseite und Suchformular, höchstens 30 Abrufe je Kommune) und
„Schulseiten durchsuchen“ (Startseite, Suche der Webseite, Sitemap, höchstens neun Abrufe je Schule).
Gesucht wird „Schulweg“ in Adressen, Links und Titeln. Für die Kommunen hält
[`protokoll.csv`](../pipeline/suche/protokoll.csv) fest, was dabei herauskam, auch wo nichts gefunden wurde.
Die Funde selbst liegen auf den Branches `daten/suche` und `daten/schulen`.

Was beim ersten Mal nicht antwortete, bekam einen zweiten Versuch. Kommunen ab 10.000 Einwohnern ohne Treffer
liefen ein zweites Mal mit doppelt so vielen Abrufen. Das lohnt sich: Oberhausen, Marburg und Rudersberg kamen
erst dabei heraus.

Was die Läufe nicht sehen: Seiten, die ihren Inhalt erst mit JavaScript laden, Suchen, die nur per POST
gehen, Pläne, die nur als Bild in einer Seite stehen, und solche, die anders heißen. Königsbrunn nennt seinen
„Schulweg sicher“.

Als Nächstes lohnen sich:

- der gründlichere Durchgang für Kommunen mit 5.000 bis 10.000 Einwohnern („Kommunen durchsuchen“, `nochmal`)
- die Kommunen, die sich nicht lesen ließen (`ergebnis` im Protokoll), von Hand, zuerst die großen: Hagen,
  Bremerhaven, Recklinghausen, Delmenhorst, Gladbeck, Bocholt, Schwäbisch Gmünd
- die Großstädte ohne Fund: Köln, Duisburg, Münster und Augsburg hat auch eine Websuche nicht ergeben
- Kommunen, deren Liste gefunden, aber noch nicht einzeln erfasst ist (`uv run schulwegplaene offen`)

## Lage

- **Schulen:** OpenStreetMap über Overpass, je Kommune eine Liste in `pipeline/osm/` (ODbL).
- **Schulen, deren Name in OpenStreetMap nicht reicht:** Der
  [Schulabgleich](https://schulabgleich.osm-verkehrswende.org)
  ([Quelltext](https://github.com/osmberlin/osm-schulabgleich)) ordnet amtliche Schuldaten den Objekten in
  OpenStreetMap zu. Daraus kommen Vorschläge für die Spalte `osm`. Übernommen wird nur die Kennung: Die
  gemischte Datei hat laut dem Projekt keine klare Lizenz.
- **Kommunen:** Lage aus GeoNames und Wikidata, Einwohnerzahl aus Wikidata (CC0).
