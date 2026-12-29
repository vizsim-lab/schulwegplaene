"""Zuordnung von Schulnamen zu OpenStreetMap – die Fälle, die in den echten Listen vorkommen."""

import csv

import pytest

from schulwegplaene import verorten as v
from schulwegplaene.config import Kommune, Pfade, Plan


def schule(osm, *namen, lon=9.7, lat=52.4, **mehr):
    return v.Kandidat(f"way/{osm}", namen, lon, lat, **mehr)


@pytest.mark.parametrize(("a", "b"), [
    ("Grundschule Ahlem", "GS Ahlem"),
    ("Almenhofschule", "Almenhof-Grundschule"),
    ("Georg-Paul-Amberger-Schule", "Georg-Paul-Amberger-Grundschule"),
    ("Grundschule Alemannstraße", "Grundschule Alemannstr."),
    ("Grundschule An der Uhlandstraße", "Grundschule Uhlandstraße"),
    ("Brüder-Grimm-Schule", "Bruder-Grimm-Schule"),
    ("Friedrich-von-Aychsteter-Grundschule", "Grundschule Friedrich von Aychsteter"),
])
def test_derselbe_name(a, b):
    assert v.aehnlichkeit(a, b) >= v.SICHER


@pytest.mark.parametrize(("a", "b"), [
    ("Grundschule Ahlem", "Grundschule Badenstedt"),
    ("60. Schule", "66. Schule"),
    ("Grundschule Mühlenberg", "Grundschule Mühlenweg"),
    ("Albert-Schweitzer-Schule", "Albert-Liebmann-Schule"),
    ("Grundschule Garching West", "Grundschule Garching Ost"),
    ("Grundschule", "Schule"),
])
def test_ein_anderer_name(a, b):
    assert v.aehnlichkeit(a, b) < v.SICHER


def test_name_der_kommune_zaehlt_nicht():
    assert v.aehnlichkeit("Grundschule Insel", "Grundschule Lindau-Insel", "Lindau (Bodensee)") == 1
    assert v.aehnlichkeit("Grundschule Berg", "Grundschule Berg ob Landshut", "Landshut") == 1


def test_ein_name_steckt_im_anderen():
    """Wahrscheinlich dieselbe Schule, aber ein genauer Treffer gewinnt."""
    assert v.aehnlichkeit("Schillerschule", "Friedrich-Schiller-Schule") == 0.8
    k = [schule(1, "Friedrich-Schiller-Schule"), schule(2, "Schillerschule", lon=9.9)]
    assert v.ordne_zu("Schillerschule", "", "", k).kandidat.osm == "way/2"
    assert v.ordne_zu("Schillerschule", "", "", k[:1]).guete == 0.8


def test_woerter():
    assert v.woerter("Grundschule Am Lindener Markt") == {"lindener", "markt"}
    assert v.woerter("Schule 5 im Stadtbezirk Mitte") == {"5", "stadtbezirk", "mitte"}
    assert v.woerter("Holzgartenschule") == {"holzgarten"}


def test_name_eindeutig():
    k = [schule(1, "Grundschule Ahlem"), schule(2, "Grundschule Badenstedt", lon=9.8)]
    t = v.ordne_zu("Grundschule Ahlem", "", "", k)
    assert (t.kandidat.osm, t.aus, t.guete) == ("way/1", "name", 1.0)


def test_andere_schulart_mit_gleichem_namen():
    k = [schule(1, "Erich-Kästner-Gymnasium"), schule(2, "Erich Kästner-Schule", lon=9.8)]
    assert v.ordne_zu("Erich-Kästner-Schule", "", "", k).kandidat.osm == "way/2"
    assert v.ordne_zu("Erich-Kästner-Schule", "", "", k[:1]).kandidat is None


def test_grundschule_ist_keine_mittelschule():
    k = [schule(1, "Max-Mannheimer-Mittelschule", "Mittelschule Garching bei München")]
    assert v.ordne_zu("Grundschule Garching Ost", "", "", k).kandidat is None
    k = [schule(1, "Grund- und Mittelschule Reutin")]
    assert v.ordne_zu("Grundschule Reutin", "", "", k).kandidat.osm == "way/1"


def test_gleicher_name_mit_dem_ort():
    k = [schule(1, "Grundschule Vaterstetten"), schule(2, "Realschule Vaterstetten", lon=9.9)]
    t = v.ordne_zu("Grundschule Vaterstetten", "", "", k, ort="Vaterstetten")
    assert t.kandidat.osm == "way/1"


def test_haupt_und_teilstandort():
    k = [schule(1, "Brückenschule Hauptstandort"), schule(2, "Holtschule", lon=9.9),
         schule(3, "Holtschule Teilstandort Damm", lon=9.8)]
    def treffer(zusatz):
        t = v.ordne_zu("Holtschule", zusatz, "", k)
        return t.kandidat and t.kandidat.osm

    assert treffer("Hauptstandort") == "way/2" and treffer("Teilstandort Damm") == "way/3"
    assert treffer("Teilstandort") is None


def test_im_kreis_zaehlt_die_gemeinde():
    a = v.Kandidat("way/1", ("Astrid-Lindgren-Schule",), 8.60, 49.90, ort="Weiterstadt")
    b = v.Kandidat("way/2", ("Astrid-Lindgren-Schule",), 8.85, 49.86, ort="Dieburg")
    c = v.Kandidat("way/3", ("Astrid-Lindgren-Schule",), 8.95, 49.95)
    mitten = {"Weiterstadt": (8.59, 49.90), "Babenhausen": (8.95, 49.96)}
    def treffer(adresse, m=mitten):
        return v.ordne_zu("Astrid-Lindgren-Schule", "", adresse, [a, b, c], mitten=m).kandidat

    assert treffer("Weiterstadt") is a and treffer("Dieburg, Weg 3") is b
    assert treffer("Babenhausen") is c  # ohne Ort in OpenStreetMap zählt die Entfernung
    assert treffer("Weiterstadt", None) is None  # in einer Stadt ist das der Ortsteil


def test_genau_gleicher_name_geht_vor():
    k = [schule(1, "Pestalozzischule"), schule(2, "Pestalozzi-Grundschule", lon=9.9)]
    assert v.ordne_zu("Pestalozzi-Grundschule", "", "", k).kandidat.osm == "way/2"


def test_mehrdeutig_bleibt_ohne_lage_die_adresse_entscheidet():
    k = [schule(1, "Friedrich-Ebert-Schule", strasse="Salzweg", nummer="2"),
         schule(2, "Friedrich-Ebert-Schule", lon=9.9, strasse="Lindenstr.", nummer="7 A")]
    t = v.ordne_zu("Friedrich-Ebert-Schule", "", "", k)
    assert t.kandidat is None and "mehrdeutig" in t.naechster
    t = v.ordne_zu("Friedrich-Ebert-Schule", "", "Lindenstraße 7a", k)
    assert (t.kandidat.osm, t.aus) == ("way/2", "name")


def test_zwei_flaechen_am_selben_ort_sind_eine_schule():
    k = [schule(1, "Rheinauschule"), schule(2, "Rheinauschule", lat=52.4015)]
    assert v.ordne_zu("Rheinauschule", "", "", k).kandidat.osm == "way/1"


def test_zwei_standorte_einer_schule():
    """Gleicher Name, einen Kilometer auseinander: dieselbe Schule, mit Adresse geht vor."""
    k = [schule(1, "Mozartschule"), schule(2, "Mozartschule", lat=52.41, strasse="A", nummer="1")]
    t = v.ordne_zu("Mozartschule", "", "", k)
    assert (t.kandidat.osm, t.guete) == ("way/2", 0.9)


def test_nur_die_adresse_stimmt():
    k = [schule(1, "Karl-Mustermann-Schule", strasse="Dorfstraße", nummer="24")]
    t = v.ordne_zu("Grundschule Dorfmitte", "", "Taufkirchen, Dorfstraße 24", k)
    assert (t.kandidat.osm, t.aus) == ("way/1", "adresse")


def test_zusatz_als_eigener_standort():
    k = [schule(1, "Grundschule Volkmarode"), schule(2, "Grundschule Schapen", lon=10.6)]
    assert v.ordne_zu("Grundschule Volkmarode", "Schapen", "", k).kandidat.osm == "way/2"
    # kein eigener Standort in OSM: dann die Schule selbst
    assert v.ordne_zu("Grundschule Volkmarode", "Dibbesdorf", "", k).kandidat.osm == "way/1"


def test_feste_zuordnung():
    k = [schule(1, "Grundschule Nord"), schule(2, "Kinder- und Jugendzentrum")]
    assert v.ordne_zu("Grundschule Nord", "", "", k, "way/2").aus == "fest"
    t = v.ordne_zu("Grundschule Nord", "", "", k, "way/9")
    assert t.kandidat is None and "way/9" in t.naechster
    assert v.ordne_zu("Grundschule Nord", "", "", k, "-").kandidat is None


@pytest.mark.parametrize(("text", "erwartet"), [
    ("Julius-Leber-Str. 108", [("juliusleberstrasse", "108")]),
    ("Fürreuthweg 95 und Hopfengartenweg 23", [("fuerreuthweg", "95"), ("hopfengartenweg", "23")]),
    ("Unterföhring, Bahnhofstraße 3 und Mitterfeldallee 17a",
     [("bahnhofstrasse", "3"), ("mitterfeldallee", "17a")]),
    ("Käfertal", []),
])
def test_adressen(text, erwartet):
    assert v.adressen(text) == erwartet


def kommune(code, ags):
    return Kommune(code, ags, code, "BY", (11.1, 49.5), "plaene_online", "2026-12-29", "erlaubt",
                   "x")


def test_abfrage_kennt_beide_schreibweisen_kreisfreier_staedte():
    q = v.abfrage([kommune("n", "09564000"), kommune("h", "03241001")])
    assert '"09564000"' in q and '"09564"' in q
    assert '"03241001"' in q and '"032410"' not in q


def test_gemeindeverbaende_haben_einen_regionalschluessel():
    verband = kommune("vg", "071315001")
    q = v.abfrage([verband])
    assert 'area["de:regionalschluessel"="071315001"]' in q and '"071315001000"' in q
    assert "amtlicher_gemeindeschluessel" not in q
    gebiet = {"type": "area", "id": 1, "tags": {"de:regionalschluessel": "071315001",
                                                "de:amtlicher_gemeindeschluessel": "07131"}}
    nord = {"type": "node", "id": 7, "lat": 50.4, "lon": 7.0, "tags": {"name": "Nordschule"}}
    assert [k.osm for k in v.lies_osm({"elements": [gebiet, nord]}, [verband])["vg"]] == ["node/7"]


def test_lies_osm():
    """Die Antwort nennt je Gebiet erst das Gebiet, dann seine Schulen."""
    def gebiet(ags):
        return {"type": "area", "id": int(ags), "tags": {"de:amtlicher_gemeindeschluessel": ags}}

    nord = {"type": "way", "id": 5, "center": {"lat": 52.1, "lon": 9.1}, "tags": {
        "name": "Grundschule Nord", "alt_name": "GS Nord;Nordschule", "addr:street": "Am Weg"}}
    ohne_namen = {"type": "node", "id": 6, "lat": 52.2, "lon": 9.2, "tags": {"amenity": "school"}}
    west = {"type": "node", "id": 7, "lat": 49.4, "lon": 11.0, "tags": {"name": "Westschule"}}
    je = v.lies_osm({"elements": [gebiet("09564"), west, gebiet("09564000"), west,
                                  gebiet("03241001"), nord, ohne_namen, gebiet("09561000")]},
                    [kommune("n", "09564000"), kommune("h", "03241001"), kommune("a", "09561000")])
    assert {c: [k.osm for k in ks] for c, ks in je.items()} == {"n": ["node/7"], "h": ["way/5"]}
    (k,) = je["h"]
    assert k.namen == ("Grundschule Nord", "GS Nord", "Nordschule")
    assert (k.lon, k.lat, k.strasse, k.grundschule) == (9.1, 52.1, "Am Weg", True)


def test_gemeinden_je_punkt():
    """Je Punkt erst seine Kennung, dann Kreis und Gemeinde; kreisfreie Städte auch mit fünf."""
    def gebiet(ags, name):
        return {"type": "area", "id": 1, "tags": {"de:amtlicher_gemeindeschluessel": ags,
                                                  "name": name}}

    def punkt(osm):
        return {"type": "punkt", "id": 1, "tags": {"id": osm}}

    je = v.lies_gemeinden({"elements": [
        punkt("way/1"), gebiet("08117", "Landkreis Göppingen"), gebiet("08117049", "Süßen"),
        punkt("way/2"), gebiet("09564", "Nürnberg"), punkt("way/3")]})
    assert je == {"way/1": ("08117049", "Süßen"), "way/2": ("09564000", "Nürnberg")}
    q = v.abfrage_gemeinden([("way/1", 9.7, 48.6)])
    assert 'make punkt id="way/1";out;is_in(48.6,9.7)' in q


def test_schulen_aus_osm_schreiben_und_lesen(tmp_path):
    k = [schule(2, "Südschule", "Schule; Süd", strasse="Weg", nummer="7a", grundschule=True),
         schule(1, "Nordschule")]
    v.schreibe_osm(tmp_path / "osm" / "x.csv", k)
    assert v.lies_kandidaten(tmp_path / "osm" / "x.csv") == [k[1], k[0]]


def test_verorten_schreiben_und_lesen(tmp_path):
    def plan(schulen, zusatz="", osm=()):
        return Plan("x", schulen, zusatz, "", None, None, "https://example.org/a.pdf", True, osm)

    k = [schule(1, "Grundschule Nord"), schule(2, "Grundschule Süd", lon=9.9)]
    e = v.verorte([plan(("Grundschule Nord", "Grundschule Süd")), plan(("Grundschule West",)),
                   plan(("Grundschule Nord",), "Ausschnitt")], k)
    assert [t.schule for t in e.offen] == ["Grundschule West"]
    fest = v.verorte([plan(("Schule A", "Grundschule Nord"), osm=("way/2", ""))], k)
    assert [(t.kandidat.osm, t.aus) for t in fest.treffer] == [("way/2", "fest"),
                                                              ("way/1", "name")]
    pfade = Pfade(pipeline=tmp_path, repo=tmp_path)
    pfad = v.schreibe(pfade, "x", e)
    with pfad.open(encoding="utf-8") as f:
        assert [z["osm"] for z in csv.DictReader(f, delimiter=";")] == ["way/1", "way/2", "",
                                                                       "way/1"]
    assert v.lagen(pfade) == {("x", "Grundschule Nord", ""): (9.7, 52.4),
                              ("x", "Grundschule Süd", ""): (9.9, 52.4),
                              ("x", "Grundschule Nord", "Ausschnitt"): (9.7, 52.4)}
