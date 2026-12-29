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


@pytest.mark.parametrize(("ags", "schulen"), [
    ("08117001", ["way/1"]),  # Gemeinde
    ("08117", ["way/1", "way/2", "way/3"]),  # Kreis
    ("081175002", ["way/2", "way/3"]),  # Gemeindeverband
    ("08118001", []),
])
def test_schulen_einer_gemeinde_eines_kreises_eines_verbands(tmp_path, ags, schulen):
    (tmp_path / "osm").mkdir()
    (tmp_path / "osm" / "BW.csv").write_text(
        ";".join(v.SPALTEN_OSM) + "\n"
        "081170001001;way/1;Nordschule;9.7;48.7;;;0;\n"
        "081175002002;way/2;Südschule | Schule Süd;9.8;48.7;Weg;7a;1;Dorf\n"
        "081175002003;way/3;Westschule;9.8;48.8;;;0;\n", "utf-8")
    pfade = Pfade(pipeline=tmp_path, repo=tmp_path)
    k = Kommune("x", ags, "X", "BW", (9.7, 48.7), "plaene_online", "2026-12-29", "erlaubt", "x")
    gefunden = v.schulen_in(pfade, k)
    assert [s.osm for s in gefunden] == schulen
    if "way/2" in schulen:
        s = next(s for s in gefunden if s.osm == "way/2")
        assert (s.namen, s.strasse, s.nummer, s.grundschule, s.ort) == (
            ("Südschule", "Schule Süd"), "Weg", "7a", True, "Dorf")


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
