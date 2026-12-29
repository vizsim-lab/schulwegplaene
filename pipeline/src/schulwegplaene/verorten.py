"""Schulen verorten: Lage aus OpenStreetMap -> pipeline/lagen/<code>.csv.

Die Kommunen nennen zu ihren Plänen meist nur den Namen der Schule. Alle Schulen aus OpenStreetMap
liegen je Land in pipeline/osm/<LAND>.csv, mit dem Schlüssel ihrer Gemeinde (geholt von
`stammdaten`). `verorte` ordnet sie zu, ohne Netz:

1. feste Zuordnung in der Planliste (Spalte `osm`), wo der Abgleich danebenliegt; „-“ heißt: in
   OpenStreetMap nicht zu finden, keine Lage raten
2. Name: gleiche oder fast gleiche Wörter, ohne „Grundschule“ und Ähnliches (`aehnlichkeit`)
3. Adresse, wo die Kommune eine nennt: dieselbe Straße und Hausnummer an der Schule in OSM

In Kreisen steht vorn in der Adresse die Gemeinde („Weiterstadt“, „Aschheim, Herdweg 16“). Schulen,
die in OpenStreetMap zu einer anderen Gemeinde gehören oder weit weg liegen, zählen dann weniger.

Unsicheres bleibt ohne Lage. Dann steht der nächstbeste Name dabei, damit man ihn von Hand prüfen
kann. Lagen sind Daten von OpenStreetMap (ODbL) und tragen ihre Kennung dort (`osm`).
"""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import cache
from math import cos, hypot, radians
from pathlib import Path

from schulwegplaene.config import LAENDER, Kommune, Pfade, Plan

SPALTEN = ("schule", "zusatz", "lon", "lat", "aus", "guete", "osm", "name_osm")
SPALTEN_OSM = ("ars", "osm", "namen", "lon", "lat", "strasse", "nummer", "grundschule", "ort")
SICHER = 0.75  # ab dieser Ähnlichkeit gilt ein Name als derselbe
ABSTAND = 0.08  # so viel besser als der zweitbeste muss er sein (außer am selben Ort)
SELBER_ORT = 350.0  # Meter: Schulgelände und Gebäude, zwei Schulen auf einem Campus
STANDORTE = 3000.0  # Meter: gleicher Name, zwei Flächen – dieselbe Schule mit zwei Standorten
GEMEINDE = 12_000.0  # Meter: weiter liegt eine Schule kaum von der Mitte ihrer Gemeinde

# Wörter, die nichts über die Schule sagen
FUELL = frozenset("""
    schule grundschule grund volksschule mittelschule hauptschule gemeinschaftsschule gs ggs kgs
    offene gebundene ganztagsschule staatliche staedtische oeffentliche katholische evangelische
    kath ev standort aussenstelle abteilung zweigstelle dependancen dependance hauptstandort
    teilstandort
    der die das des in im an am auf dem den und von zu zur zum bei fuer mit ob stadt
    """.split())
NEBENSTELLE = re.compile(r"(?<!haupt)standort|außenstelle|zweigstelle|dependance", re.I)
ENDUNGEN = ("strasse", "weg", "platz", "allee", "er", "s")
WEITERFUEHREND = re.compile(r"mittelschul|hauptschul|realschul|gesamtschul|oberschul|"
                            r"stadtteilschul|sekundarschul|förder", re.I)
ANDERE = re.compile(r"gymnasi|realschul|berufs|musik|volkshoch|hochschul|fahrschul|abend|kolleg|"
                    r"akademie|sprachschul|tanz|fachschul|fachober|pflege", re.I)


@dataclass(frozen=True)
class Kandidat:
    """Eine Schule in OpenStreetMap."""

    osm: str
    namen: tuple[str, ...]
    lon: float
    lat: float
    strasse: str = ""
    nummer: str = ""
    grundschule: bool = False
    ort: str = ""  # addr:city
    ars: str = ""  # Regionalschlüssel der Gemeinde, in der sie liegt


@dataclass
class Treffer:
    schule: str
    zusatz: str
    kandidat: Kandidat | None = None
    aus: str = ""  # name | adresse | fest – leer: nicht verortet
    guete: float = 0.0
    naechster: str = ""  # ohne Lage: der ähnlichste Name

    def zeile(self) -> dict:
        k = self.kandidat
        return {"schule": self.schule, "zusatz": self.zusatz,
                "lon": f"{k.lon:.6f}" if k else "", "lat": f"{k.lat:.6f}" if k else "",
                "aus": self.aus, "guete": f"{self.guete:.2f}",
                "osm": k.osm if k else "", "name_osm": k.namen[0] if k else self.naechster}


@dataclass
class Ergebnis:
    treffer: list[Treffer] = field(default_factory=list)

    @property
    def offen(self) -> list[Treffer]:
        return [t for t in self.treffer if t.kandidat is None]


# ---- Namen vergleichen ----

def _flach(text: str) -> str:
    t = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("é", "e"), ("è", "e")):
        t = t.replace(a, b)
    return re.sub(r"str(?:\.|(?=[^a-z]|$))", "strasse", t)


def _kerne(name: str) -> list[str]:
    raus = []
    for w in re.findall(r"[a-z0-9]+", _flach(name)):
        kern = re.sub(r"(?:grund|volks|haupt|mittel|gemeinschafts|foerder)?schulen?$", "", w)
        if kern and w not in FUELL and kern not in FUELL:
            raus.append(kern)
    return raus


def woerter(name: str) -> frozenset[str]:
    """Die Wörter, die eine Schule ausmachen: 'Grundschule Am Lindener Markt' -> {lindener, markt},
    'Almenhofschule' -> {almenhof}, 'Schule 5 im Stadtbezirk Mitte' -> {5, stadtbezirk, mitte}."""
    return frozenset(_kerne(name))


def _wort_gleich(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if a.isdigit() or b.isdigit() or min(len(a), len(b)) < 4:
        return 0.0
    kurz, lang = sorted((a, b), key=len)
    if lang.startswith(kurz) and lang[len(kurz):] in ENDUNGEN:
        return 0.9  # Suthwiesen(schule) / Suthwiesenstraße
    r = SequenceMatcher(None, a, b).ratio()
    return r if r >= 0.86 else 0.0


def aehnlichkeit(a: str, b: str, ort: str = "") -> float:
    """0 bis 1: Anteil der gemeinsamen Wörter, lange zählen mehr. Der Name der Kommune (`ort`) zählt
    nicht mit. Stehen auf beiden Seiten Wörter, die der anderen fehlen („Garching West“,
    „Garching Ost“), sind es eher zwei Schulen; fehlen sie nur einer („Schillerschule“,
    „Friedrich-Schiller-Schule“), eher dieselbe."""
    if _flach(a) == _flach(b):
        return 1.0  # auch „Grundschule Vaterstetten“ in Vaterstetten
    la, lb = ([w for w in _kerne(x) if w not in woerter(ort)] for x in (a, b))
    if not la or not lb:
        return 0.0
    if set(la) == set(lb) or "".join(la) == "".join(lb):
        return 1.0
    gemeinsam = 0.0
    rest_a, rest_b = [], set(lb)
    for w in sorted(set(la), key=lambda x: (-len(x), x)):
        beste = max(sorted(rest_b), key=lambda x: _wort_gleich(w, x), default=None)
        if beste is not None and (g := _wort_gleich(w, beste)) > 0:
            gemeinsam += g * (len(w) + len(beste)) / 2
            rest_b.discard(beste)
        else:
            rest_a.append(w)
    dice = 2 * gemeinsam / (sum(map(len, set(la))) + sum(map(len, set(lb))))
    if rest_a and rest_b:
        return dice * 0.85
    kuerzer = lb if rest_a else la
    return max(dice, 0.8 if sum(map(len, set(kuerzer))) >= 5 else 0.0)


def entfernung(a: Kandidat, b: Kandidat) -> float:
    """Meter, für kurze Strecken genau genug."""
    k = cos(radians((a.lat + b.lat) / 2))
    return hypot((a.lon - b.lon) * k, a.lat - b.lat) * 111_320


def _gemeinde(k: Kandidat, gemeinde: str, mitten: dict[str, tuple[float, float]]) -> float:
    """Punkte dafür, ob die Schule in dieser Gemeinde des Kreises liegt."""
    if k.ort:
        a, b = _strasse(k.ort), _strasse(gemeinde)
        if a in b or b in a:
            return 0.1
    if mitte := mitten.get(gemeinde):
        return -0.4 if entfernung(k, Kandidat("", (), *mitte)) > GEMEINDE else 0.0
    return -0.4 if k.ort else 0.0


def adressen(text: str) -> list[tuple[str, str]]:
    """'Taufkirchen, Dorfstraße 24' -> [('dorfstrasse', '24')]; zwei Standorte mit „und“."""
    raus = []
    for teil in re.split(r",| und | / ", text):
        if m := re.fullmatch(r"\s*(\D.*?)\s+(\d+\s*[a-z]?)\s*", teil, re.I):
            raus.append((_strasse(m[1]), m[2].replace(" ", "").lower()))
    return raus


def _strasse(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", _flach(name))


# ---- Zuordnen ----

def _punkte(schule: str, k: Kandidat, ort: str) -> float:
    p = max(aehnlichkeit(schule, n, ort) for n in k.namen)
    # Gleicher Name, andere Schulart: „Erich-Kästner-Gymnasium“ ist nicht die Grundschule
    if ANDERE.search(k.namen[0]) and not ANDERE.search(schule):
        return p - 0.3
    if (re.search("grundschul", schule, re.I) and WEITERFUEHREND.search(k.namen[0])
            and not re.search("grund|volks", k.namen[0], re.I)):
        return p - 0.3
    return p + (0.02 if k.grundschule else 0.0)


def ordne_zu(schule: str, zusatz: str, adresse: str, kandidaten: list[Kandidat],
             fest: str = "", ort: str = "",
             mitten: dict[str, tuple[float, float]] | None = None) -> Treffer:
    """Die Schule in OpenStreetMap, die zu einem Namen (und einer Adresse) gehört. `mitten`: in
    Kreisen Name -> Mitte der Gemeinden, sonst None."""
    if fest == "-":
        return Treffer(schule, zusatz, naechster="nicht in OpenStreetMap")
    if fest:
        k = next((k for k in kandidaten if k.osm == fest), None)
        return Treffer(schule, zusatz, k, "fest" if k else "", 1.0 if k else 0.0,
                       "" if k else f"{fest} nicht gefunden")
    # Ein Zusatz kann ein eigener Standort sein („Grundschule Volkmarode“, „Schapen“)
    if zusatz:
        mit = [k for k in kandidaten if woerter(zusatz) and woerter(zusatz) <= frozenset().union(
            *(woerter(n) for n in k.namen))]
        if len(mit) == 1:
            return Treffer(schule, zusatz, mit[0], "name", 1.0)
        if NEBENSTELLE.search(zusatz):  # nicht einfach zur Hauptstelle stellen
            return Treffer(schule, zusatz, naechster="Nebenstelle ohne eigenen Eintrag")
    stellen = adressen(adresse)
    gemeinde = "" if mitten is None else adresse.split(",")[0].strip()

    def punkte(k: Kandidat) -> float:
        p = _punkte(schule, k, ort)
        if gemeinde:  # „Grundschule Aschheim“ heißt in OpenStreetMap vielleicht nur „Grundschule“
            p = max(p, _punkte(schule, k, gemeinde))
            return p + _gemeinde(k, gemeinde, mitten) if p >= SICHER else p
        return p

    gewertet = sorted(((punkte(k), k) for k in kandidaten), key=lambda x: (-x[0], x[1].osm))
    an_adresse = [(p, k) for p, k in gewertet
                  if (_strasse(k.strasse), k.nummer.replace(" ", "").lower()) in stellen]
    gute = [(p, k) for p, k in gewertet if p >= SICHER]
    if gute:
        p, k = gute[0]
        if passend := [x for x in gute if x in an_adresse]:
            p, k = passend[0]
            return Treffer(schule, zusatz, k, "name", min(p, 1.0))
        zweite = [x for q, x in gute[1:] if p - q < ABSTAND and entfernung(k, x) > SELBER_ORT]
        if not zweite:
            return Treffer(schule, zusatz, k, "name", min(p, 1.0))
        genau = [x for x in [k, *zweite] if _flach(schule) in map(_flach, x.namen)]
        if len(genau) == 1:  # „Pestalozzi-Grundschule“, nicht „Pestalozzischule“
            return Treffer(schule, zusatz, genau[0], "name", min(p, 1.0))
        if all(woerter(x.namen[0]) == woerter(k.namen[0]) and entfernung(k, x) < STANDORTE
               for x in zweite):
            haupt = min([k, *zweite], key=lambda x: (not x.nummer, x.osm.startswith("node"), x.osm))
            return Treffer(schule, zusatz, haupt, "name", 0.9)
        return Treffer(schule, zusatz, guete=p, naechster=f"mehrdeutig: {k.namen[0]} ({k.osm}, "
                       + ", ".join(x.osm for x in zweite[:3]) + ")")
    if an_adresse:
        p, k = an_adresse[0]
        return Treffer(schule, zusatz, k, "adresse", max(p, 0.0))
    if gewertet and gewertet[0][0] > 0.3:
        p, k = gewertet[0]
        return Treffer(schule, zusatz, guete=p, naechster=f"unsicher: {k.namen[0]} ({k.osm})")
    return Treffer(schule, zusatz)


def verorte(plaene: Iterable[Plan], kandidaten: list[Kandidat], ort: str = "",
            mitten: dict[str, tuple[float, float]] | None = None) -> Ergebnis:
    """Je Schule der Planliste ein Treffer; dieselbe Schule (samt Zusatz) nur einmal."""
    e = Ergebnis()
    gesehen = set()
    for p in plaene:
        for schule, fest in zip(p.schulen, p.osm or [""] * len(p.schulen), strict=True):
            if (schule, p.zusatz) in gesehen:
                continue
            gesehen.add((schule, p.zusatz))
            e.treffer.append(ordne_zu(schule, p.zusatz, p.adresse, kandidaten, fest, ort, mitten))
    return e


# ---- Dateien ----

def gemeindeschluessel(ars: str) -> str:
    """Amtlicher Gemeindeschlüssel (8 Ziffern) aus dem Regionalschlüssel (12): ohne den Verband."""
    return ars[:5] + ars[9:]


@cache
def _lies_schulen(pfad: Path) -> tuple[Kandidat, ...]:
    if not pfad.is_file():
        return ()
    with pfad.open(encoding="utf-8", newline="") as f:
        return tuple(Kandidat(z["osm"], tuple(z["namen"].split(" | ")), float(z["lon"]),
                              float(z["lat"]), z["strasse"], z["nummer"], z["grundschule"] == "1",
                              z["ort"], z["ars"]) for z in csv.DictReader(f, delimiter=";"))


def schulen_im_land(pfade: Pfade, land: str) -> tuple[Kandidat, ...]:
    return _lies_schulen(pfade.osm / f"{land}.csv")


def schulen_in(pfade: Pfade, k: Kommune) -> list[Kandidat]:
    """Die Schulen einer Gemeinde (8 Ziffern), eines Kreises (5) oder eines Verbands (9)."""
    alle = schulen_im_land(pfade, k.land)
    if len(k.ags) == 8:
        return [s for s in alle if gemeindeschluessel(s.ars) == k.ags]
    return [s for s in alle if s.ars.startswith(k.ags)]


def alle_schulen(pfade: Pfade) -> Iterable[Kandidat]:
    for land in LAENDER:
        yield from schulen_im_land(pfade, land)


def schreibe(pfade: Pfade, code: str, ergebnis: Ergebnis) -> Path:
    pfad = pfade.lagen / f"{code}.csv"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, SPALTEN, delimiter=";", lineterminator="\n")
        w.writeheader()
        w.writerows(t.zeile() for t in ergebnis.treffer)
    return pfad


def lagen(pfade: Pfade | None = None) -> dict[tuple[str, str, str], tuple[float, float]]:
    """(Code, Schule, Zusatz) -> (Länge, Breite), nur verortete Schulen."""
    raus = {}
    for pfad in sorted((pfade or Pfade()).lagen.glob("*.csv")):
        with pfad.open(encoding="utf-8", newline="") as f:
            for z in csv.DictReader(f, delimiter=";"):
                if z["lon"]:
                    raus[(pfad.stem, z["schule"], z["zusatz"])] = (float(z["lon"]), float(z["lat"]))
    return raus
