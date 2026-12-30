"""Schulen, von denen nur die Webseite bekannt ist, bekommen Gemeinde und Namen."""

from schulwegplaene import zuordnung
from schulwegplaene.verorten import Kandidat

GEMEINDEN = [("08125029", "Eppingen"), ("08237054", "Rosenfeld"),
             ("08311000", "Freiburg im Breisgau"), ("02000000", "Hamburg"),
             ("08119008", "Backnang"), ("08125", "Landkreis Heilbronn")]


def _schule(osm, name, ars, ort=""):
    return Kandidat(osm=osm, namen=(name,), lon=9.0, lat=49.0, ars=ars, ort=ort)


SCHULEN = [
    _schule("way/1", "Mörike-Grundschule", "081195004008"),
    _schule("way/2", "Mörike-Hauptschule", "081195004008"),
    _schule("way/3", "Realschule Eppingen", "081255002029", "Mühlbach"),
]
ORTE = zuordnung.Orte(GEMEINDEN, SCHULEN)


def _fund(host, name, ort=""):
    return {"osm": f"web/{host}", "name": name, "ort": ort}


def test_gemeinde_aus_dem_impressum():
    f = _fund("moerikeschule.de", "Startseite", "71522 Backnang Telefon")
    assert zuordnung.gemeinde(f, ORTE) == "08119008"
    assert zuordnung.gemeinde(_fund("gs-x.de", "Schule", "79098 Freiburg Tel"), ORTE) == "08311000"
    # ein Ortsteil, den die Adressen der Schulen kennen
    assert zuordnung.gemeinde(_fund("gs-x.de", "Schule", "75031 Mühlbach"), ORTE) == "08125029"


def test_anbieter_im_impressum_zaehlt_nicht():
    f = _fund("moerikeschule.de", "Mörikeschule Backnang", "22761 Hamburg")
    assert zuordnung.gemeinde(f, ORTE) == "08119008"
    assert zuordnung.gemeinde(_fund("moerikeschule.de", "Home", "22761 Hamburg"), ORTE) == ""


def test_widerspruch_bleibt_offen():
    f = _fund("selma-rs.de", "Selma-Rosenfeld-Realschule", "75031 Eppingen")
    assert zuordnung.gemeinde(f, ORTE) in ("08125029", "")
    f = _fund("schule.de", "Schule Rosenfeld", "75031 Eppingen")
    assert zuordnung.gemeinde(f, ORTE) == ""


def test_name_der_schule():
    funde = [_fund("moerike-gs.de", "Willkommen | Mörike-Grundschule Backnang"),
             _fund("tausschule.de", "Home | Tausschule Backnang"),
             _fund("ohne.de", "Startseite")]
    gemeinden = {f["osm"]: ("08119008", "Backnang") for f in funde}
    a, b, c = zuordnung.benenne(funde, gemeinden, SCHULEN)
    assert (a["osm"], a["name"]) == ("way/1", "Mörike-Grundschule")
    assert (b["osm"], b["name"]) == ("web/tausschule.de", "Tausschule Backnang")
    assert (c["osm"], c["name"]) == ("web/ohne.de", "")


def test_schulen_aus_openstreetmap_bleiben():
    f = {"osm": "way/9", "name": "Waldschule", "ort": ""}
    assert zuordnung.benenne([f], {}, SCHULEN) == [f]


def test_zeitungen_und_vereine_sind_keine_schule():
    assert not zuordnung.ist_schule(_fund("tagblatt.de", "Stadt legt neue Schulwegpläne auf"))
    assert zuordnung.ist_schule(_fund("brunnenschule-waibstadt.de", "Home"))
    assert zuordnung.ist_schule(_fund("gs-oos.de", "Startseite"))
    assert zuordnung.ist_schule({"osm": "way/1", "name": "Kinderhaus", "ort": ""})
