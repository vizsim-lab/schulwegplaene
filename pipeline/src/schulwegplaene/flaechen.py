"""Flächen der Gemeinden und Kreise für die Ansicht „Abdeckung“ -> public/data/flaechen.json.

Grenzen aus VG250 (© BKG, dl-de/by-2-0), stark vereinfacht. Die Datei ist TopoJSON: Jede Grenze
steht nur einmal darin, auch wenn sie zwei Nachbarn trennt. Das halbiert die Größe, und beim
Vereinfachen entstehen weder Lücken noch Überlappungen. Die Kreise sind aus denselben Linien
zusammengesetzt.

Die Flächen kennen nur ihren Schlüssel. Namen und Zahlen kommen aus abdeckung.json, denn die Grenzen
ändern sich einmal im Jahr, die Abdeckung mit jedem Plan.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path

import numpy as np
import shapely

from schulwegplaene.config import Pfade
from schulwegplaene.stammdaten import UTM32, VG250, Gebiet, hole_ebenen

GROB = 450.0  # Meter: So groß sind Ecken höchstens, die beim Vereinfachen wegfallen (als Quadrat)
RASTER = 10_000  # Schritte je Grad, rund zehn Meter
QUELLE = "Verwaltungsgebiete © BKG (2026) dl-de/by-2-0, Daten vereinfacht"

Punkt = tuple[int, int]
Linie = tuple[Punkt, ...]


def _grad(xy: np.ndarray) -> np.ndarray:
    return np.column_stack(UTM32.transform(xy[:, 0], xy[:, 1], direction="INVERSE"))


def vereinfache(gemeinden: Iterable[Gebiet], grob: float = GROB) -> dict[str, shapely.Geometry]:
    """Schlüssel -> vereinfachte Fläche in Länge und Breite. Nachbarn behalten dieselbe Grenze."""
    teile = defaultdict(list)
    for g in gemeinden:
        teile[g.schluessel].append(g.flaeche)
    schluessel = sorted(teile)
    grobe = shapely.coverage_simplify([shapely.union_all(teile[s]) for s in schluessel], grob)
    return {s: shapely.transform(f, _grad) for s, f in zip(schluessel, grobe, strict=True)}


def kreise_aus(gemeinden: Mapping[str, shapely.Geometry]) -> dict[str, shapely.Geometry]:
    teile = defaultdict(list)
    for ags, flaeche in gemeinden.items():
        teile[ags[:5]].append(flaeche)
    return {k: shapely.coverage_union_all(v) for k, v in sorted(teile.items())}


# ---- TopoJSON ----

def _ringe(flaeche: shapely.Geometry) -> list[list[Linie]]:
    """Polygone -> Ringe im Raster, ohne den letzten Punkt, der den ersten wiederholt. Was im Raster
    keine Fläche mehr hat, fällt weg."""
    raus = []
    for p in shapely.get_parts(flaeche):
        ringe = []
        for r in (p.exterior, *p.interiors):
            xy = np.rint(shapely.get_coordinates(r) * RASTER).astype(int)
            xy = xy[:-1][np.any(xy[:-1] != xy[1:], axis=1)]
            if len(xy) >= 3:
                ringe.append(tuple(map(tuple, xy.tolist())))
            elif r is p.exterior:
                break
        if ringe:
            raus.append(ringe)
    return raus


class _Linien:
    """Zerlegt Ringe an den Knoten, wo mehr als zwei Grenzen zusammenkommen, und merkt sich jedes
    Stück einmal."""

    def __init__(self, ringe: Iterable[Linie]):
        nachbarn: dict[Punkt, set[Punkt]] = defaultdict(set)
        for r in ringe:
            for a, b in zip(r, r[1:] + r[:1], strict=True):
                nachbarn[a].add(b)
                nachbarn[b].add(a)
        self.knoten = {p for p, n in nachbarn.items() if len(n) != 2}
        self.nummer: dict[Linie, int] = {}

    def _merke(self, linie: Linie) -> int:
        """Nummer der Linie; rückwärts durchlaufen heißt in TopoJSON ~Nummer."""
        if (n := self.nummer.get(linie)) is not None:
            return n
        if (n := self.nummer.get(linie[::-1])) is not None:
            return ~n
        self.nummer[linie] = len(self.nummer)
        return self.nummer[linie]

    def zerlege(self, ring: Linie) -> list[int]:
        schnitte = [i for i, p in enumerate(ring) if p in self.knoten]
        if not schnitte:  # Insel oder Enklave: überall am selben Punkt anfangen
            i = ring.index(min(ring))
            return [self._merke(ring[i:] + ring[:i + 1])]
        ring = ring[schnitte[0]:] + ring[:schnitte[0]]
        schnitte = [i - schnitte[0] for i in schnitte] + [len(ring)]
        ring += ring[:1]
        return [self._merke(ring[a:b + 1]) for a, b in zip(schnitte, schnitte[1:], strict=False)]


def topojson(ebenen: Mapping[str, Mapping[str, shapely.Geometry]]) -> dict:
    """{Ebene: {Schlüssel: Fläche}} -> TopoJSON. Die erste Ebene ist die feinste."""
    ringe = {e: {s: _ringe(f) for s, f in flaechen.items()} for e, flaechen in ebenen.items()}
    linien = _Linien(r for polygone in next(iter(ringe.values())).values()
                     for p in polygone for r in p)
    objekte = {
        e: {"type": "GeometryCollection", "geometries": [
            {"type": "MultiPolygon", "id": s, "arcs": [[linien.zerlege(r) for r in p] for p in ps]}
            for s, ps in flaechen.items() if ps]}
        for e, flaechen in ringe.items()}
    alle = np.array([p for linie in linien.nummer for p in linie])
    links_unten = alle.min(axis=0)
    arcs = []
    for linie in linien.nummer:
        xy = np.array(linie) - links_unten
        arcs.append(np.vstack((xy[:1], np.diff(xy, axis=0))).tolist())
    return {
        "type": "Topology", "quelle": QUELLE,
        "transform": {"scale": [1 / RASTER] * 2, "translate": (links_unten / RASTER).tolist()},
        "objects": objekte, "arcs": arcs}


def hole(pfade: Pfade) -> Path:
    gemeinden = vereinfache(hole_ebenen(VG250)["gem"])
    topo = topojson({"gemeinden": gemeinden, "kreise": kreise_aus(gemeinden)})
    ziel = pfade.karte / "flaechen.json"
    ziel.write_text(json.dumps(topo, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    return ziel
