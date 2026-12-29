"""Stammdaten: alle Gemeinden, Gemeindeverbände, Kreise und Schulen in Deutschland.

- Grenzen und amtliche Schlüssel: VG250 mit dem Gebietsstand vom 1. Januar, Einwohnerzahlen:
  VG250-EW vom 31. Dezember davor (© GeoBasis-DE / BKG, dl-de/by-2-0)
- Schulen: OpenStreetMap, der Auszug für Deutschland vom Spiegel der GWDG (ODbL)
- Webseiten, gebräuchliche Namen und Lage der Kommunen: Wikidata (CC0). Die Lage geht in die
  Sammlung über, und in deren Lizenz, die ODbL, passt der Sitz der Verwaltung vom BKG nicht

`hole` legt jede Schule mit dem Schlüssel der Gemeinde ab, in der sie liegt -> osm/<LAND>.csv, und
schreibt die Liste der Kommunen, die `suchen` abarbeitet -> suche/kommunen.csv. Verorten und Suchen
brauchen danach nur noch diese Dateien.

Abrufe nur über `schulwegplaene.abruf` (robots.txt, Crawl-delay). Den Auszug macht die Geofabrik,
dort ist er für Robots gesperrt; der Spiegel der GWDG gibt ihn frei. Overpass ist ein
Gemeinschaftsdienst für kleine Fragen und bleibt außen vor.
"""

from __future__ import annotations

import csv
import hashlib
import re
import sqlite3
import tempfile
import time
import zipfile
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

import osmium
import shapely
from pyproj import Transformer

from schulwegplaene import abruf, suche
from schulwegplaene.config import LAENDER, Pfade
from schulwegplaene.verorten import (
    SPALTEN_OSM,
    Kandidat,
    alle_schulen,
    gemeindeschluessel,
)

BKG = "https://daten.gdz.bkg.bund.de/produkte/vg/"
VG250 = BKG + "vg250_ebenen_0101/aktuell/vg250_01-01.utm32s.gpkg.ebenen.zip"
VG250_EW = BKG + "vg250-ew_ebenen_1231/aktuell/vg250-ew_12-31.utm32s.gpkg.ebenen.zip"
EBENEN = ("gem", "vwg", "krs")  # Gemeinden, Verwaltungsgemeinschaften, Kreise
OSM = ("https://ftp5.gwdg.de/pub/misc/openstreetmap/download.geofabrik.de/"
       "germany-latest.osm.pbf")  # rund 4,5 GB, daneben die Prüfsumme als .md5
VERSUCHE = 4  # mit 30, 60, 90 Sekunden Pause
UTM32 = Transformer.from_crs("EPSG:4326", "EPSG:25832", always_xy=True)
RAND = 150.0  # Meter: Schulen so knapp jenseits der Grenze nennt der Bericht
ABWEG = 2_000.0  # Meter: Weiter außerhalb ihrer Grenzen liegt keine Kommune, Wikidata irrt manchmal


@dataclass(frozen=True)
class Gebiet:
    ars: str  # Regionalschlüssel: Kreis 5, Gemeindeverband 9, Gemeinde 12 Ziffern
    name: str
    art: str  # „Stadt“, „Verbandsgemeinde“, „Landkreis“ …
    einwohner: int  # 0: nicht bekannt
    flaeche: shapely.Geometry  # UTM 32

    @property
    def schluessel(self) -> str:
        """Wie in der Sammlung: Kreis 5, Gemeinde 8, Verband 9 Ziffern."""
        return gemeindeschluessel(self.ars) if len(self.ars) == 12 else self.ars


# ---- Grenzen ----

def _geometrie(blob: bytes) -> shapely.Geometry:
    """GeoPackage stellt der Geometrie einen Kopf voran; wie lang er ist, steht in den Flags."""
    umriss = (0, 32, 48, 48, 64)[blob[3] >> 1 & 7]
    return shapely.from_wkb(blob[8 + umriss:])


def lies_ebene(gpkg: Path, ebene: str) -> list[Gebiet]:
    """Eine Ebene von VG250: „gem“ (Gemeinden), „vwg“ (Verbände) oder „krs“ (Kreise)."""
    db = sqlite3.connect(gpkg)
    try:
        spalten = {z[1] for z in db.execute(f"PRAGMA table_info(v_vg250_{ebene})")}
        leute = '"Einwohnerzahl_EWZ"' if "Einwohnerzahl_EWZ" in spalten else "0"  # nur VG250-EW
        zeilen = db.execute(  # GF 4: Landfläche; Gewässer haben eigene Zeilen
            'SELECT "Regionalschlüssel_ARS", "GeografischerName_GEN", "Bezeichnung", '
            f"{leute}, geom FROM v_vg250_{ebene} WHERE GF = 4").fetchall()
    finally:
        db.close()
    return [Gebiet(ars, name, art, int(leute or 0), _geometrie(form))
            for ars, name, art, leute, form in zeilen]


def _lade(url: str, ziel: Path) -> Path:
    """Große Datei holen. Reißt die Verbindung ab, noch einmal von vorn."""
    for versuch in range(VERSUCHE):
        try:
            return abruf.lade(url, ziel)
        except abruf.Netzfehler:
            if versuch == VERSUCHE - 1:
                raise
            time.sleep(30 * (versuch + 1))
    raise AssertionError


def _hole_ebenen(url: str) -> dict[str, list[Gebiet]]:
    with tempfile.TemporaryDirectory() as t:
        with zipfile.ZipFile(_lade(url, Path(t) / "vg250.zip")) as z:
            name = next(n for n in z.namelist() if n.lower().endswith(".gpkg"))
            gpkg = Path(z.extract(name, t))
        return {e: lies_ebene(gpkg, e) for e in EBENEN}


def hole_grenzen() -> dict[str, list[Gebiet]]:
    """Gemeinden, Verwaltungsgemeinschaften und Kreise mit Grenzen und Einwohnerzahl. Was sich zum
    1. Januar geändert hat, steht ohne Einwohnerzahl da."""
    leute = {g.ars: g.einwohner for ebene in _hole_ebenen(VG250_EW).values() for g in ebene}
    return {e: [replace(g, einwohner=leute.get(g.ars, 0)) for g in gebiete]
            for e, gebiete in _hole_ebenen(VG250).items()}


def gemeinde_je_punkt(punkte: list[tuple[float, float]], gemeinden: list[Gebiet]
                      ) -> tuple[list[str], dict[int, float]]:
    """Zu jedem Punkt (Länge, Breite) der Regionalschlüssel seiner Gemeinde, sonst leer. Dazu die
    Punkte ohne Gemeinde, die höchstens `RAND` Meter jenseits der Grenze liegen -> Meter."""
    raus = [""] * len(punkte)
    if not punkte:
        return raus, {}
    orte = shapely.points(*UTM32.transform(*zip(*punkte, strict=True)))
    baum = shapely.STRtree([g.flaeche for g in gemeinden])
    for i, j in baum.query(orte, predicate="intersects").T:
        raus[i] = gemeinden[j].ars
    offen = [i for i, ars in enumerate(raus) if not ars]
    if not offen:
        return raus, {}
    paare, meter = baum.query_nearest(orte[offen], max_distance=RAND, all_matches=False,
                                      return_distance=True)
    return raus, {offen[i]: float(m) for i, m in zip(paare[0], meter, strict=True)}


# ---- Schulen ----

NAMEN = ("name", "official_name", "alt_name", "short_name", "loc_name", "old_name")


def lies_schule(osm: str, tags: Mapping[str, str], lon: float, lat: float) -> Kandidat | None:
    namen = tuple(dict.fromkeys(" ".join(n.split()) for t in NAMEN  # manche mit Zeilenumbruch
                                for n in tags.get(t, "").split(";") if n.strip()))
    if not namen:
        return None
    art = f"{tags.get('school:de', '')} {namen[0]}".lower()
    return Kandidat(osm, namen, lon, lat, tags.get("addr:street", ""),
                    tags.get("addr:housenumber", ""),
                    "grundschule" in art or "1" in tags.get("isced:level", "").split(";"),
                    tags.get("addr:city", ""))


def lies_pbf(pbf: Path) -> list[Kandidat]:
    """Alle Schulen mit Namen. Lage von Flächen: Mitte ihres umschließenden Rechtecks. Der Auszug
    wird dreimal gelesen (Schulen, Umrisse, Punkte), so bleibt fast nichts im Speicher."""
    tags: dict[str, dict[str, str]] = {}
    punkte: dict[str, list[int]] = {}  # Schule -> Punkte ihres Umrisses
    wege: dict[str, list[int]] = {}  # Relation -> Wege ihres Umrisses
    filter_ = osmium.filter.TagFilter(("amenity", "school"))
    for o in osmium.FileProcessor(pbf).with_filter(filter_):
        art = {"n": "node", "w": "way", "r": "relation"}[o.type_str()]
        osm = f"{art}/{o.id}"
        tags[osm] = {t.k: t.v for t in o.tags}
        if art == "node":
            punkte[osm] = [o.id]
        elif art == "way":
            punkte[osm] = [n.ref for n in o.nodes]
        else:
            punkte[osm] = [m.ref for m in o.members if m.type == "n"]
            wege[osm] = [m.ref for m in o.members if m.type == "w"]

    umriss: dict[int, list[int]] = {}
    if gesucht := {w for liste in wege.values() for w in liste}:
        for o in osmium.FileProcessor(pbf, osmium.osm.WAY).with_filter(
                osmium.filter.IdFilter(gesucht)):
            umriss[o.id] = [n.ref for n in o.nodes]
    for osm, liste in wege.items():
        punkte[osm] += [n for w in liste for n in umriss.get(w, ())]

    ort: dict[int, tuple[float, float]] = {}
    if gesucht := {n for liste in punkte.values() for n in liste}:
        for o in osmium.FileProcessor(pbf, osmium.osm.NODE).with_filter(
                osmium.filter.IdFilter(gesucht)):
            ort[o.id] = (o.location.lon, o.location.lat)
    raus = []
    for osm, liste in punkte.items():
        # An der Grenze des Auszugs können Punkte fehlen
        if orte := [ort[n] for n in liste if n in ort]:
            lons, lats = zip(*orte, strict=True)
            k = lies_schule(osm, tags[osm], (min(lons) + max(lons)) / 2,
                            (min(lats) + max(lats)) / 2)
            raus += [k] if k else []
    return raus


def hole_schulen() -> list[Kandidat]:
    with tempfile.TemporaryDirectory() as t:
        pbf = _lade(OSM, Path(t) / "deutschland.osm.pbf")
        soll = abruf.hole(f"{OSM}.md5").content.decode().split()[0]
        with pbf.open("rb") as f:
            ist = hashlib.file_digest(f, "md5").hexdigest()
        if ist != soll:
            raise RuntimeError(f"{OSM}: Prüfsumme {ist} statt {soll}, der Spiegel lädt vielleicht "
                               "gerade nach")
        return lies_pbf(pbf)


def schreibe_schulen(pfade: Pfade, land: str, schulen: Iterable[Kandidat]) -> Path:
    pfad = pfade.osm / f"{land}.csv"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(SPALTEN_OSM)
        for s in sorted(schulen, key=lambda s: (s.ars, s.namen[0], s.osm)):
            w.writerow([s.ars, s.osm, " | ".join(s.namen), f"{s.lon:.6f}", f"{s.lat:.6f}",
                        s.strasse, s.nummer, int(s.grundschule), s.ort])
    return pfad


# ---- Alles zusammen ----

def _lage(g: Gebiet, w: suche.Angaben | None) -> tuple[float, float] | None:
    """Die Lage aus Wikidata, wenn sie zu den Grenzen passt."""
    if not (w and w.lage):
        return None
    abstand = g.flaeche.distance(shapely.Point(UTM32.transform(*w.lage)))
    return w.lage if abstand <= ABWEG else None


def kommunen_mit_webseite(grenzen: dict[str, list[Gebiet]]) -> list[suche.Ziel]:
    """Die Liste für die Suche: alle Gemeinden und Landkreise, Verbände nur mit eigener Webseite."""
    wiki = suche.aus_wikidata()
    raus: dict[str, suche.Ziel] = {}
    for g in (*grenzen["gem"], *grenzen["krs"], *grenzen["vwg"]):
        w = wiki.get(g.schluessel)
        if (re.match(r"gemeindefrei|kreisfrei|stadtkreis", g.art, re.I)
                or len(g.ars) == 9 and (g.ars[5] != "5" or not (w and w.webseite))):
            continue
        name = (w and w.name) or (g.name if len(g.ars) == 12 else f"{g.art} {g.name}")
        raus[g.schluessel] = suche.Ziel(
            g.schluessel, name, g.einwohner or (w.einwohner if w else 0), _lage(g, w),
            w.webseite if w else "")
    return sorted(raus.values(), key=lambda z: (-z.einwohner, z.ags))


def hole(pfade: Pfade, melde=print, nur_grenzen: bool = False) -> None:
    """Alles holen und schreiben. Mit `nur_grenzen` bleiben die Schulen, wie sie sind, werden aber
    neu ihrer Gemeinde zugeordnet."""
    grenzen = hole_grenzen()
    melde(", ".join(f"{len(grenzen[e])} {n}" for e, n in (
        ("gem", "Gemeinden"), ("vwg", "Verwaltungsgemeinschaften"), ("krs", "Kreise"))))
    liste = kommunen_mit_webseite(grenzen)
    suche.schreibe_liste(pfade, liste)
    ohne_seite = sum(not z.webseite for z in liste)
    ohne_lage = [z.name for z in liste if not z.lage]
    melde(f"{len(liste)} Kommunen für die Suche, {ohne_seite} ohne Webseite, {len(ohne_lage)} ohne "
          f"Lage{': ' if ohne_lage else ''}{', '.join(ohne_lage)}")
    schulen = list(alle_schulen(pfade)) if nur_grenzen else hole_schulen()
    schluessel, knapp = gemeinde_je_punkt([(s.lon, s.lat) for s in schulen], grenzen["gem"])
    je_land: dict[str, list[Kandidat]] = defaultdict(list)
    zu_land = {nr: land for land, nr in LAENDER.items()}
    for s, ars in zip(schulen, schluessel, strict=True):
        if ars:  # sonst liegt sie jenseits der Grenze, der Auszug reicht etwas darüber hinaus
            je_land[zu_land[ars[:2]]].append(replace(s, ars=ars))
    for land in LAENDER:
        schreibe_schulen(pfade, land, je_land[land])
        melde(f"{land}: {len(je_land[land])} Schulen")
    melde(f"{len(schulen)} Schulen, davon {schluessel.count('')} außerhalb Deutschlands")
    for i, meter in sorted(knapp.items(), key=lambda x: x[1]):
        s = schulen[i]
        melde(f"  knapp außerhalb: {s.namen[0]} ({s.osm}), {meter:.0f} m, {s.lat:.5f} {s.lon:.5f}")
