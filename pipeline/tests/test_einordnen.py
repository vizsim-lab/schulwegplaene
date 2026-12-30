"""Geprüfte Dateien einordnen: neu, neuere Fassung, doppelt, tot."""

import csv
from datetime import date

import pytest

from schulwegplaene import einordnen, vorpruefung
from schulwegplaene.config import Pfade
from schulwegplaene.vorpruefung import Datei

HEUTE = date(2026, 12, 30)
A = "https://muster.example/"
KOMMUNE = """- code: muster
  ags: "08111000"
  name: Muster
  lage: [9.0000, 48.0000]
  zugang: einzeln
  umfang: 1
  recherche: 2026-12-01
  robots: erlaubt
  hinweis: >-
    Auf der Webseite.
"""


@pytest.mark.parametrize(("stellen", "tag"), [
    (["Stand: Mai 2026"], "2026-05"), (["Stand 12.03.24"], "2024-03-12"),
    (["Stand: 05/2026", "© Stadt Muster 2019"], "2026-05"), (["Schuljahr 2025/26"], "2025"),
    (["Stand der Kartengrundlage: 2019"], ""), (["© 2019"], ""), (["Stand: Januar 2099"], ""),
])
def test_stand_im_plan(stellen, tag):
    assert einordnen.stand_im_plan(stellen, HEUTE) == tag


@pytest.fixture
def pfade(tmp_path):
    p = Pfade(pipeline=tmp_path)
    (p.config / "kommunen").mkdir(parents=True)
    (p.config / "plaene").mkdir()
    p.osm.mkdir(exist_ok=True)
    p.suche.mkdir()
    (p.config / "kommunen" / "BW.yaml").write_text(KOMMUNE, "utf-8")
    (p.config / "plaene" / "muster.csv").write_text(
        "schule;zusatz;adresse;stand;stand_aus;datei\n"
        f"Nordschule;;;2019;dateiname;{A}Schulwegplan_Nordschule_2019.pdf\n", "utf-8")
    (p.suche / "kommunen.csv").write_text(
        "ags;name;einwohner;lon;lat;webseite\n08111000;Muster;9000;9.0;48.0;https://muster.example\n"
        "08112000;Neudorf;900;9.1;48.1;https://neudorf.example\n", "utf-8")
    return p


def gut(url, abdruck, **wie):
    return Datei(**({"url": url, "ags": "08111000", "ergebnis": "gut", "abdruck": abdruck} | wie))


def test_ordne_ein(pfade):
    vorpruefung.schreibe(pfade, [
        gut(A + "Schulwegplan_Nordschule_2019.pdf", "alt", karte="muster:nordschule"),
        gut(A + "Schulwegplan_Nordschule_2025.pdf", "neu"),
        gut(A + "kopie/Schulwegplan_Nordschule_2025.pdf", "neu"),
        gut(A + "Schulwegplan_Nordschule_2012.pdf", "uralt"),
        gut(A + "Schulwegplan_Suedschule_2020.pdf", "sued"),
        Datei(A + "weg.pdf", ags="08111000", ergebnis="tot"),
        Datei(A + "stumm.pdf", ags="08111000", ergebnis="offen"),
        gut("https://neudorf.example/Schulwegplan.pdf", "dorf", ags="08112000",
            stellen=["Stand: Mai 2024"])])
    e = einordnen.ordne_ein(pfade, HEUTE)
    assert len(e.ersetzt) == len(e.neu) == len(e.ergaenzt) == 1 and e.plaene == 2 and not e.ansehen
    with (pfade.config / "plaene" / "muster.csv").open(encoding="utf-8") as f:
        zeilen = [(z["schule"], z["stand"], z["datei"][len(A):]) for z in csv.DictReader(
            f, delimiter=";")]
    assert zeilen[0] == ("Nordschule", "2025", "Schulwegplan_Nordschule_2025.pdf")
    assert zeilen[1][1:] == ("2020", "Schulwegplan_Suedschule_2020.pdf")
    with (pfade.config / "plaene" / "neudorf.csv").open(encoding="utf-8") as f:
        assert [(z["stand"], z["stand_aus"]) for z in csv.DictReader(f, delimiter=";")] == [
            ("2024-05", "plan")]
    assert "umfang: 2" in (pfade.config / "kommunen" / "BW.yaml").read_text("utf-8")
    with (pfade.config / "verworfen.csv").open(encoding="utf-8") as f:
        weg = {z["link"][len(A):]: z["grund"] for z in csv.DictReader(f, delimiter=";")}
    assert weg == {"weg.pdf": "tot", "kopie/Schulwegplan_Nordschule_2025.pdf": "doppelt",
                   "Schulwegplan_Nordschule_2012.pdf": "ältere Fassung"}
