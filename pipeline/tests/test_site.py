"""Bau der Kartendaten: Aufbau, Orte mit mehreren Plänen, Pläne für mehrere Schulen."""

import json

import pytest

from schulwegplaene import config, site
from schulwegplaene.config import Pfade

YAML = """
- code: musterstadt
  ags: "03101000"
  name: Musterstadt
  lage: [10.5, 52.3]
  zugang: plaene_online
  stand: "2026"
  stand_aus: seite
  recherche: 2026-12-29
  robots: erlaubt
  liste: https://example.org/liste
  basis: https://example.org/p/
  hinweis: Test
- code: kartenstadt
  ags: "03102000"
  name: Kartenstadt
  lage: [10.4, 52.1]
  zugang: karte
  recherche: 2026-12-30
  robots: ungeprueft
  hinweis: >-
    Nur als Karte,
    über zwei Zeilen
"""
CSV = """schule;zusatz;adresse;stand;stand_aus;datei
Nord;;;;;nord.pdf
Nord;Ausschnitt;;2024-07;upload;nord_a.pdf
Süd | West;;Hauptstr. 1;;;sued.pdf
Ost;;;;;
"""
LAGEN = """schule;zusatz;lon;lat;aus;guete;osm;name_osm
Nord;;10.500000;52.310000;name;1.00;way/1;Nord
Nord;Ausschnitt;10.500000;52.310000;name;1.00;way/1;Nord
Süd;;10.510000;52.290000;name;1.00;way/2;Süd
West;;10.480000;52.300000;name;1.00;way/3;West
Ost;;;;;0.40;;unsicher
"""
LEUTE = """ags;name;einwohner;lon;lat;webseite
03101000;Musterstadt;248000;10.5;52.3;https://example.org/
"""


@pytest.fixture
def pfade(tmp_path):
    config._kommunen.cache_clear()
    config._plaene.cache_clear()
    for name, inhalt in (("config/kommunen/NI.yaml", YAML), ("config/plaene/musterstadt.csv", CSV),
                         ("lagen/musterstadt.csv", LAGEN), ("suche/kommunen.csv", LEUTE),
                         ("suche/protokoll.csv", "ags;ergebnis;gesucht\n")):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(inhalt, encoding="utf-8")
    return Pfade(pipeline=tmp_path, repo=tmp_path)


def objekte(tabelle):
    return [dict(zip(tabelle["felder"], w, strict=True)) for w in tabelle["werte"]]


def test_aufbau(pfade):
    index = site.baue(pfade)
    assert (index["version"], index["stand"]) == (site.VERSION, "2026-12-30")
    k = objekte(index["kommunen"])
    assert [x["code"] for x in k] == ["musterstadt", "kartenstadt"]
    assert k[1]["hinweis"] == "Nur als Karte, über zwei Zeilen" and k[1]["liste"] is None
    assert [x["einwohner"] for x in k] == [248000, None]
    p = objekte(index["plaene"])
    assert [(x["stand"], x["stand_aus"], x["direkt"]) for x in p] == [
        ("2026", "seite", 1), ("2024-07", "upload", 1), ("2026", "seite", 1), ("2026", "seite", 0)]
    assert p[2]["schulen"] == ["Süd", "West"] and p[3]["link"] == "https://example.org/liste"


def test_orte(pfade):
    """Zwei Pläne für eine Schule: ein Punkt. Ein Plan für zwei Schulen: zwei Punkte."""
    orte = objekte(site.baue(pfade)["orte"])
    assert [(o["name"], o["plaene"]) for o in orte] == [("Nord", [0, 1]), ("Süd", [2]),
                                                        ("West", [2])]


def test_schreiben_und_pruefen(pfade):
    assert site.veraltet(pfade) == ["index.json", "abdeckung.json"]
    index, abdeckung = site.schreibe(pfade)
    assert json.loads(index.read_text("utf-8")) == site.baue(pfade)
    assert [z[1] for z in json.loads(abdeckung.read_text("utf-8"))["gemeinden"]["werte"]] == [
        "Musterstadt"]
    assert site.veraltet(pfade) == []
    index.write_text(index.read_text("utf-8").replace("2026-12-30", "2026-12-31"), "utf-8")
    assert site.veraltet(pfade) == ["index.json"]


def test_kartendaten_im_repo_sind_aktuell():
    config._kommunen.cache_clear()
    config._plaene.cache_clear()
    assert site.veraltet(Pfade()) == [], "uv run schulwegplaene site"
