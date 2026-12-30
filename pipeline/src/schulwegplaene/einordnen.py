"""Geprüfte Dateien (`vorpruefung`) in die Planlisten einordnen.

Aus suche/pruefung.json wird je Datei eins davon:

- **neu:** Die Schule hat noch keinen Plan auf der Karte. Es kommt eine Zeile dazu, wo die Gemeinde
  fehlt, auch ein Eintrag in config/kommunen/.
- **neuere Fassung:** Der Plan auf der Karte ist älter. Link und Stand der Zeile werden ersetzt,
  Name und Zusatz bleiben, weil sie in geteilten Links stehen.
- **weiteres Blatt:** dieselbe Webseite, dasselbe Jahr, eine andere Datei, etwa ein Ortsteil.
- **ansehen:** Es ist nicht klar, ob das ein weiteres Blatt oder eine andere Fassung ist. Geändert
  wird nichts, der Bericht nennt die Datei.
- **verworfen:** tot, keine Datei, doppelt oder eine ältere Fassung. Der Link kommt mit Grund nach
  config/verworfen.csv und fällt beim nächsten Mal nicht mehr auf.

Das ist ein Entwurf wie bei `uebernahme`: Den Bericht sieht jemand durch.
"""

from __future__ import annotations

import csv
import re
import urllib.parse
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from schulwegplaene.config import LAENDER, TRENNER, Pfade, kommunen, slug
from schulwegplaene.dokument import _pfad
from schulwegplaene.planliste import schreibe
from schulwegplaene.suche import lies_liste
from schulwegplaene.uebernahme import (
    RAD,
    Fundplan,
    _code_und_name,
    _eintrag,
    _ist_datei,
    _kurz,
    _link,
    _schreibe_eintraege,
    _zusatz,
    name_aus_link,
    setze,
    stand,
)
from schulwegplaene.verorten import aehnlichkeit, alle_schulen, woerter
from schulwegplaene.vorpruefung import Datei, lies, schulen_im

SCHWACH = ("datei", "upload")  # Datum der Datei, der Plan kann älter sein
MONATE = {m: i for i, m in enumerate(
    ("jan", "feb", "mär", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "dez"), 1)}
IM_PLAN = re.compile(
    r"(?:Stand|Ausgabe|Fassung|Erstellt|Datum|Aktualisiert|Schuljahr)(?:\s(?:am|im|Schuljahr))?"
    r"[\s:]*(?:(?P<t>\d{1,2})\s?[./-]\s?(?P<m>\d{1,2})\s?[./-]\s?(?P<j>\d{4}|\d\d)|"
    r"(?:(?P<t2>\d{1,2})\.\s?)?(?P<w>[A-Za-zä]{3,9})\.?\s*(?P<j2>\d{4})|"
    r"(?P<m3>\d{1,2})\s?[./]\s?(?P<j3>\d{4})|(?P<j4>\d{4})(?:\s?[/–-]\s?(?:20)?\d\d)?)", re.I)


@dataclass
class Einordnung:
    neu: list[str] = field(default_factory=list)  # neue Kommunen
    ergaenzt: list[str] = field(default_factory=list)
    ersetzt: list[str] = field(default_factory=list)
    blaetter: list[str] = field(default_factory=list)  # weitere Blätter zu einem Plan der Karte
    ansehen: list[str] = field(default_factory=list)
    verworfen: dict[str, str] = field(default_factory=dict)  # Link -> Grund
    plaene: int = 0


def stand_im_plan(stellen: list[str], heute: date) -> str:
    """Das jüngste Datum hinter „Stand“ und Ähnlichem. „Stand der Kartengrundlage: 2019“ und
    „© Stadt Muster 2019“ zählen nicht, das sieht sich jemand an."""
    raus = []
    for s in stellen:
        if not (m := IM_PLAN.fullmatch(s.strip())):
            continue
        jahr = m["j"] or m["j2"] or m["j3"] or m["j4"]
        wort = (m["w"] or "")[:3].lower().replace("mrz", "mär")
        monat = m["m"] or m["m3"] or MONATE.get(wort)
        if m["w"] and not monat:
            continue
        teile = [int(jahr) + (2000 if len(jahr) == 2 else 0)] + [
            int(x) for x in (monat, monat and (m["t"] or m["t2"])) if x]
        try:
            tag = date(*(teile + [1, 1])[:3])
        except ValueError:
            continue
        if 1995 <= tag.year and tag <= heute:
            raus.append("-".join(f"{t:02}" for t in teile))
    return max(raus, default="")


def datum(d: Datei, heute: date) -> tuple[str, str]:
    """(Stand, Herkunft): im Plan, im Dateinamen, sonst das Datum der Datei."""
    tag, aus = stand(Fundplan(d.url, d.text, 4), heute)
    if im_plan := stand_im_plan(d.stellen, heute):
        return im_plan, "plan"
    if tag and aus not in SCHWACH:
        return tag, aus
    if d.erzeugt and "1995" < d.erzeugt <= heute.isoformat():
        return d.erzeugt, "datei"
    return tag, aus


def _verwirf(pfade: Pfade, neu: dict[str, str]) -> None:
    pfad = pfade.config / "verworfen.csv"
    zeilen = {}
    if pfad.is_file():
        with pfad.open(encoding="utf-8", newline="") as f:
            zeilen = {z["link"]: z["grund"] for z in csv.DictReader(f, delimiter=";")}
    with pfad.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(("link", "grund"))
        w.writerows(sorted((neu | zeilen).items()))


def _bisher(pfade: Pfade, code: str) -> list[dict]:
    """Zeilen der Planliste, mit der Kennung aus OpenStreetMap, die `verorten` gefunden hat."""
    pfad, lage = pfade.config / "plaene" / f"{code}.csv", {}
    if not pfad.is_file():
        return []
    if (lagen := pfade.lagen / f"{code}.csv").is_file():
        with lagen.open(encoding="utf-8", newline="") as f:
            lage = {(z["schule"], z["zusatz"]): z["osm"] for z in csv.DictReader(f, delimiter=";")}
    with pfad.open(encoding="utf-8", newline="") as f:
        zeilen = list(csv.DictReader(f, delimiter=";"))
    for z in zeilen:
        z["_osm"] = {x for s in z["schule"].split(TRENNER)
                     if (x := lage.get((s, z["zusatz"])))} | set(filter(
                         None, (z.get("osm") or "").split(TRENNER)))
    return zeilen


def ordne_ein(pfade: Pfade, heute: date | None = None) -> Einordnung:
    heute = heute or date.today()
    e = Einordnung()
    liste = {z.ags: z for z in lies_liste(pfade)}
    osm = {s.osm: s for s in alle_schulen(pfade)}
    alle = kommunen(pfade)
    je_ags = {k.ags: k for k in alle.values()}
    codes, namen = set(alle), {k.name for k in alle.values()}
    land_zu = {nr: land for land, nr in LAENDER.items()}
    dateien = lies(pfade)
    da = {a for d in dateien if d.karte for a in (d.abdruck, d.textabdruck) if a}
    texte: dict[str, str] = {}

    je: dict[str, list[tuple[str, str, Datei]]] = defaultdict(list)
    for d in dateien:
        if d.karte:
            continue
        if d.ergebnis in ("tot", "keine_datei"):
            e.verworfen[d.url] = "tot"
        elif d.ergebnis == "gut" and d.ags not in liste:
            e.ansehen.append(f"ohne Gemeinde: {d.url}")
        elif d.ergebnis == "gut":
            je[d.ags].append((*datum(d, heute), d))

    for ags, meine in sorted(je.items()):
        ort, k = liste[ags].name, je_ags.get(ags)
        bisher = _bisher(pfade, k.code) if k else []
        zeilen, ersetzt = [], 0
        for tag, aus, d in sorted(meine, key=lambda x: x[0], reverse=True):  # neueste zuerst
            if {d.abdruck, d.textabdruck} & da:
                e.verworfen[d.url] = "doppelt"
                continue
            da |= {a for a in (d.abdruck, d.textabdruck) if a}
            kennungen, schule = _schule(d, osm, ort)
            datei = urllib.parse.unquote_plus(_pfad(d.url)[1].rsplit("/", 1)[-1])
            rad = bool(RAD.search(f"{datei} {d.text}"))
            gleiche = [z for z in bisher + zeilen if _dieselbe(z, kennungen, schule, ort)
                       and rad == bool(RAD.search(f"{z['zusatz']} {_name(z['datei'])}"))]
            if not gleiche:
                zeilen.append(_zeile(d, schule, kennungen, tag, aus, bisher + zeilen))
                continue
            beste = max(z["stand"] for z in gleiche)
            zeile = f"{ort}: {schule} {tag or '–'} ({aus}) {d.url}\n    statt " + "; ".join(
                f"{z['zusatz'] or '–'} {z['stand'] or '–'} ({z['stand_aus']}) {z['datei']}"
                for z in gleiche[:3])
            einer = gleiche[0] if len(gleiche) == 1 and gleiche[0] in bisher else None
            stark = bool(tag) and aus not in SCHWACH
            hier = [z for z in gleiche if _pfad(z["datei"])[0] == _pfad(d.url)[0]]
            if einer and "://" in einer["datei"] and not _ist_datei(einer["datei"]) and hier:
                neuer = True  # bisher nur die Seite, jetzt die Datei darauf
            else:
                neuer = bool(einer and einer["stand"] and tag[:4] > beste[:4]
                             and (stark or einer["stand_aus"] in SCHWACH))
            if neuer:
                einer |= {"stand": tag, "stand_aus": aus, "datei": _link(d.url)}
                ersetzt += 1
                e.ersetzt.append(zeile)
            elif tag and hier and tag[:4] == max(z["stand"][:4] for z in hier):
                zeilen.append(_zeile(d, schule, kennungen, tag, aus, bisher + zeilen))
                e.blaetter.append(zeile)  # gleiche Webseite, gleiches Jahr: ein weiteres Blatt
            elif tag[:4] > beste[:4] and (stark or beste):
                e.ansehen.append(zeile)
            else:  # älter, oder die Schule zeigt den Plan der Kommune noch einmal
                e.verworfen[d.url] = ("ältere Fassung" if tag[:4] < beste[:4]
                                      else "Schule hat schon einen Plan")
        if not zeilen and not ersetzt:
            continue
        if k:
            code = k.code
            if bisher and k.umfang == len(bisher):
                setze(pfade, code, umfang=len(bisher) + len(zeilen))
        else:
            code, ort = _code_und_name(ags, ort, codes, namen, liste)
            codes.add(code)
            namen.add(ort)
        schreibe(pfade.config / "plaene" / f"{code}.csv", bisher + zeilen)
        e.plaene += len(zeilen)
        if k:
            if zeilen:
                e.ergaenzt.append(f"{ort} [{code}]: {_kurz(zeilen)}")
            continue
        land = land_zu[ags[:2]]
        texte[land] = texte.get(land, "") + "\n" + _eintrag(
            code, ags, ort, liste[ags].lage or _mitte(zeilen, osm), heute,
            "Einzelne Dateien im Netz, gefunden über das Verzeichnis von Common Crawl.")
        e.neu.append(f"{ort} [{code}]: {_kurz(zeilen)}")
    _schreibe_eintraege(pfade, texte)
    _verwirf(pfade, e.verworfen)
    return e


def _zeile(d: Datei, schule: str, kennungen: list[str], tag: str, aus: str,
           da: list[dict]) -> dict:
    vergeben = {z["zusatz"] for z in da if z["schule"] == schule}
    zusatz = _zusatz(Fundplan(d.url, d.text, 4), not vergeben, vergeben, schule)
    return {"schule": schule, "zusatz": zusatz, "adresse": "", "stand": tag, "stand_aus": aus,
            "datei": _link(d.url), "osm": TRENNER.join(kennungen), "_osm": set(kennungen)}


def _name(url: str) -> str:
    return urllib.parse.unquote_plus(url.rsplit("/", 1)[-1])


def _mitte(zeilen: list[dict], osm: dict) -> tuple[float, float]:
    punkte = [osm[x] for z in zeilen for x in z["_osm"] if x in osm]
    n = len(punkte) or 1
    return sum(p.lon for p in punkte) / n, sum(p.lat for p in punkte) / n


def _schule(d: Datei, osm: dict, ort: str) -> tuple[list[str], str]:
    """(Kennungen, Name) der Schulen, für die eine Datei gilt."""
    kennungen = [d.osm] if d.osm in osm else [] if d.osm or d.schule else [
        x for x in d.schulen if x in osm]
    if d.schule:
        return kennungen, d.schule
    if len(kennungen) > 1:  # der Text einer Karte nennt oft alle Schulen im Ort
        kennungen = schulen_im(f"{_name(d.url)} {d.text}", "", [osm[x] for x in kennungen], ort)
    if kennungen:
        # „Grundschule“ allein sagt zu wenig
        return kennungen, TRENNER.join(
            n if woerter(n) else f"{n} {ort}" for n in (osm[x].namen[0] for x in kennungen))
    return [], name_aus_link(Fundplan(d.url, d.text, 4), ort)


def _dieselbe(z: dict, kennungen: list[str], schule: str, ort: str) -> bool:
    if z["_osm"] and kennungen:
        return bool(z["_osm"] & set(kennungen))
    return slug(z["schule"]) == slug(schule) or max(
        aehnlichkeit(a, b, ort) for a in z["schule"].split(TRENNER)
        for b in schule.split(TRENNER)) >= 0.8
