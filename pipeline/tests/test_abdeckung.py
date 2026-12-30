"""Abdeckung je Gemeinde und Kreis."""

import pytest

from schulwegplaene import abdeckung, config
from schulwegplaene.config import Pfade

EINTRAG = """- code: {code}
  ags: "{ags}"
  name: {name}
  lage: [9.0, 49.0]
  zugang: {zugang}
  recherche: 2026-12-30
  robots: erlaubt
  hinweis: Test
"""
PLAN = "schule;zusatz;adresse;stand;stand_aus;datei\n"
LAGEN = "schule;zusatz;lon;lat;aus;guete;osm;name_osm\n"
DATEIEN = {
    "config/kommunen/BW.yaml": "\n".join(
        EINTRAG.format(code=c, ags=a, name=n, zugang=z) for c, a, n, z in (
            ("ahorn", "08111001", "Ahorn", "einzeln"),
            ("buche", "08111002", "Buche", "pruefen"),
            ("eiche", "08121000", "Eiche", "karte"),
            ("landkreis", "08111", "Landkreis Wald", "einzeln"),
            ("fichte", "08111003", "Fichte", "einzeln"))),
    # Ahorn: eine Schule verortet, eine ohne Lage, eine weiterführende
    "config/plaene/ahorn.csv": PLAN + "Nordschule;;;;;https://a.de/n.pdf\n"
                               "Grundschule Süd;;;;;https://a.de/s.pdf\n"
                               "Gymnasium;;;;;https://a.de/g.pdf\n",
    "lagen/ahorn.csv": LAGEN + "Nordschule;;9.0;49.0;name;1.00;way/1;Nordschule\n",
    "config/plaene/landkreis.csv": PLAN + "Dorfschule;;;;;https://l.de/d.pdf\n",
    "lagen/landkreis.csv": LAGEN + "Dorfschule;;9.1;49.0;name;1.00;way/4;Dorfschule\n",
    "config/plaene/fichte.csv": PLAN + "Alle Schulen;;;;;https://f.de/alle.pdf\n",
    "osm/BW.csv": "ars;osm;namen;lon;lat;strasse;nummer;grundschule;ort\n"
                  "081110001001;way/1;Nordschule;9.0;49.0;;;1;\n"
                  "081110001001;way/2;Südschule;9.0;49.0;;;1;\n"
                  "081110001001;way/3;Weitere;9.0;49.0;;;1;\n"
                  "081110004004;way/4;Dorfschule;9.1;49.0;;;1;\n"
                  "081110002002;way/5;Buchenschule;9.1;49.0;;;1;\n"
                  "081110003003;way/6;Fichtenschule;9.1;49.0;;;1;\n"
                  "081110003003;way/7;Gymnasium;9.1;49.0;;;0;\n"
                  "081110005005;way/8;Leise;9.1;49.0;;;1;\n"
                  "081110006006;way/9;Stumm;9.1;49.0;;;1;\n"
                  "081210000000;way/10;Eichenschule;9.1;49.0;;;1;\n",
    "suche/kommunen.csv": "ags;name;einwohner;lon;lat;webseite\n"
                          "08111;Landkreis Wald;9;9;49;https://l.de/\n"
                          "081115005;Verband;9;9;49;https://verband.de/\n"
                          "08111001;Ahorn;9;9;49;https://a.de/\n"
                          "08111002;Buche;9;9;49;https://b.de/\n"
                          "08111003;Fichte;9;9;49;https://f.de/\n"
                          "08111004;Dorf;9;9;49;https://d.de/\n"
                          "08111005;Leise;9;9;49;http://www.verband.de\n"
                          "08111006;Stumm;9;9;49;https://s.de/\n"
                          "08111007;Weiler;9;9;49;https://w.de/\n"
                          "08121000;Eiche;9;9;49;https://e.de/\n",
    "suche/protokoll.csv": "ags;ergebnis;gesucht\n"
                           "081115005;nichts;2026-12-29\n"
                           "08111005;mitgesucht;2026-12-29\n"
                           "08111006;gesperrt;2026-12-30\n"
                           "08111007;nichts;2026-12-30\n",
}


@pytest.fixture
def daten(tmp_path):
    config._kommunen.cache_clear()
    config._plaene.cache_clear()
    for name, inhalt in DATEIEN.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(inhalt, "utf-8")
    return abdeckung.baue(Pfade(pipeline=tmp_path, repo=tmp_path))


def _objekte(tabelle):
    return {z[1]: dict(zip(tabelle["felder"], z, strict=True)) for z in tabelle["werte"]}


def test_gemeinden(daten):
    g = _objekte(daten["gemeinden"])
    stufen = {name: abdeckung.STUFEN[x["stufe"]] for name, x in g.items()}
    assert stufen == {
        "Ahorn": "plan", "Buche": "unklar",  # Hinweis gefunden, noch zu prüfen
        "Fichte": "plan", "Dorf": "plan",  # der Plan steht beim Landkreis
        "Leise": "nichts",  # steht auf der Webseite des Verbands
        "Stumm": "unklar", "Weiler": "ohne_schule", "Eiche": "plan"}
    # eine verortet, eine ohne Lage; das Gymnasium zählt nicht
    assert (g["Ahorn"]["grundschulen"], g["Ahorn"]["mit_plan"]) == (3, 2)
    assert (g["Fichte"]["schulen"], g["Fichte"]["mit_plan"]) == (2, 1)  # „Alle Schulen“
    assert (g["Dorf"]["kommune"], g["Dorf"]["mit_plan"]) == ("landkreis", 1)
    assert (g["Stumm"]["webseite"], g["Ahorn"]["webseite"]) == ("https://s.de/", None)
    assert g["Leise"]["gesucht"] == "2026-12-29"


def test_kreise(daten):
    k = _objekte(daten["kreise"])
    assert k["Landkreis Wald"] == {
        "ags": "08111", "name": "Landkreis Wald", "land": "BW", "mit_schule": 6, "mit_plaenen": 3,
        "grundschulen": 8, "mit_plan": 4, "kommune": "landkreis"}
    # kreisfreie Stadt: heißt wie ihre Gemeinde, die digitale Karte gilt für alle Schulen
    assert (k["Eiche"]["grundschulen"], k["Eiche"]["mit_plan"]) == (1, 1)
