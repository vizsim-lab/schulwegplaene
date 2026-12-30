"""Abdeckung je Gemeinde und Kreis: Wo gibt es Pläne, wo haben wir gesucht und nichts gefunden?
-> public/data/abdeckung.json.

Vertrag mit js/data/abdeckung.js (`VERSION` in beiden erhöhen, wenn sich Felder ändern), zwei
Tabellen wie in index.json:

- `gemeinden`: `stufe` (siehe `STUFEN`), `gesucht` (Tag der letzten Suche auf der Webseite),
  `schulen` und `grundschulen` laut OpenStreetMap, `mit_plan` = Grundschulen, für die wir einen
  Plan kennen, `webseite` nur, wo kein Plan bekannt ist; `kommune` = Code des Eintrags in
  index.json, auch wenn der Plan vom Landkreis kommt
- `kreise`: Summen ihrer Gemeinden; `mit_schule` und `mit_plaenen` zählen Gemeinden

Gezählt wird, was wir gefunden haben, nicht, was es gibt: Viele Pläne stehen nur auf Papier. Wie
index.json hängt die Datei nur an den Dateien im Repo.
"""

from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

from schulwegplaene.config import LAENDER, Kommune, Pfade, Plan, kommunen, plaene
from schulwegplaene.verorten import Kandidat, alle_schulen, gemeindeschluessel

VERSION = 1
STUFEN = ("plan", "nichts", "unklar", "ohne_schule")
GEMEINDEN = ("ags", "name", "stufe", "gesucht", "schulen", "grundschulen", "mit_plan", "webseite",
             "kommune")
KREISE = ("ags", "name", "land", "mit_schule", "mit_plaenen", "grundschulen", "mit_plan", "kommune")
UNLESBAR = {"nicht_erreichbar", "gesperrt", "claude_gesperrt", "ohne_webseite", ""}
# Ein Plan für die ganze Kommune gilt für alle ihre Grundschulen, „Schulen in der Kernstadt“ nicht
ALLE = re.compile(r"alle (?:grund)?schulen", re.I)
GRUNDSCHULE = re.compile(r"grundschule|\b[gk]?gs\b", re.I)


def _zeilen(pfad: Path) -> list[dict]:
    with pfad.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def _host(url: str) -> str:
    return re.sub(r"^https?://(?:www\.)?|/+$", "", url.lower())


def _digital(k: Kommune) -> bool:
    return k.zugang in ("karte", "geodaten")


class _Plaene:
    """Welche Schulen und welche ganzen Gemeinden haben einen Plan, und in welchem Eintrag?"""

    def __init__(self, pfade: Pfade, schulen: dict[str, Kandidat]):
        alle = kommunen(pfade)
        je: dict[str, list[Plan]] = defaultdict(list)
        for p in plaene(pfade):
            je[p.kommune].append(p)
        self.mit_plan: set[str] = set()  # Kennungen aus OpenStreetMap
        self.ohne_lage: dict[str, set[str]] = defaultdict(set)  # Gemeinde -> Namen von Grundschulen
        self.eintrag: dict[str, str] = {}  # Gemeinde -> Code
        self.ganz: list[tuple[str, str]] = []  # (Schlüssel, Code): alle Grundschulen darin
        self.unklar: set[str] = set()
        for k in alle.values():
            verortet = {}
            if (lagen := pfade.lagen / f"{k.code}.csv").is_file():
                verortet = {(z["schule"], z["zusatz"]): z["osm"] for z in _zeilen(lagen)}
            for p in je[k.code]:
                for name in p.schulen:
                    if s := schulen.get(verortet.get((name, p.zusatz)) or ""):
                        self.mit_plan.add(s.osm)
                        self.eintrag.setdefault(gemeindeschluessel(s.ars), k.code)
                    elif GRUNDSCHULE.search(name) and not ALLE.match(name) and len(k.ags) == 8:
                        self.ohne_lage[k.ags].add(name)
            if len(k.ags) == 8:
                if je[k.code] or k.zugang != "pruefen":
                    self.eintrag[k.ags] = k.code  # geht vor dem Plan des Landkreises
                else:
                    self.unklar.add(k.ags)
                    self.eintrag.setdefault(k.ags, k.code)
            if _digital(k) or any(ALLE.match(s) for p in je[k.code] for s in p.schulen):
                self.ganz.append((k.ags, k.code))


def _ergebnis(z: dict, protokoll: dict[str, dict], je_webseite: dict[str, set[str]]) -> str:
    """Ergebnis der Suche. Steht die Gemeinde beim Verband („mitgesucht“), zählt dessen Webseite."""
    e = protokoll.get(z["ags"], {}).get("ergebnis", "")
    if e != "mitgesucht":
        return e
    andere = {protokoll[a]["ergebnis"] for a in je_webseite[_host(z["webseite"])] if a in protokoll}
    andere -= {"mitgesucht"}
    return next(iter(sorted(andere - UNLESBAR)), None) or next(iter(andere), "nichts")


def baue(pfade: Pfade | None = None) -> dict:
    pfade = pfade or Pfade()
    liste = _zeilen(pfade.suche / "kommunen.csv")
    protokoll = {z["ags"]: z for z in _zeilen(pfade.suche / "protokoll.csv")}
    je_webseite = defaultdict(set)
    for z in liste:
        je_webseite[_host(z["webseite"])].add(z["ags"])
    schulen = {s.osm: s for s in alle_schulen(pfade)}
    je_gemeinde: dict[str, list[Kandidat]] = defaultdict(list)
    for s in schulen.values():
        je_gemeinde[gemeindeschluessel(s.ars)].append(s)
    bekannt = _Plaene(pfade, schulen)
    verband = {gemeindeschluessel(s.ars): s.ars[:9] for s in schulen.values()}

    gemeinden, summe = [], defaultdict(Counter)
    namen = {z["ags"]: z["name"] for z in liste if len(z["ags"]) != 9}
    codes = {k.ags: k.code for k in kommunen(pfade).values()}
    for z in sorted((z for z in liste if len(z["ags"]) == 8), key=lambda z: z["ags"]):
        ags = z["ags"]
        meine = je_gemeinde[ags]
        grund = [s for s in meine if s.grundschule]
        ganz = next((code for a, code in bekannt.ganz
                     if a in (ags, ags[:5], verband.get(ags))), None)
        eintrag = bekannt.eintrag.get(ags) or ganz
        if ganz:
            mit = len(grund)
        else:
            mit = min(len(grund), sum(s.osm in bekannt.mit_plan for s in grund)
                      + len(bekannt.ohne_lage[ags]))
        unklar = ags in bekannt.unklar and not ganz
        if eintrag and not unklar:
            stufe = "plan"
        elif not meine:
            stufe = "ohne_schule"
        elif unklar or _ergebnis(z, protokoll, je_webseite) in UNLESBAR:
            stufe = "unklar"
        else:
            stufe = "nichts"
        gemeinden.append([
            ags, z["name"], STUFEN.index(stufe), protokoll.get(ags, {}).get("gesucht") or None,
            len(meine), len(grund), mit, (z["webseite"] or None) if stufe != "plan" else None,
            eintrag])
        s = summe[ags[:5]]
        s["mit_schule"] += stufe != "ohne_schule"
        s["mit_plaenen"] += stufe == "plan"
        s["grundschulen"] += len(grund)
        s["mit_plan"] += mit

    land = {nummer: kuerzel for kuerzel, nummer in LAENDER.items()}
    einzige = Counter(z[0][:5] for z in gemeinden)
    kreise = []
    for ags, s in sorted(summe.items()):
        # Kreisfreie Städte sind Kreis und Gemeinde zugleich
        stadt = next(z for z in gemeinden if z[0][:5] == ags) if einzige[ags] == 1 else None
        name = namen.get(ags) or (stadt and stadt[1])
        if not name:
            raise ValueError(f"Kreis {ags} hat keinen Namen")
        kreise.append([ags, name, land[ags[:2]], s["mit_schule"], s["mit_plaenen"],
                       s["grundschulen"], s["mit_plan"], codes.get(ags)])
    return {
        "version": VERSION,
        "stufen": list(STUFEN),
        "gemeinden": {"felder": list(GEMEINDEN), "werte": gemeinden},
        "kreise": {"felder": list(KREISE), "werte": kreise},
    }
