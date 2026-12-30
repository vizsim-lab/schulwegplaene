# Quellen

Stand 30.12.2026. Die maßgebliche Liste ist [`pipeline/config/`](../pipeline/config), hier steht das
Warum. Was gerade fehlt, sagt `uv run schulwegplaene offen`.

## Wie weit die Sammlung ist

3.899 Pläne aus 1.080 Kommunen und Kreisen. Durchsucht sind zwei Arten von Webseiten:

- **Kommunen:** alle 10.747 Gemeinden, 294 Landkreise und die 843 Gemeindeverbände mit eigener Webseite.
  2.800 Gemeinden haben keine eigene, sondern stehen bei ihrem Verband, bei 25 ist keine bekannt. 674
  Webseiten ließen sich nicht lesen: 417 antworteten nicht, 155 sperren Claude, 102 sperren alle Robots.
- **Schulen:** 27.932 eigene Webseiten, die Adressen nennen der Schulabgleich, JedeSchule und die Kommunen.
  4.271 antworteten nicht, 439 sperren Robots.

| Land | in der Karte | Pläne | Kommunen durchsucht | nicht lesbar | Schulen durchsucht | nicht lesbar |
|---|---|---|---|---|---|---|
| Baden-Württemberg | 571 | 1.948 | 1.150 | 28 | 3.762 | 496 |
| Hessen | 174 | 514 | 442 | 31 | 2.216 | 1.045 |
| Nordrhein-Westfalen | 117 | 470 | 427 | 87 | 5.566 | 737 |
| Bayern | 70 | 304 | 2.398 | 208 | 4.368 | 859 |
| Niedersachsen | 44 | 234 | 1.088 | 43 | 3.163 | 394 |
| Sachsen | 15 | 134 | 479 | 42 | 1.557 | 109 |
| Schleswig-Holstein | 46 | 98 | 1.198 | 28 | 937 | 139 |
| Berlin | 1 | 86 | 1 | 0 | 941 | 91 |
| Rheinland-Pfalz | 14 | 45 | 2.453 | 106 | 1.429 | 214 |
| Brandenburg | 12 | 29 | 477 | 11 | 738 | 118 |
| Mecklenburg-Vorpommern | 5 | 19 | 806 | 20 | 572 | 42 |
| Hamburg | 1 | 5 | 1 | 1 | 476 | 26 |
| Saarland | 1 | 4 | 58 | 7 | 331 | 56 |
| Sachsen-Anhalt | 4 | 4 | 247 | 35 | 941 | 73 |
| Thüringen | 4 | 3 | 657 | 26 | 733 | 215 |
| Bremen | 1 | 2 | 2 | 1 | 202 | 96 |

Dass Baden-Württemberg vorn liegt, passt zur Rechtslage: Dort sind Schulwegpläne Pflicht. Am deutlichsten
ist das bei Gemeinden unter 5.000 Einwohnern: In Baden-Württemberg haben wir bei 193 von 565 einen Plan
gefunden, im übrigen Deutschland bei 47 von 7.247.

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
  Adressen nur noch ihre Startseite aus. „Links prüfen“ öffnet jeden Monat jeden Link der Karte einmal. Am
  30. Dezember 2026 waren von 3.929 vierzehn tot, sie sind ersetzt oder herausgenommen; 619 ließen sich
  nicht prüfen, meist wegen robots.txt.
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

Drei Wege führen zu den Plänen, immer nur zu dem, was robots.txt erlaubt, und mit Pausen:

- **„Kommunen durchsuchen“** öffnet die Webseite jeder Kommune: robots.txt, Sitemap, Startseite, dann die
  Suche der Webseite selbst, höchstens 30 Abrufe.
- **„Schulseiten durchsuchen“** tut dasselbe bei den Schulen, höchstens neun Abrufe je Schule. Die Adressen
  stammen aus dem [Schulabgleich](https://schulabgleich.osm-verkehrswende.org), von
  [JedeSchule](https://jedeschule.codefor.de) und aus Links der Kommunen. Übernommen werden davon nur die
  Pläne, die wir auf den Webseiten selbst gesehen haben.
- **„Spuren suchen“** fragt nicht die Webseiten, sondern das Verzeichnis von
  [Common Crawl](https://commoncrawl.org), einem gemeinnützigen Archiv des Webs: In welchen deutschen Adressen
  kommt „Schulweg“ oder ein verwandtes Wort vor? Die Webseiten von Schulen, die so auffallen, liest
  „Schulseiten durchsuchen“ danach gezielt, die Dateien öffnet „Dateien vorprüfen“. Common Crawl sperrt sein
  Datenverzeichnis für Suchmaschinen, lädt zum Herunterladen aber ausdrücklich ein. Die Ausnahme steht in
  [`robots.yaml`](../pipeline/config/robots.yaml).

Gesucht wird in Adressen, Links und Titeln nach „Schulweg“ und Verwandtem: Gehwegplan, Fußwegeplan,
Schulradweg, „sicher zur Schule“. Erst seit Ende Dezember 2026 gehört „Schul- und Radwegeplan“ dazu. So
nennen viele Schulen in Baden-Württemberg ihren Plan, die Suche hatte das bis dahin übersehen. Mit den neuen
Wörtern sind seitdem alle Schulen noch einmal durchsucht. In den 14 Ländern außer Baden-Württemberg und
Hessen kamen dabei unter gut 23.000 Webseiten nur sieben Pläne dazu. Die Lücke liegt dort also kaum noch an der
Suche. Für die Kommunen hält [`protokoll.csv`](../pipeline/suche/protokoll.csv) fest, was dabei herauskam,
auch wo nichts gefunden wurde. Die Funde selbst liegen auf den Branches `daten/suche` und `daten/schulen`.

Was der dritte Weg über die beiden anderen sagt: Bei den Kommunen kannten wir rund neun von zehn Webseiten mit
Plan schon. Bei den Schulen fehlte viel, denn viele nennen ihren Plan nur auf einer Unterseite, zu der weder
Startseite noch Suche führen.

Im Verzeichnis stehen auch viele Dateien, die es nicht mehr gibt oder die eine Schule von der Stadt kopiert
hat. „Dateien vorprüfen“ öffnet deshalb jede einmal und vergleicht sie mit den Plänen der Karte. Von 1.319
Dateien, die im Dezember 2026 noch fehlten, waren 1.017 lesbar und 164 tot, der Rest gesperrt oder nicht
erreichbar. Rund 230 Pläne kamen so in die Karte. Die meisten übrigen waren Kopien, ältere Fassungen oder gar
keine Pläne, sie stehen mit Grund in [`verworfen.csv`](../pipeline/config/verworfen.csv).

Was beim ersten Mal nicht antwortete, bekam einen zweiten Versuch. Kommunen ab 5.000 Einwohnern ohne Treffer
liefen ein zweites Mal mit doppelt so vielen Abrufen, Ende Dezember 2026 noch einmal mit der verbesserten Suche
die in Baden-Württemberg, Bayern und Hessen (ab 1.000 Einwohnern) und in Nordrhein-Westfalen, Niedersachsen,
Schleswig-Holstein, Rheinland-Pfalz und Sachsen (ab 2.000). Das brachte nur noch wenige neue, bei den
Webseiten der Gemeindeverbände gar keine.

Viele kleine Gemeinden haben keine eigene Webseite, sondern eine Unterseite bei ihrem Verband. Jede Webseite
kommt nur einmal dran, im Protokoll steht bei den anderen `mitgesucht`. Nicht als Treffer zählen die
Behördenwegweiser der Länder, die überall denselben Text über Schulwegpläne zeigen, und Ergebnisseiten, die
nur das Suchwort wiederholen.

Was die Läufe nicht sehen: Seiten, die ihren Inhalt erst mit JavaScript laden, Pläne, die nur als Bild in
einer Seite stehen, und solche, die anders heißen. Königsbrunn nennt seinen „Schulweg sicher“.

Als Nächstes lohnen sich:

- die Kommunen, die sich nicht lesen ließen (`ergebnis` im Protokoll), von Hand, zuerst die großen: Hagen,
  Bremerhaven, Recklinghausen, Delmenhorst, Gladbeck, Bocholt. Bei Schwäbisch Gmünd, Brühl (Rheinland),
  Königswinter, Rödermark und Neunkirchen (Saar) zeigt Common Crawl Adressen mit Plänen.
- Schulen, deren Webseite nicht antwortete
- der Ordner des Hochtaunuskreises mit den Plänen seiner Schulen, den Robots nicht öffnen dürfen
- die Großstädte ohne Fund bei der Stadt: Köln, Duisburg, Münster und Augsburg
- Kommunen, deren Liste gefunden, aber noch nicht einzeln erfasst ist (`uv run schulwegplaene offen`)

## Lage

- **Schulen:** alle rund 32.400 mit Namen aus OpenStreetMap, je Land eine Liste in `pipeline/osm/` (ODbL). Jede
  hat den Schlüssel der Gemeinde, in deren Grenzen sie liegt.
- **Schulen, deren Name in OpenStreetMap nicht reicht:** Der
  [Schulabgleich](https://schulabgleich.osm-verkehrswende.org)
  ([Quelltext](https://github.com/osmberlin/osm-schulabgleich)) ordnet amtliche Schuldaten den Objekten in
  OpenStreetMap zu. Daraus kommen Vorschläge für die Spalte `osm`. Übernommen wird nur die Kennung: Die
  gemischte Datei hat laut dem Projekt keine klare Lizenz.
- **Gemeinden, Kreise und Verbände:** Grenzen, Schlüssel und Einwohnerzahlen aus den Verwaltungsgebieten
  1:250 000 des Bundesamts für Kartographie und Geodäsie (Gebietsstand 1. Januar 2026, Einwohner
  31. Dezember 2025; © BKG, dl-de/by-2-0), Webseiten, Namen und Lage aus Wikidata (CC0). 28 Gemeinden haben dort
  keine Webseite, die meisten im Norden und Osten.
