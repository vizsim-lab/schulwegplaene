"""Stammdaten: Grenzen aus einem kleinen GeoPackage, Schulen aus einem kleinen Auszug von
OpenStreetMap, Liste für die Suche."""

import hashlib
import sqlite3

import pytest
import shapely
from conftest import Antwort

from schulwegplaene import stammdaten as s
from schulwegplaene import suche
from schulwegplaene.config import Pfade
from schulwegplaene.verorten import _lies_schulen, alle_schulen

# Mitten in Baden-Württemberg, UTM 32: zwei Gemeinden nebeneinander, je zehn Kilometer breit
X, Y = 550_000, 5_390_000


def quadrat(nr):
    return shapely.box(X + nr * 10_000, Y, X + (nr + 1) * 10_000, Y + 10_000)


def punkt(x, y):
    """Länge und Breite eines Punkts, in Metern ab der Ecke der ersten Gemeinde."""
    return s.UTM32.transform(X + x, Y + y, direction="INVERSE")


@pytest.fixture
def gpkg(tmp_path):
    """GeoPackage mit drei Ebenen und den Orten, Namen wie in VG250."""
    pfad = tmp_path / "vg250.gpkg"
    db = sqlite3.connect(pfad)
    for ebene, zeilen in {
        "gem": [("081170001001", "Nord", "Gemeinde", 900, "081170001001", 4, quadrat(0)),
                ("081175002002", "Süd", "Stadt", 6000, "081175002002", 4, quadrat(1)),
                ("081175002002", "Süd", "Stadt", 6000, "081175002002", 2, quadrat(5)),  # Gewässer
                ("081179999999", "Wald", "Gemeindefreies Gebiet", 0, "--", 4, quadrat(6))],
        "vwg": [("081170001", "Nord", "Gemeinde", 900, "081170001001", 4, quadrat(0)),
                ("081175002", "Süd", "Verbandsgemeinde", 6000, "081175002002", 4, quadrat(1)),
                ("081175003", "Ohne", "Verbandsgemeinde", 10, "081175002002", 4, quadrat(2))],
        "krs": [("08117", "Musterkreis", "Landkreis", 6900, "081175002002", 4, quadrat(0)),
                ("08111", "Großstadt", "Stadtkreis", 9, "081110000000", 4, quadrat(3))],
    }.items():
        db.execute(f'CREATE TABLE v_vg250_{ebene} ("Regionalschlüssel_ARS", '
                   '"GeografischerName_GEN", "Bezeichnung", "Einwohnerzahl_EWZ", '
                   '"Verwaltungssitz_SDV_ARS", GF, geom BLOB)')
        for *felder, form in zeilen:
            # Kopf mit Umriss (32 Byte), wie ihn GIS-Programme schreiben
            kopf = b"GP\x00" + bytes([0b011]) + (25832).to_bytes(4, "little") + bytes(32)
            db.execute(f"INSERT INTO v_vg250_{ebene} VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (*felder, kopf + shapely.to_wkb(form)))
    db.execute('CREATE TABLE v_vg250_pk ("Regionalschlüssel_ARS", "Länge_dezimal", '
               '"Breite_dezimal")')
    db.executemany("INSERT INTO v_vg250_pk VALUES (?, ?, ?)", [
        ("081170001001", 9.7, 48.7), ("081175002002", 9.8, 48.8)])
    db.commit()
    db.close()
    return pfad


def test_grenzen_ohne_gewaesser(gpkg):
    gem = s.lies_ebene(gpkg, "gem")
    assert [(g.schluessel, g.name, g.einwohner, g.sitz) for g in gem[:2]] == [
        ("08117001", "Nord", 900, (9.7, 48.7)), ("08117002", "Süd", 6000, (9.8, 48.8))]
    assert gem[1].flaeche.equals(quadrat(1))
    assert len(gem) == 3 and 9 < gem[2].sitz[0] < 11  # ohne Ort: irgendwo darin
    assert s.lies_ebene(gpkg, "krs")[0].sitz == (9.8, 48.8)  # die Verwaltung sitzt in Süd


def test_gebietsstand_vom_januar_einwohner_vom_dezember(gpkg, monkeypatch):
    alt = {e: s.lies_ebene(gpkg, e) for e in s.EBENEN}
    db = sqlite3.connect(gpkg)  # die Datei vom Januar kennt keine Einwohner, Süd ist neu
    db.execute('ALTER TABLE v_vg250_gem DROP COLUMN "Einwohnerzahl_EWZ"')
    db.execute('UPDATE v_vg250_gem SET "Regionalschlüssel_ARS" = \'081175002009\' '
               'WHERE "GeografischerName_GEN" = \'Süd\'')
    db.commit()
    db.close()
    neu = {e: s.lies_ebene(gpkg, e) for e in s.EBENEN}
    monkeypatch.setattr(s, "_hole_ebenen", lambda url: alt if url == s.VG250_EW else neu)
    assert [(g.schluessel, g.einwohner) for g in s.hole_grenzen()["gem"]] == [
        ("08117001", 900), ("08117009", 0), ("08117999", 0)]


def test_jeder_punkt_in_seine_gemeinde(gpkg):
    gem = s.lies_ebene(gpkg, "gem")
    punkte = [punkt(5_000, 5_000), punkt(15_000, 5_000), punkt(5_000, -100), punkt(5_000, -300)]
    ars, knapp = s.gemeinde_je_punkt(punkte, gem)
    assert ars == ["081170001001", "081175002002", "", ""]
    assert {i: round(m) for i, m in knapp.items()} == {2: 100}
    assert s.gemeinde_je_punkt([], gem) == ([], {})


def test_schule_aus_osm():
    k = s.lies_schule("way/5", {"name": "Grundschule\n Nord", "alt_name": "GS Nord;Nordschule",
                                "addr:street": "Am Weg"}, 9.1, 52.1)
    assert k.namen == ("Grundschule Nord", "GS Nord", "Nordschule")
    assert (k.osm, k.lon, k.lat, k.strasse, k.grundschule) == ("way/5", 9.1, 52.1, "Am Weg", True)
    assert s.lies_schule("node/6", {}, 9.2, 52.2) is None


# Punkt, Fläche, Fläche mit zwei Umrissen, dazu eine ohne Namen und etwas anderes
AUSZUG = """<osm version="0.6">
<node id="1" version="1" lon="9.0" lat="48.0"/><node id="2" version="1" lon="9.2" lat="48.0"/>
<node id="3" version="1" lon="9.2" lat="48.1"/><node id="4" version="1" lon="9.8" lat="48.4"/>
<node id="5" version="1" lon="9.5" lat="48.5"><tag k="amenity" v="school"/>
  <tag k="name" v="Punktschule"/></node>
<node id="6" version="1" lon="9.5" lat="48.5"><tag k="amenity" v="cafe"/></node>
<way id="1" version="1"><nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="1"/>
  <tag k="amenity" v="school"/><tag k="name" v="Flächenschule"/></way>
<way id="2" version="1"><nd ref="1"/><nd ref="2"/><nd ref="99"/></way>
<way id="3" version="1"><nd ref="3"/><nd ref="4"/></way>
<way id="4" version="1"><nd ref="1"/><nd ref="2"/><tag k="amenity" v="school"/></way>
<relation id="1" version="1"><member type="way" ref="2" role="outer"/>
  <member type="way" ref="3" role="outer"/><member type="way" ref="98" role="outer"/>
  <tag k="amenity" v="school"/><tag k="name" v="Doppelschule"/></relation>
</osm>"""


def test_schulen_aus_dem_auszug(tmp_path):
    """Die Mitte des umschließenden Rechtecks; was am Rand des Auszugs fehlt, stört nicht."""
    (tmp_path / "de.osm").write_text(AUSZUG, "utf-8")
    assert [(k.osm, k.namen[0], round(k.lon, 3), round(k.lat, 3))
            for k in s.lies_pbf(tmp_path / "de.osm")] == [
        ("node/5", "Punktschule", 9.5, 48.5), ("way/1", "Flächenschule", 9.1, 48.05),
        ("relation/1", "Doppelschule", 9.4, 48.2)]


@pytest.mark.parametrize("stimmt", [True, False])
def test_auszug_mit_pruefsumme(tmp_path, monkeypatch, stimmt):
    def lade(url, ziel):
        ziel.write_bytes(b"Auszug")
        return ziel

    summe = hashlib.md5(b"Auszug" if stimmt else b"halb").hexdigest()
    monkeypatch.setattr(s.abruf, "lade", lade)
    monkeypatch.setattr(s.abruf, "hole", lambda url: Antwort(f"{summe}  de.pbf\n", url))
    monkeypatch.setattr(s, "lies_pbf", lambda pbf: [pbf.read_bytes()])
    if stimmt:
        assert s.hole_schulen() == [b"Auszug"]
    else:
        with pytest.raises(RuntimeError, match="Prüfsumme"):
            s.hole_schulen()


def test_alles_holen(gpkg, tmp_path, monkeypatch):
    """Schulen landen im Land ihrer Gemeinde, die jenseits der Grenze fallen weg."""
    orte = [punkt(15_000, 1_000), punkt(1_000, 1_000), punkt(1_000, -1_000)]
    monkeypatch.setattr(s, "hole_grenzen", lambda: {e: s.lies_ebene(gpkg, e) for e in s.EBENEN})
    monkeypatch.setattr(s, "hole_schulen", lambda: [
        s.lies_schule(f"node/{i}", {"name": f"Schule {i}"}, *ort) for i, ort in enumerate(orte)])
    monkeypatch.setattr(suche, "aus_wikidata", lambda: {
        "08117001": suche.Angaben("Nord am Wald", 5, "https://nord.example"),
        "08117002": suche.Angaben("", 5, "https://dorf.example"),
        "081175002": suche.Angaben("Verbandsgemeinde Süd", 0, "https://sued.example"),
        "081175003": suche.Angaben("Verbandsgemeinde Ohne", 0, "")})
    pfade = Pfade(pipeline=tmp_path, repo=tmp_path)
    s.hole(pfade, melde=lambda t: None)
    schulen = [("node/1", "081170001001"), ("node/0", "081175002002")]
    assert [(k.osm, k.ars) for k in alle_schulen(pfade)] == schulen
    # Namen und Webseiten aus Wikidata, Einwohner vom Amt; Verbände nur mit eigener Webseite
    assert [(z.ags, z.name, z.einwohner, z.webseite) for z in suche.lies_liste(pfade)] == [
        ("08117", "Landkreis Musterkreis", 6900, ""),
        ("08117002", "Süd", 6000, "https://dorf.example"),
        ("081175002", "Verbandsgemeinde Süd", 6000, "https://sued.example"),
        ("08117001", "Nord am Wald", 900, "https://nord.example")]

    # nur neue Grenzen: Die Schulen bleiben, auch wenn eine bisher in einem anderen Land lag
    (pfade.osm / "BW.csv").rename(pfade.osm / "HE.csv")
    _lies_schulen.cache_clear()
    monkeypatch.delattr(s, "hole_schulen")
    s.hole(pfade, melde=lambda t: None, nur_grenzen=True)
    _lies_schulen.cache_clear()
    assert [(k.osm, k.ars) for k in alle_schulen(pfade)] == schulen
    assert (pfade.osm / "HE.csv").read_text("utf-8").count("\n") == 1
