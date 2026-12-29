# pipeline/config – die Sammlung

Hier wird von Hand gepflegt, was die Karte zeigt. Gelesen und geprüft wird alles von
`src/schulwegplaene/config.py`: Ein Eintrag, der die Regeln verletzt, bricht den Bau ab und nennt die
Zeile.

| Pfad | Inhalt |
|---|---|
| `kommunen/<LAND>.yaml` | je Kommune, Kreis oder Gemeindeverband ein Eintrag |
| `plaene/<code>.csv` | die Pläne einer Kommune, eine Zeile je Plan |
| `robots.yaml` | Ausnahmen von robots.txt (bisher keine) |

## Kommunen

```yaml
- code: hannover               # unveränderlich: Er steckt in geteilten Links und Dateinamen
  ags: "03241001"              # amtlicher Gemeindeschlüssel; Kreise 5 Ziffern, Gemeindeverbände 9
  name: Hannover
  lage: [9.7332, 52.3705]      # [Länge, Breite] des Punkts
  zugang: plaene_online
  umfang: 70                   # Zahl der Pläne laut Kommune
  mindestens: true             # … und die Liste ist nicht vollständig gesehen
  stand: "2026"                # Vorgabe für alle Pläne ohne eigenen Stand
  stand_aus: seite
  pflege: alle zwei Jahre      # wie oft die Kommune erneuert, in ihren Worten
  recherche: 2026-12-29        # zuletzt angesehen
  robots: erlaubt
  liste: https://…             # Seite mit den Plänen
  basis: https://…             # Anfang der Links in plaene/<code>.csv
  hinweis: >-                  # ein bis drei Sätze, stehen so in der Karte
    …
```

Pflicht sind `code`, `ags`, `name`, `lage`, `zugang`, `recherche`, `robots` und `hinweis`. Gemeindeverbände
sind Verbandsgemeinden, Samtgemeinden, Ämter und Verwaltungsgemeinschaften; bei ihnen stehen in `ags` die
ersten neun Ziffern des Regionalschlüssels.

| `zugang` | Bedeutung |
|---|---|
| `plaene_online` | ein Plan je Schule im Netz |
| `einzeln` | nur für einzelne Schulen gefunden |
| `karte` | digitale Karte der Kommune, auch wenn es daneben Pläne einzelner Schulen gibt |
| `geodaten` | Geodienst (WMS, WFS), in der Karte zusammen mit `karte` |
| `auf_anfrage` | es gibt Pläne, aber nicht im Netz |
| `pruefen` | Hinweis gefunden, Fundort oder Stand noch offen |

`robots` hält fest, was robots.txt am Tag der Recherche sagte: `erlaubt`, `claude_gesperrt` (für andere
erlaubt), `pdf_gesperrt`, `ganz_gesperrt`, `bot_pruefung`, `nicht_erreichbar`, `ungeprueft`.

## Pläne

`schule;zusatz;adresse;stand;stand_aus;datei`, bei Bedarf dahinter `osm`.

- **`schule`:** Name wie bei der Kommune. Gilt ein Plan für mehrere Schulen, stehen sie mit ` | `
  dazwischen.
- **`zusatz`:** was den Plan von einem anderen derselben Schule unterscheidet („kleinerer
  Ausschnitt“, ein Ortsteil). Schule und Zusatz zusammen sind eindeutig und unveränderlich, daraus
  wird die Kennung im Link.
- **`stand`:** `JJJJ`, `JJJJ-MM` oder `JJJJ-MM-TT`. Leer heißt: Es gilt die Vorgabe der Kommune, sonst
  „ohne Datum“. Nie schätzen.
- **`stand_aus`:** woher das Datum kommt. Steht etwas zur Wahl, gilt die Reihenfolge der Tabelle.
- **`datei`:** der Link zum Plan, hinter `basis` oder ganz mit `https://`. Leer: Die Karte verlinkt die
  Liste.
- **`osm`:** feste Lage, wo der Abgleich über den Namen nichts oder etwas Falsches findet: die Kennung
  aus OpenStreetMap (`way/123`), bei mehreren Schulen je Schule eine, durch `|` getrennt. `-` heißt:
  dort nicht zu finden, keine Lage raten. Vorschläge nennt der Bericht von „Schulen verorten“.

| `stand_aus` | Bedeutung |
|---|---|
| `plan` | steht im Plan, oft klein in Legende oder Impressum |
| `seite` | die Webseite der Kommune oder Schule nennt es |
| `dateiname` | Jahr oder Datum im Dateinamen |
| `schuljahr` | der Plan gilt für ein Schuljahr |
| `meldung` | aus einer Pressemeldung |
| `datei` | so alt ist die PDF-Datei (Metadaten): Der Plan kann älter sein |
| `upload` | nur das Hochladedatum: Der Plan kann älter sein |

## Eine Kommune ergänzen

1. Eintrag in `kommunen/<LAND>.yaml`, Planliste in `plaene/<code>.csv`.
2. Workflow „Schulen verorten“ mit dem Code starten, er bringt `osm/<code>.csv` und
   `lagen/<code>.csv`. Zeilen mit `guete` unter 1 ansehen.
3. `uv run schulwegplaene site`, dann `uv run pytest`.
