"""Die harten Regeln aus CLAUDE.md: an der echten Konfiguration und an kaputten Einträgen."""

import re
from collections import Counter
from datetime import date

import pytest
import yaml

from schulwegplaene import config
from schulwegplaene.config import Fehler, Pfade, kommunen, plaene, pruefe_stand, slug

KOMMUNEN = kommunen()
PLAENE = plaene()
JE = Counter(p.kommune for p in PLAENE)


def test_umfang_passt_zu_den_erfassten_plaenen():
    """Nennt die Kommune eine Zahl, stimmt sie mit der Planliste überein – außer die Liste ist noch
    nicht erfasst oder die Kommune wurde nicht vollständig gesehen (`mindestens`)."""
    for code, k in KOMMUNEN.items():
        if k.umfang and JE[code] and not k.mindestens:
            assert JE[code] == k.umfang, code


def test_plaene_nur_wo_es_sie_gibt():
    for code in JE:
        assert KOMMUNEN[code].zugang != "auf_anfrage", code


def test_links_eindeutig():
    """Kein PDF doppelt: Ein doppelter Link ist fast immer ein Fehler beim Abschreiben."""
    doppelt = [u for u, n in Counter(p.link for p in PLAENE if p.direkt).items() if n > 1]
    assert doppelt == []


def test_hochladedatum_heisst_so():
    """Ein Pfad mit Monat (/2024-07/) ist ein Hochladedatum, kein Erstellungsdatum. Aus dem
    Dateinamen kommt ein Datum nur, wenn es wirklich dort steht."""
    for p in PLAENE:
        if m := re.search(r"/(\d{4}-(?:0\d|1[0-2]))/([^/]+)$", p.link):
            assert p.stand_aus in ("plan", "dateiname", "datei", "upload"), p.id
            assert p.stand_aus != "upload" or p.stand == m[1], p.id
            assert p.stand_aus != "dateiname" or p.stand[:4] in m[2], p.id


def test_recherche_nicht_in_der_zukunft():
    for k in KOMMUNEN.values():
        assert date(2026, 12, 1) <= date.fromisoformat(k.recherche) <= date.today(), k.code


def test_nur_abruf_geht_ins_netz():
    """Kein Modul ruft `requests` an `schulwegplaene.abruf` vorbei."""
    quelle = Pfade().pipeline / "src" / "schulwegplaene"
    treffer = [p.name for p in quelle.rglob("*.py")
               if re.search(r"^\s*(import|from) requests", p.read_text("utf-8"), re.M)]
    assert treffer == ["abruf.py"]


# ---- Kaputte Einträge brechen ab und nennen die Stelle ----

GUT = {"code": "musterstadt", "ags": "03101000", "name": "Musterstadt", "lage": [10.5, 52.3],
       "zugang": "plaene_online", "recherche": "2026-12-29", "robots": "erlaubt",
       "hinweis": "Test", "liste": "https://example.org/", "basis": "https://example.org/p/"}
KOPF = "schule;zusatz;adresse;stand;stand_aus;datei"


@pytest.fixture
def lies(tmp_path):
    """lies({...}, "Zeile", …) -> (Kommunen, Pläne) aus einer Konfiguration mit einer Kommune."""

    def f(eintrag=None, *zeilen, land="NI", kopf=KOPF):
        config._kommunen.cache_clear()
        config._plaene.cache_clear()
        pfade = Pfade(pipeline=tmp_path, repo=tmp_path)
        (tmp_path / "config" / "kommunen").mkdir(parents=True, exist_ok=True)
        (tmp_path / "config" / "plaene").mkdir(exist_ok=True)
        (tmp_path / "config" / "kommunen" / f"{land}.yaml").write_text(
            yaml.safe_dump([GUT | (eintrag or {})], allow_unicode=True), encoding="utf-8")
        (tmp_path / "config" / "plaene" / "musterstadt.csv").write_text(
            "\n".join([kopf, *zeilen]) + "\n", encoding="utf-8")
        return kommunen(pfade), plaene(pfade)

    return f


@pytest.mark.parametrize(("aenderung", "meldung"), [
    ({"ags": "09101000"}, "mit 03 am Anfang"),
    ({"ags": 3101000}, "ags"),
    ({"ags": "0310100"}, "5, 8 oder 9 Ziffern"),
    ({"zugang": "online"}, "zugang 'online'"),
    ({"lage": [52.3, 10.5]}, "nicht in Deutschland"),
    ({"stand": "2025"}, "ohne Herkunft"),
    ({"stand": "Mai 2026", "stand_aus": "plan"}, "erwartet JJJJ"),
    ({"stand": "2099", "stand_aus": "plan"}, "Zukunft"),
    ({"liste": "http://example.org/"}, "kein https-Link"),
    ({"hinweis": None}, "es fehlt hinweis"),
    ({"kontakt": "x"}, "unbekannte Felder"),
])
def test_kaputte_kommune(lies, aenderung, meldung):
    with pytest.raises(Fehler, match=meldung):
        lies(aenderung)


@pytest.mark.parametrize(("zeile", "meldung"), [
    ("Nord;;;2025;;n.pdf", "ohne Herkunft"),
    ("Nord;;;;plan;n.pdf", "stand_aus ohne stand"),
    (";;;;;n.pdf", "Name der Schule fehlt"),
    ("Nord | ;;;;;n.pdf", "Name der Schule fehlt"),
    ("Nord;;;;n.pdf", "Zahl der Spalten"),
    ("Nord;;;2025-13;plan;n.pdf", "kein Datum"),
    ("Nord;;;;;mit leer.pdf", "kein https-Link"),
])
def test_kaputter_plan(lies, zeile, meldung):
    with pytest.raises(Fehler, match=meldung):
        lies(None, zeile)


def test_doppelte_schule(lies):
    with pytest.raises(Fehler, match="gibt es schon"):
        lies(None, "Nord;;;;;a.pdf", "Nord;;;;;b.pdf")
    _, p = lies(None, "Nord;;;;;a.pdf", "Nord;Ausschnitt;;;;b.pdf")
    assert [x.id for x in p] == ["musterstadt:nord", "musterstadt:nord-ausschnitt"]


def test_vorgaben_der_kommune(lies):
    """Stand und Herkunft der Kommune gelten nur, wo der Plan nichts Eigenes sagt."""
    _, p = lies({"stand": "2026", "stand_aus": "seite"}, "Nord | Süd;;;;;a.pdf",
                "West;;;2024-07;upload;b.pdf", "Ost;;;2023;;https://schule.example/plan")
    assert [(x.stand, x.stand_aus) for x in p] == [
        ("2026", "seite"), ("2024-07", "upload"), ("2023", "seite")]
    assert p[0].schulen == ("Nord", "Süd") and p[0].link == "https://example.org/p/a.pdf"
    assert [x.direkt for x in p] == [True, True, False]


def test_link_auf_eine_datei_ohne_endung(lies):
    _, p = lies(None, *(f"Nord;{i};;;;https://schule.example/{x}" for i, x in enumerate((
        "ceasy/resource/?id=10&download=1", "download.php?data=plan.pdf&type=docs",
        "downloads/datei/OTEy", "download/schulwegplan/", "downloads/eltern"))))
    assert [x.direkt for x in p] == [True, True, True, False, False]


def test_ohne_datei_fuehrt_der_link_zur_liste(lies):
    _, p = lies(None, "Nord;;;;;")
    assert (p[0].link, p[0].direkt) == ("https://example.org/", False)
    with pytest.raises(Fehler, match="weder Datei noch Liste"):
        lies({"liste": None}, "Nord;;;;;")


def test_feste_lage_je_schule(lies):
    kopf = KOPF + ";osm"
    _, p = lies(None, "Nord;;;;;a.pdf;way/1", "Süd | West;;;;;b.pdf;| way/2", "Ost;;;;;c.pdf;",
                kopf=kopf)
    assert [x.osm for x in p] == [("way/1",), ("", "way/2"), ()]
    for falsch in ("Nord;;;;;a.pdf;weg/1", "Süd | West;;;;;b.pdf;way/2"):
        with pytest.raises(Fehler, match="je Schule"):
            lies(None, falsch, kopf=kopf)


def test_pruefe_stand_mit_festem_tag():
    pruefe_stand("2026-12-29", "plan", "x", date(2026, 12, 29))
    with pytest.raises(Fehler, match="Zukunft"):
        pruefe_stand("2026-12-30", "plan", "x", date(2026, 12, 29))


def test_slug():
    assert slug("KreativitätsGrundschule Berlin Karlshorst 11P04") == (
        "kreativitaetsgrundschule-berlin-karlshorst-11p04")
    assert slug("Äckernschule, Standort Bork ") == "aeckernschule-standort-bork"
