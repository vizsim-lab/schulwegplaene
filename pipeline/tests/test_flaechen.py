"""Flächen für die Karte: vereinfacht, ohne Lücken, jede Grenze nur einmal."""

import shapely

from schulwegplaene import flaechen as f
from schulwegplaene.stammdaten import Gebiet

X, Y = 550_000, 5_390_000


def _kasten(x0, y0, x1, y1):
    """Rechteck mit einem kleinen Zacken in der Mitte der rechten Seite."""
    m = (y0 + y1) / 2
    return shapely.Polygon([(X + a, Y + b) for a, b in (
        (x0, y0), (x1, y0), (x1, m - 50), (x1 + 60, m), (x1, m + 50), (x1, y1), (x0, y1))])


LINKS = _kasten(0, 0, 5000, 5000)
RECHTS = shapely.box(X + 4000, Y, X + 10_000, Y + 5000).difference(LINKS)
INSEL = shapely.box(X + 20_000, Y, X + 23_000, Y + 3000)
ENKLAVE = shapely.box(X + 7000, Y + 1000, X + 9000, Y + 3000)
GEBIETE = [
    Gebiet("081110001001", "Links", "Gemeinde", 1, LINKS),
    Gebiet("081110002002", "Rechts", "Gemeinde", 1, RECHTS.difference(ENKLAVE)),
    Gebiet("081120001001", "Enklave", "Gemeinde", 1, ENKLAVE),
    Gebiet("081120001001", "Enklave", "Gemeinde", 1, INSEL),
]


def _entpacke(topo, ebene):
    """TopoJSON zurück in Flächen, wie es die Karte macht."""
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    linien = []
    for arc in topo["arcs"]:
        x = y = 0
        linie = []
        for dx, dy in arc:
            x, y = x + dx, y + dy
            linie.append((x * sx + tx, y * sy + ty))
        linien.append(linie)

    def ring(nummern):
        punkte = []
        for n in nummern:
            linie = linien[n] if n >= 0 else linien[~n][::-1]
            punkte += linie[1 if punkte else 0:]
        assert punkte[0] == punkte[-1]
        return punkte
    return {g["id"]: shapely.MultiPolygon([(ring(p[0]), [ring(r) for r in p[1:]])
                                           for p in g["arcs"]])
            for g in topo["objects"][ebene]["geometries"]}


def test_nachbarn_teilen_sich_die_vereinfachte_grenze():
    gemeinden = f.vereinfache(GEBIETE, 200)
    assert list(gemeinden) == ["08111001", "08111002", "08112001"]
    assert len(shapely.get_coordinates(gemeinden["08111001"])) < 8  # der Zacken ist weg
    assert shapely.coverage_is_valid(list(gemeinden.values()))


def test_topojson_hin_und_zurueck():
    gemeinden = f.vereinfache(GEBIETE, 200)
    topo = f.topojson({"gemeinden": gemeinden, "kreise": f.kreise_aus(gemeinden)})
    zurueck = _entpacke(topo, "gemeinden")
    for ags, flaeche in gemeinden.items():
        assert zurueck[ags].is_valid
        assert zurueck[ags].symmetric_difference(flaeche).area < 0.01 * flaeche.area
    kreise = _entpacke(topo, "kreise")
    assert set(kreise) == {"08111", "08112"}
    assert abs(kreise["08111"].area - zurueck["08111001"].area - zurueck["08111002"].area) < 1e-9
    # links außen, gemeinsame Grenze, rechts außen, Enklave, Insel
    assert len(topo["arcs"]) == 5
