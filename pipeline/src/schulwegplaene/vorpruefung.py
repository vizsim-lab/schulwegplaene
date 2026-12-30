"""Plandateien öffnen, bevor sie jemand durchsieht -> pipeline/suche/pruefung.json.

`spuren` und `schulen` liefern Adressen, von denen viele nicht taugen: gelöschte Dateien, zweimal
dieselbe Datei, alte Fassungen. Das kann der Rechner selbst nachsehen. Je Datei hält `pruefe` fest:

- `ergebnis`: `gut`, `tot`, `keine_datei` oder `offen` (keine Antwort, gesperrt), wie bei `links`
- `abdruck`: Prüfsumme der Datei, `textabdruck`: Prüfsumme des Textes. Zwei Dateien mit demselben
  Abdruck sind derselbe Plan
- `seiten`, `textlaenge`, `erzeugt`, `stellen`: wie in `daten`
- `schulen`: welche Schulen der Gemeinde aus OpenStreetMap im Dateinamen stehen oder, wenn dort
  keine steht, im Text

Damit Dubletten auffallen, kommen auch die Pläne dran, die aus derselben Gemeinde schon auf der
Karte sind (`karte`). Was einmal geprüft ist, bleibt beim nächsten Lauf stehen.

Die Dateien selbst werden nicht aufgehoben. Geholt wird nur, was robots.txt erlaubt, auch den
Kennungen von Claude.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import urllib.parse
from collections import defaultdict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field

import pypdfium2

from schulwegplaene import abruf, daten
from schulwegplaene.config import Pfade, kommunen, plaene
from schulwegplaene.dokument import _pfad
from schulwegplaene.links import BILDER
from schulwegplaene.schulseiten import ANDERE, KEINE_SCHULSEITE, lies_funde, lies_gemeinden
from schulwegplaene.suche import PLAN, SCHULHOST, Besuch, Ende, lies_liste
from schulwegplaene.uebernahme import (
    KEIN_PLAN,
    VORSCHAU,
    _ist_datei,
    gleich,
    lies_verworfen,
    plaene_der_schule,
)
from schulwegplaene.verorten import Kandidat, _flach, alle_schulen, gemeindeschluessel, woerter

ENDUNG = re.compile(r"\.(?:pdf|jpe?g|png)$", re.I)
# Auf der Webseite einer Schule ist das ihr Schulwegplan, auf der einer Kommune etwas anderes
WEGEPLAN = re.compile(r"(?:rad|geh|fu(?:ss|ß)|[\W_]|^)[-_ ]?wege?[-_ ]?(?:pl(?:a|ae|ä)n|karte)|"
                      r"schulroute|sicher\w*[-_ ]+(?:zur|in[-_ ]+die)[-_ ]+schule", re.I)
MIN_TEXT = 200  # Zeichen: Kürzere Texte gleichen sich auch bei verschiedenen Plänen
ZUGLEICH = 24
HOECHSTDAUER = 1200.0  # Sekunden je Webseite: Was danach fehlt, bleibt offen bis zum nächsten Lauf


@dataclass
class Datei:
    """Eine Datei, die ein Plan sein könnte, oder (`karte`) schon einer auf der Karte ist."""

    url: str
    ags: str = ""  # Gemeinde, der sie gehört
    osm: str = ""  # Schule, auf deren Webseite sie liegt
    schule: str = ""  # deren Name, wenn die Karte ihn kennt
    text: str = ""  # Text am Link
    karte: str = ""  # Kennung des Plans auf der Karte
    ergebnis: str = ""
    grund: str = ""
    abdruck: str = ""
    textabdruck: str = ""
    seiten: int = 0
    textlaenge: int = 0
    erzeugt: str = ""
    stellen: list[str] = field(default_factory=list)
    schulen: list[str] = field(default_factory=list)


def _lies_csv(pfad) -> list[dict]:
    if not pfad.is_file():
        return []
    with pfad.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def lies(pfade: Pfade) -> list[Datei]:
    pfad = pfade.suche / "pruefung.json"
    return [Datei(**z) for z in json.loads(pfad.read_text("utf-8"))] if pfad.is_file() else []


def schreibe(pfade: Pfade, dateien: Iterable[Datei]) -> None:
    pfade.suche.mkdir(parents=True, exist_ok=True)
    (pfade.suche / "pruefung.json").write_text(json.dumps(
        [asdict(d) for d in sorted(dateien, key=lambda d: d.url)], ensure_ascii=False, indent=1)
        + "\n", "utf-8")


# ---- Was ist dran? ----

def besitzer(pfade: Pfade) -> dict[str, tuple[str, str, str]]:
    """Host einer Schule -> (Gemeinde, Name, OSM), wo die Karte schon Pläne von dort zeigt oder
    config/webseiten.csv es sagt. Ohne Gemeinde: Von dort kommt nichts für die Karte."""
    kommunal = {_pfad(z.webseite)[0] for z in lies_liste(pfade) if z.webseite}
    alle = kommunen(pfade)
    je: dict[str, set[tuple[str, str, str]]] = defaultdict(set)
    for p in plaene(pfade):
        host = _pfad(p.link)[0]
        if len(alle[p.kommune].ags) == 8 and host not in kommunal:
            je[host].add((alle[p.kommune].ags, p.schulen[0], (p.osm or ("",))[0]))
    return {h: next(iter(w)) for h, w in je.items() if len({x[:2] for x in w}) == 1} | {
        z["host"]: (z["ags"], z["schule"], "")
        for z in _lies_csv(pfade.config / "webseiten.csv")}


def kandidaten(pfade: Pfade) -> list[Datei]:
    """Dateien aus `spuren` und von den Webseiten der Schulen, die weder auf der Karte stehen noch
    verworfen sind."""
    schon = {gleich(p.link) for p in plaene(pfade)} | lies_verworfen(pfade)
    schon |= {urllib.parse.unquote(u) for u in schon}
    karte, gemeinde = besitzer(pfade), lies_gemeinden(pfade)
    kommunal = {_pfad(z.webseite)[0]: z.ags for z in reversed(lies_liste(pfade)) if z.webseite}
    ags_von = {s.osm: gemeindeschluessel(s.ars) for s in alle_schulen(pfade)}
    raus: dict[str, Datei] = {}

    def merke(d: Datei) -> None:
        schluessel = urllib.parse.unquote(gleich(d.url))
        if schluessel in schon or VORSCHAU.search(d.url):
            return
        host = _pfad(d.url)[0]
        if host in kommunal:
            d.ags, d.osm = kommunal[host], ""
        elif host in karte:
            d.ags, d.schule, d.osm = karte[host]
            if not d.ags:
                return
        d.ags = d.ags or ags_von.get(d.osm, "") or gemeinde.get(
            d.osm, gemeinde.get(f"web/{host}", ("",)))[0]
        alt = raus.setdefault(schluessel, d)
        alt.text = alt.text or d.text

    for f in lies_funde(pfade):
        for p in plaene_der_schule(f):
            if _ist_datei(p.url):
                merke(Datei(p.url, osm=f["osm"], text=p.text))
    # zuletzt gesehene zuerst: Von derselben Adresse gibt es oft mehrere Schreibweisen
    for z in sorted(_lies_csv(pfade.suche / "spuren" / "adressen.csv"),
                    key=lambda z: z["lauf"], reverse=True):
        weg = urllib.parse.unquote(urllib.parse.urlsplit(z["url"]).path)
        name = weg.rsplit("/", 1)[-1]
        von_kommune = z["wem"].isdigit()
        schulisch = z["wem"] or SCHULHOST.search(z["host"])
        if (ENDUNG.search(name) and not KEIN_PLAN.search(name)
                and (PLAN.search(weg) or (schulisch and not von_kommune and WEGEPLAN.search(name)))
                and (von_kommune or not (ANDERE.search(z["host"])
                                      or KEINE_SCHULSEITE.search(z["host"])))):
            merke(Datei(z["url"], **{"ags" if von_kommune else "osm": z["wem"]}))
    return list(raus.values())


def auf_der_karte(pfade: Pfade, gemeinden: set[str]) -> list[Datei]:
    """Pläne aus diesen Gemeinden, die schon da sind: An ihnen fallen Dubletten auf. Manche hat der
    Landkreis oder ein Verband darin veröffentlicht."""
    alle = kommunen(pfade)
    kreise = {a[:5] for a in gemeinden}
    dabei = {c for c, k in alle.items()
             if k.ags in gemeinden or len(k.ags) in (5, 9) and k.ags[:5] in kreise}
    return [Datei(p.link, ags=alle[p.kommune].ags, osm=(p.osm or ("",))[0], schule=p.schulen[0],
                  karte=p.id) for p in plaene(pfade)
            if p.direkt and p.kommune in dabei and _ist_datei(p.link)]


# ---- Öffnen ----

def _abdruck(inhalt: bytes) -> str:
    return hashlib.sha256(inhalt).hexdigest()[:20]


def schulen_im(name: str, text: str, schulen: Iterable[Kandidat], ort: str) -> list[str]:
    """Kennungen der Schulen, die im Dateinamen stehen, sonst die im Text. Dort zählt nur, was
    neben „Schule“ steht: „Rathaus“ ist auf jeder Karte, eine Schule am Rathaus nicht."""
    getrennt = re.sub(r"([a-zäöüß])([A-ZÄÖÜ])", r"\1 \2", re.sub(r"\.\w+$", "", name))
    im_namen, flach = woerter(name) | woerter(getrennt), " ".join(_flach(text).split())
    im_text = woerter(text)
    aus_namen, aus_text = [], []
    for s in schulen:
        for n in s.namen:
            w = woerter(n) - woerter(ort)
            if not w or max(map(len, w)) < 4:
                continue
            lang = re.escape(max(w, key=len))
            neben = rf"\b{lang}(?:[- ]\w+)?[- ]?\w*schule|schule[- ](?:\w+[- ]){{0,2}}{lang}"
            if w <= im_namen:
                aus_namen.append(s.osm)
            elif w <= im_text and re.search(neben, flach):
                aus_text.append(s.osm)
            else:
                continue
            break
    return aus_namen or aus_text


def _oeffne(d: Datei, besuch: Besuch, schulen: list[Kandidat], ort: str) -> None:
    try:
        r = besuch.hole(d.url, timeout=60, status_pruefen=False)
    except (Ende, abruf.Gesperrt, abruf.Netzfehler, OSError, ValueError) as e:
        d.ergebnis, d.grund = "offen", f"{type(e).__name__}: {e}"[:120]
        return
    if r.status_code >= 400:
        d.ergebnis = "tot" if r.status_code in (404, 410) else "offen"
        d.grund = f"Status {r.status_code}"
        return
    roh, text = r.content, ""
    if b"%PDF" in roh[:1024]:
        try:
            text, d.erzeugt, d.seiten = daten.oeffne_pdf(roh)
        except (pypdfium2.PdfiumError, ValueError, RuntimeError) as e:
            d.ergebnis, d.grund = "offen", f"kein lesbares PDF: {e}"[:120]
            return
    elif not roh.startswith(BILDER):
        d.ergebnis, d.grund = "keine_datei", r.headers.get("Content-Type", "")[:40]
        return
    flach = re.sub(r"\s+", "", text)
    d.ergebnis, d.abdruck, d.textlaenge = "gut", _abdruck(roh), len(flach)
    d.textabdruck = _abdruck(flach.encode()) if len(flach) >= MIN_TEXT else ""
    d.stellen = daten.stellen(text)
    name = urllib.parse.unquote_plus(urllib.parse.urlsplit(d.url).path.rsplit("/", 1)[-1])
    d.schulen = schulen_im(f"{name} {d.text}", text, schulen, ort)


def pruefe(pfade: Pfade, dateien: Iterable[Datei], melde=print) -> list[Datei]:
    """Je Webseite nacheinander, mehrere Webseiten zugleich."""
    abruf.auch_fuer(abruf.KENNUNGEN_CLAUDE)
    ort = {z.ags: z.name for z in lies_liste(pfade)}
    schulen: dict[str, list[Kandidat]] = defaultdict(list)
    for s in alle_schulen(pfade):
        schulen[gemeindeschluessel(s.ars)].append(s)
    je: dict[str, list[Datei]] = defaultdict(list)
    for d in dateien:
        je[_pfad(d.url)[0]].append(d)

    def eine(paar: tuple[str, list[Datei]]) -> list[Datei]:
        host, meine = paar
        besuch = Besuch(hoechstens=len(meine), geduldig=True, dauer=HOECHSTDAUER)
        for d in meine:
            _oeffne(d, besuch, schulen[d.ags], ort.get(d.ags, ""))
        melde(f"{host}: {len(meine)} Dateien, {sum(d.ergebnis == 'gut' for d in meine)} gut")
        return meine

    with ThreadPoolExecutor(ZUGLEICH) as pool:
        return [d for meine in pool.map(eine, sorted(je.items(), key=lambda x: -len(x[1])))
                for d in meine]


def laufe(pfade: Pfade, melde=print) -> list[Datei]:
    """Alles prüfen, was noch nicht geprüft ist oder beim letzten Mal nicht antwortete."""
    fertig = {gleich(d.url): d for d in lies(pfade) if d.ergebnis != "offen"}
    neu = kandidaten(pfade)
    dran = neu + auf_der_karte(pfade, {d.ags for d in neu if d.ags})
    offen = [d for d in dran if gleich(d.url) not in fertig]
    melde(f"{len(neu)} Dateien, dazu {len(dran) - len(neu)} Pläne der Karte zum Vergleich; "
          f"{len(offen)} noch nicht geprüft")
    geprueft = {gleich(d.url): d for d in pruefe(pfade, offen, melde)}
    raus = []
    for d in dran:
        g = geprueft.get(gleich(d.url)) or fertig[gleich(d.url)]
        # Wem die Datei gehört, kann sich seit der Prüfung geklärt haben
        g.ags, g.osm, g.schule, g.karte = d.ags or g.ags, d.osm or g.osm, d.schule, d.karte
        raus.append(g)
    return raus
