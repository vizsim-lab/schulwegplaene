"""Kartendaten bauen: Konfiguration und Lagen -> public/data/index.json. Daneben liegt
abdeckung.json (abdeckung.py), das die Karte erst lädt, wenn jemand die Abdeckung sehen will.

Aufbau (Vertrag mit js/data/modell.js, geprüft in tests/unit/vertrag.test.js; `VERSION` in beiden
erhöhen, wenn sich Felder ändern): `version`, `stand` (jüngste Recherche) und drei Tabellen
(`felder` + `werte`), die über Zeilennummern aufeinander zeigen:

- `kommunen`: je Kommune oder Kreis eine Zeile, auch ohne einzeln erfasste Pläne; `umfang` = Zahl
  der Pläne laut Kommune (`mindestens` = 1: Liste nicht vollständig gesehen); `einwohner` (BKG,
  sonst Wikidata) entscheidet, welche Namen in der Karte Platz bekommen
- `plaene`: `kommune`; `schulen` als Liste (ein Plan kann für mehrere gelten); `stand` als JJJJ,
  JJJJ-MM oder JJJJ-MM-TT oder null, `stand_aus` seine Herkunft; `direkt` = 1, wenn `link` zum Plan
  selbst führt, sonst zur Liste der Kommune oder zur Seite der Schule
- `orte`: Punkte in der Karte; `plaene` = alle Pläne für diesen Ort (etwa mit einem Ausschnitt)

Der Bau hängt nur an den Dateien im Repo: gleiche Eingabe, gleiche Ausgabe. So prüft die CI, dass
public/data/ zur Konfiguration passt (`schulwegplaene site --nur-pruefen`).
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from schulwegplaene import abdeckung
from schulwegplaene.config import Pfade, kommunen, plaene
from schulwegplaene.verorten import lagen

VERSION = 2
KOMMUNEN = ("code", "ags", "name", "land", "lon", "lat", "zugang", "umfang", "mindestens", "pflege",
            "liste", "hinweis", "recherche", "einwohner")
PLAENE = ("kommune", "id", "schulen", "zusatz", "adresse", "stand", "stand_aus", "link", "direkt")
ORTE = ("kommune", "name", "lon", "lat", "plaene")


def einwohner(pfade: Pfade) -> dict[str, int | None]:
    """Amtlicher Schlüssel -> Einwohnerzahl, aus der Liste der Suche. Bei vielen Gemeindeverbänden
    ist sie nicht bekannt und steht dort als 0."""
    pfad = pfade.suche / "kommunen.csv"
    if not pfad.is_file():
        return {}
    with pfad.open(encoding="utf-8", newline="") as f:
        return {z["ags"]: int(z["einwohner"]) or None for z in csv.DictReader(f, delimiter=";")}


def baue(pfade: Pfade | None = None) -> dict:
    pfade = pfade or Pfade()
    leute = einwohner(pfade)
    alle = list(kommunen(pfade).values())
    nr = {k.code: i for i, k in enumerate(alle)}
    lage = lagen(pfade)
    zeilen = []
    orte: dict[tuple[int, float, float], tuple[dict, list[int]]] = {}
    for i, p in enumerate(plaene(pfade)):
        zeilen.append([nr[p.kommune], p.id, list(p.schulen), p.zusatz or None, p.adresse or None,
                       p.stand, p.stand_aus, p.link, int(p.direkt)])
        for schule in p.schulen:
            if ort := lage.get((p.kommune, schule, p.zusatz)):
                namen, liste = orte.setdefault((nr[p.kommune], *ort), ({}, []))
                namen[schule] = None
                if i not in liste:
                    liste.append(i)
    return {
        "version": VERSION,
        "stand": max(k.recherche for k in alle),
        "kommunen": {"felder": list(KOMMUNEN), "werte": [
            [k.code, k.ags, k.name, k.land, *k.lage, k.zugang, k.umfang, int(k.mindestens),
             k.pflege, k.liste, k.hinweis, k.recherche, leute.get(k.ags)] for k in alle]},
        "plaene": {"felder": list(PLAENE), "werte": zeilen},
        "orte": {"felder": list(ORTE), "werte": [
            [k, " · ".join(namen), lon, lat, liste] for (k, lon, lat), (namen, liste) in
            orte.items()]},
    }


def _json(x) -> str:
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def text(index: dict) -> str:
    """index.json mit einer Zeile je Datensatz – so zeigt ein Diff, was sich ändert."""
    teile = []
    for k, v in index.items():
        if isinstance(v, dict):
            werte = ",\n".join(_json(z) for z in v["werte"])
            v = f'{{"felder":{_json(v["felder"])},"werte":[\n{werte}\n]}}'
        else:
            v = _json(v)
        teile.append(f'"{k}":{v}')
    return "{\n" + ",\n".join(teile) + "\n}\n"


def _dateien(pfade: Pfade) -> dict[str, str]:
    return {"index.json": text(baue(pfade)), "abdeckung.json": text(abdeckung.baue(pfade))}


def schreibe(pfade: Pfade) -> list[Path]:
    pfade.karte.mkdir(parents=True, exist_ok=True)
    raus = []
    for name, inhalt in _dateien(pfade).items():
        raus.append(pfade.karte / name)
        raus[-1].write_text(inhalt, encoding="utf-8")
    return raus


def veraltet(pfade: Pfade) -> list[str]:
    """Dateien in public/data/, die nicht zu diesem Stand passen."""
    return [name for name, inhalt in _dateien(pfade).items()
            if not (pfad := pfade.karte / name).is_file() or pfad.read_text("utf-8") != inhalt]
