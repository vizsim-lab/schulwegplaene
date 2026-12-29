"""Pfade und Konfiguration der Pipeline.

- `pipeline/config/` – von Hand gepflegt, die einzige Quellenliste (Aufbau: config/README.md):
  `kommunen/<LAND>.yaml` mit einem Eintrag je Kommune oder Kreis, `plaene/<code>.csv` mit den Plänen
  einer Kommune, dazu `robots.yaml`
- `pipeline/osm/<LAND>.csv` – alle Schulen in OpenStreetMap, geholt von `stammdaten`
- `pipeline/lagen/<code>.csv` – Lage der Schulen mit Plan, erzeugt von `verorten`
- `pipeline/suche/` – wo schon gesucht wurde: Liste der Kommunen, Protokoll, Funde (`suchen`)
- `public/data/` – die Kartendaten (im Git; Vite kopiert `public/` unverändert nach `dist/`)

`kommunen()` und `plaene()` lesen streng: Ein Eintrag, der die Regeln verletzt, bricht mit
`Fehler` ab und nennt die Stelle. So kommt nichts Halbes in die Karte.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

import yaml

PIPELINE = Path(__file__).resolve().parents[2]
REPO = PIPELINE.parent

# Land -> die ersten beiden Ziffern des Gemeindeschlüssels
LAENDER = {"BB": "12", "BE": "11", "BW": "08", "BY": "09", "HB": "04", "HE": "06", "HH": "02",
           "MV": "13", "NI": "03", "NW": "05", "RP": "07", "SH": "01", "SL": "10", "SN": "14",
           "ST": "15", "TH": "16"}
ZUGANG = ("plaene_online", "karte", "geodaten", "einzeln", "auf_anfrage", "pruefen")
STAND_AUS = ("plan", "seite", "dateiname", "schuljahr", "meldung", "datei", "upload")
ROBOTS = ("erlaubt", "claude_gesperrt", "pdf_gesperrt", "ganz_gesperrt", "bot_pruefung",
          "nicht_erreichbar", "ungeprueft")
PFLICHT = ("code", "ags", "name", "lage", "zugang", "recherche", "robots", "hinweis")
KANN = ("umfang", "mindestens", "stand", "stand_aus", "pflege", "liste", "basis")
SPALTEN = ("schule", "zusatz", "adresse", "stand", "stand_aus", "datei")
SPALTEN_KANN = ("osm",)
TRENNER = " | "  # mehrere Schulen in einem Plan

CODE = re.compile(r"[a-z][a-z0-9_]*")  # Code einer Kommune, steckt in geteilten Links
STAND = re.compile(r"\d{4}(-\d{2}(-\d{2})?)?")  # JJJJ, JJJJ-MM oder JJJJ-MM-TT
# Links auf eine Datei, auch ohne Endung: So liefern verbreitete Redaktionssysteme sie aus
DATEI = re.compile(r"\.(?:pdf|docx?|jpe?g|png)(?:$|[?#&])|[?&](?:download|wpdmdl)=\d|"
                   r"/dlc\.php\?file=|/loaddocument\.phtml\?|"
                   r"/(?:ceasy/resource|download_file|downloads/datei)/", re.I)
OSM = re.compile(r"(node|way|relation)/\d+|-")  # „-“: nicht in OpenStreetMap


class Fehler(ValueError):
    """Ein Eintrag der Konfiguration verletzt die Regeln (config/README.md)."""


@dataclass(frozen=True)
class Pfade:
    pipeline: Path = PIPELINE
    repo: Path = REPO

    @property
    def config(self) -> Path:
        return self.pipeline / "config"

    @property
    def lagen(self) -> Path:
        return self.pipeline / "lagen"

    @property
    def osm(self) -> Path:
        return self.pipeline / "osm"

    @property
    def suche(self) -> Path:
        return self.pipeline / "suche"

    @property
    def karte(self) -> Path:
        return self.repo / "public" / "data"


@dataclass(frozen=True)
class Kommune:
    code: str
    ags: str
    name: str
    land: str
    lage: tuple[float, float]  # Länge, Breite
    zugang: str
    recherche: str
    robots: str
    hinweis: str
    umfang: int | None = None
    mindestens: bool = False
    stand: str | None = None  # Vorgabe für alle Pläne ohne eigenen Stand
    stand_aus: str | None = None
    pflege: str | None = None
    liste: str | None = None
    basis: str | None = None


@dataclass(frozen=True)
class Plan:
    kommune: str  # Code
    schulen: tuple[str, ...]
    zusatz: str
    adresse: str
    stand: str | None
    stand_aus: str | None
    link: str
    direkt: bool  # führt der Link zum Plan selbst (sonst: zur Liste oder zur Seite der Schule)
    osm: tuple[str, ...] = ()  # je Schule eine feste Zuordnung oder "" (config/README.md)

    @property
    def id(self) -> str:
        return f"{self.kommune}:{slug(f'{self.schulen[0]} {self.zusatz}')}"


def slug(text: str) -> str:
    """'Grundschule Hägewiesen' -> 'grundschule-haegewiesen'"""
    t = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("é", "e")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def pruefe_stand(stand: str | None, stand_aus: str | None, wo: str,
                 heute: date | None = None) -> None:
    """Ein Datum braucht eine Herkunft, liegt nicht in der Zukunft und ist ein echtes Datum."""
    if stand is None:
        return
    if not STAND.fullmatch(stand):
        raise Fehler(f"{wo}: stand {stand!r} – erwartet JJJJ, JJJJ-MM oder JJJJ-MM-TT")
    if stand_aus not in STAND_AUS:
        raise Fehler(f"{wo}: stand {stand} ohne Herkunft (stand_aus: {', '.join(STAND_AUS)})")
    teile = [int(x) for x in stand.split("-")]
    try:
        tag = date(*(teile + [1, 1])[:3])
    except ValueError as e:
        raise Fehler(f"{wo}: stand {stand} ist kein Datum") from e
    if not 1980 <= tag.year or tag > (heute or date.today()):
        raise Fehler(f"{wo}: stand {stand} liegt zu früh oder in der Zukunft")


def _https(url: str, wo: str, auch_http: bool = False) -> str:
    """Manche Schulen haben ihre Webseite nur ohne Verschlüsselung (`auch_http`)."""
    if not re.fullmatch(rf"http{'s?' if auch_http else 's'}://[^\s|]+", url):
        raise Fehler(f"{wo}: {url!r} ist kein https-Link")
    return url


def _kommune(roh: dict, land: str, wo: str) -> Kommune:
    if unbekannt := set(roh) - set(PFLICHT) - set(KANN):
        raise Fehler(f"{wo}: unbekannte Felder {sorted(unbekannt)}")
    if fehlt := [f for f in PFLICHT if not roh.get(f)]:
        raise Fehler(f"{wo}: es fehlt {', '.join(fehlt)}")
    wo = f"{wo} ({roh['code']})"
    if not CODE.fullmatch(roh["code"]):
        raise Fehler(f"{wo}: Code – nur Kleinbuchstaben, Ziffern, _")
    if not re.fullmatch(r"\d{5}|\d{8,9}", str(roh["ags"])) or roh["ags"][:2] != LAENDER[land]:
        raise Fehler(f"{wo}: ags {roh['ags']!r} – 5, 8 oder 9 Ziffern in Anführungszeichen, "
                     f"in {land}.yaml mit {LAENDER[land]} am Anfang")
    lon, lat = roh["lage"]
    if not (5.8 < lon < 15.1 and 47.2 < lat < 55.1):
        raise Fehler(f"{wo}: lage {roh['lage']} liegt nicht in Deutschland ([Länge, Breite])")
    for feld, erlaubt in (("zugang", ZUGANG), ("robots", ROBOTS)):
        if roh[feld] not in erlaubt:
            raise Fehler(f"{wo}: {feld} {roh[feld]!r} – erlaubt: {', '.join(erlaubt)}")
    stand = None if roh.get("stand") is None else str(roh["stand"])
    pruefe_stand(stand, roh.get("stand_aus"), wo)
    for feld in ("liste", "basis"):
        if roh.get(feld):
            _https(roh[feld], f"{wo}, {feld}")
    return Kommune(**roh | {"land": land, "lage": (lon, lat), "stand": stand,
                            "recherche": str(roh["recherche"]),
                            "hinweis": " ".join(roh["hinweis"].split())})


@cache
def _kommunen(ordner: Path) -> dict[str, Kommune]:
    alle: dict[str, Kommune] = {}
    schluessel: dict[str, str] = {}
    for pfad in sorted(ordner.glob("*")):
        if pfad.suffix != ".yaml" or pfad.stem not in LAENDER:
            raise Fehler(f"{pfad}: erwartet <LAND>.yaml mit dem Kürzel des Landes")
        for i, roh in enumerate(yaml.safe_load(pfad.read_text("utf-8")) or [], 1):
            k = _kommune(roh, pfad.stem, f"{pfad.name}, Eintrag {i}")
            if k.code in alle or k.ags in schluessel:
                raise Fehler(f"{pfad.name}: {k.code} ({k.ags}) gibt es schon")
            alle[k.code] = k
            schluessel[k.ags] = k.code
    return alle


def kommunen(pfade: Pfade | None = None) -> dict[str, Kommune]:
    """Code -> Kommune, nach Land und in der Reihenfolge der Dateien."""
    return dict(_kommunen((pfade or Pfade()).config / "kommunen"))


def _plan(z: dict, k: Kommune, wo: str) -> Plan:
    schulen = tuple(s.strip() for s in z["schule"].split(TRENNER.strip()))
    if not all(schulen):
        raise Fehler(f"{wo}: Name der Schule fehlt")
    # Ohne eigenen Stand gilt die Vorgabe der Kommune, ohne eigene Herkunft auch deren Herkunft
    stand = z["stand"] or k.stand or None
    stand_aus = (z["stand_aus"] or k.stand_aus) if stand else None
    if z["stand_aus"] and not z["stand"]:
        raise Fehler(f"{wo}: stand_aus ohne stand")
    pruefe_stand(stand, stand_aus, wo)
    datei = z["datei"]
    if not datei and not k.liste:
        raise Fehler(f"{wo}: weder Datei noch Liste der Kommune")
    if datei and not datei.startswith("http") and not k.basis:
        raise Fehler(f"{wo}: Datei {datei!r} braucht `basis` in der Konfiguration der Kommune")
    ganz = datei.startswith("http")
    link = datei if ganz else k.basis + datei if datei else k.liste
    osm = tuple(s.strip() for s in z.get("osm", "").split(TRENNER.strip())) if z.get("osm") else ()
    if osm and (len(osm) != len(schulen) or not all(OSM.fullmatch(o) for o in osm if o)):
        raise Fehler(f"{wo}: osm {z['osm']!r} – je Schule node/…, way/…, relation/…, - oder leer")
    return Plan(k.code, schulen, z["zusatz"], z["adresse"], stand, stand_aus,
                _https(link, wo, auch_http=True),
                bool(datei) and (not ganz or bool(DATEI.search(datei))), osm)


@cache
def _plaene(ordner: Path, kommunen_: tuple[Kommune, ...]) -> tuple[Plan, ...]:
    je = {k.code: k for k in kommunen_}
    if fremd := sorted(p.name for p in ordner.glob("*") if p.stem not in je or p.suffix != ".csv"):
        raise Fehler(f"{ordner}: {fremd} gehört zu keiner Kommune")
    alle: list[Plan] = []
    ids: set[str] = set()
    for code, k in je.items():
        pfad = ordner / f"{code}.csv"
        if not pfad.is_file():
            continue
        with pfad.open(encoding="utf-8", newline="") as f:
            leser = csv.DictReader(f, delimiter=";", strict=True)
            kopf = tuple(leser.fieldnames or ())
            if kopf[:len(SPALTEN)] != SPALTEN or set(kopf[len(SPALTEN):]) - set(SPALTEN_KANN):
                raise Fehler(f"{pfad.name}: Spalten {kopf}, erwartet {SPALTEN} "
                             f"und dahinter höchstens {SPALTEN_KANN}")
            for nr, z in enumerate(leser, 2):
                wo = f"{pfad.name}, Zeile {nr}"
                if None in z or None in z.values():
                    raise Fehler(f"{wo}: Zahl der Spalten stimmt nicht")
                p = _plan({s: v.strip() for s, v in z.items()}, k, wo)
                if p.id in ids:
                    raise Fehler(f"{wo}: {p.id} gibt es schon (Schule samt Zusatz muss "
                                 "eindeutig sein)")
                ids.add(p.id)
                alle.append(p)
    return tuple(alle)


def plaene(pfade: Pfade | None = None) -> list[Plan]:
    """Alle einzeln erfassten Pläne, je Kommune in der Reihenfolge ihrer Datei."""
    pfade = pfade or Pfade()
    return list(_plaene(pfade.config / "plaene", tuple(kommunen(pfade).values())))


def konfiguration(pfade: Pfade | None = None) -> dict:
    """Übrige Konfiguration: `robots` (Ausnahmen von robots.txt, siehe schulwegplaene.abruf)."""
    pfad = (pfade or Pfade()).config / "robots.yaml"
    return {"robots": (yaml.safe_load(pfad.read_text("utf-8")) if pfad.is_file() else None) or []}
