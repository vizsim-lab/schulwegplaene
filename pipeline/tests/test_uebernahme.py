"""Funde der Schulseiten übernehmen: Welcher Link ist der Plan, was bleibt draußen?"""

import csv
import json
from datetime import date

import pytest

from schulwegplaene import config, uebernahme
from schulwegplaene.config import Pfade

HEUTE = date(2026, 12, 29)
NORD = "https://nordschule.example"


def fund(osm, name, *seiten):
    return {"osm": osm, "name": name, "lon": 9.7, "lat": 48.6, "land": "BW", "ergebnis": "treffer",
            "gesucht": "2026-12-29", "seiten": list(seiten)}


def seite(url, titel, *links, text=()):
    return {"url": url, "titel": titel, "text": list(text), "fehler": "",
            "links": [{"text": t, "url": u} for t, u in links]}


def urls(f):
    return [p.url.rsplit("/", 1)[-1] for p in uebernahme.plaene_der_schule(f)]


def test_der_staerkste_hinweis_gilt():
    s = seite(NORD + "/schulwegplan", "Schulwegplan | Nordschule",
              ("Schulwegplan", NORD + "/dok/Schulwegplan_2024.pdf"), ("Karte", NORD + "/dok/k.pdf"),
              ("Hinweise zum Schulwegplan", NORD + "/dok/hinweise.pdf"))
    assert urls(fund("way/1", "Nordschule", s)) == ["Schulwegplan_2024.pdf"]
    s["links"] = s["links"][1:]
    assert urls(fund("way/1", "Nordschule", s)) == ["k.pdf"]
    s["links"] = [{"text": "Speiseplan", "url": NORD + "/dok/speiseplan.pdf"}]
    assert urls(fund("way/1", "Nordschule", s)) == ["schulwegplan"]


def test_nur_erwaehnt_ist_kein_plan():
    s = seite(NORD + "/eltern", "Eltern", ("Schulwegplaner", "https://www.schulwegplaner-bw.de/"),
              text=["Den Schulwegplan gibt es im Sekretariat"])
    assert urls(fund("way/1", "Nordschule", s)) == []


def test_die_downloadseite_ist_keine_datei():
    s = seite(NORD + "/schulwegplan", "Schulwegplan", (
        "Schulwegplan unter Downloads", NORD + "/service/downloads/"))
    assert urls(fund("way/1", "Nordschule", s)) == ["schulwegplan"]


def test_das_suchwort_der_ergebnisseite_ist_kein_hinweis():
    s = seite("", "(Dateien)", (
        "Urkunde | 0 Suchergebnisse zu „Schulwegplan“", NORD + "/dok/urkunde.pdf"), (
        " | Search Results for: Schulwegplan", NORD + "/dok/flyer.pdf"))
    assert urls(fund("way/1", "Nordschule", s)) == []


def test_pdf_schlaegt_vorschaubild():
    s = seite(NORD, "Start", ("Schulwegplan", NORD + "/schulwegplan-300x200.jpg"),
              ("Schulwegplan", NORD + "/schulwegplan.pdf"))
    assert urls(fund("way/1", "Nordschule", s)) == ["schulwegplan.pdf"]


@pytest.mark.parametrize(("url", "text", "erwartet"), [
    ("/Schulwegplan_2023-09-01.pdf", "", ("2023-09-01", "dateiname")),
    ("/swp.pdf", "Schulwegplan 2025/26", ("2025", "schuljahr")),
    ("/swp.pdf", "Schulwegplan 2024", ("2024", "seite")),
    ("/wp-content/uploads/2022/08/swp.pdf", "Schulwegplan", ("2022-08", "upload")),
    ("/swp.pdf", "Plan (PDF-Dokument, 1,5 MB, 06.12.2023)", ("2023-12-06", "upload")),
    ("/swp.pdf", "NordPDF-Dokument287,83 KB13.09.2022 Leitet Herunterladen der Datei ein",
     ("2022-09-13", "upload")),
    ("/swp_2031.pdf", "", ("", "")),
])
def test_stand(url, text, erwartet):
    assert uebernahme.stand(uebernahme.Fundplan(NORD + url, text, 3), HEUTE) == erwartet


@pytest.fixture
def pfade(tmp_path):
    config._kommunen.cache_clear()
    config._plaene.cache_clear()
    funde = [
        fund("way/1", "Nordschule", seite(NORD, "Start", (
            "Schulwegplan", "https://www.musterstadt.example/swp_nord_schulwegplan.pdf"))),
        fund("way/2", "Grundschule", seite("https://x.example/a", "Start", (
            "Schulwegplan Dorf", "https://x.example/wp-content/uploads/2025/09/schulwegplan.pdf"))),
        fund("way/3", "Realschule Dorf", seite("https://y.example/a", "Start", (
            "Schulwegplan", "https://x.example/wp-content/uploads/2025/09/schulwegplan.pdf"))),
        fund("way/4", "Südschule", seite("https://z.example", "Start", (
            "Radschulwegplan", "http://z.example/Radschulwegplan.pdf"), (
            "Schulwegplan zu Fuß", "http://z.example/Schulwegplan.pdf")))]
    dateien = {
        "config/kommunen/BW.yaml": '''# BW

- code: musterstadt
  ags: "08117001"
  name: Musterstadt
  lage: [9.7, 48.7]
  zugang: plaene_online
  recherche: 2026-12-29
  robots: erlaubt
  liste: https://www.musterstadt.example/liste
  hinweis: Test
''',
        "config/plaene/musterstadt.csv":
            "schule;zusatz;adresse;stand;stand_aus;datei\nNordschule;;;2020;seite;\n",
        "lagen/musterstadt.csv":
            "schule;zusatz;lon;lat;aus;guete;osm;name_osm\nNordschule;;9.7;48.7;name;1.00;way/1;N\n",
        "suche/kommunen.csv":
            "ags;name;einwohner;lon;lat;webseite\n"
            "08117001;Musterstadt;30000;9.7;48.7;https://www.musterstadt.example/\n"
            "08117;Landkreis Muster;200000;9.7;48.7;\n",
        "suche/schulen/gemeinden.csv":
            "osm;ags;gemeinde\nway/1;08117001;Musterstadt\nway/2;08117002;Dorf\n"
            "way/3;08117002;Dorf\nway/4;08117001;Musterstadt\n",
        "suche/schulen/BW.json": json.dumps(funde)}
    for name, inhalt in dateien.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(inhalt, encoding="utf-8")
    yield Pfade(pipeline=tmp_path, repo=tmp_path)
    config._kommunen.cache_clear()
    config._plaene.cache_clear()


def test_uebernehmen(pfade):
    b = uebernahme.uebernimm(pfade, HEUTE)
    assert b.ausgelassen["Schule hat schon einen Plan"] == ["Nordschule"]
    config._kommunen.cache_clear()
    dorf = config.kommunen(pfade)["dorf"]
    assert (dorf.ags, dorf.name, dorf.zugang, dorf.lage) == (
        "08117002", "Dorf", "einzeln", (9.7, 48.6))
    assert dorf.hinweis == "Gefunden auf den Webseiten der Schulen."
    with (pfade.config / "plaene/dorf.csv").open(encoding="utf-8") as f:
        (z,) = csv.DictReader(f, delimiter=";")
    assert (z["schule"], z["osm"]) == ("Grundschule Dorf | Realschule Dorf", "way/2 | way/3")
    assert (z["stand"], z["stand_aus"]) == ("2025-09", "upload")
    with (pfade.config / "plaene/musterstadt.csv").open(encoding="utf-8") as f:
        stadt = [(z["schule"], z["zusatz"], z["osm"]) for z in csv.DictReader(f, delimiter=";")]
    assert stadt == [("Nordschule", "", ""), ("Südschule", "Radschulwegplan", "way/4"),
                     ("Südschule", "zu Fuß", "way/4")]


def test_zweimal_uebernehmen_aendert_nichts(pfade):
    uebernahme.uebernimm(pfade, HEUTE)
    vorher = {p: p.read_text("utf-8") for p in pfade.config.rglob("*.*")}
    config._kommunen.cache_clear()
    config._plaene.cache_clear()
    b = uebernahme.uebernimm(pfade, HEUTE)
    assert (b.plaene, b.neu, b.ergaenzt) == (0, [], [])
    assert {p: p.read_text("utf-8") for p in pfade.config.rglob("*.*")} == vorher


@pytest.mark.parametrize(("text", "datei", "name"), [
    ("Schulwegplan Grundschule Nord (PDF, 1 MB)", "swp1.pdf", "Grundschule Nord"),
    ("Schulwegplan Oberdorf", "schulwegplan-oberdorf.pdf", "Schulwege in Oberdorf"),
    ("Schulwegplan der Gemeinde Musterdorf", "x.pdf", "Alle Schulen"),
    ("hier", "Schulwegplan_Südschule_2024_final.pdf", "Südschule"),
    ("Download", "Schulwegplan.pdf", "Alle Schulen"),
    ("Schulwegplan Teilort Oberdorf Leitet Herunterladen der Datei ein", "x.pdf",
     "Schulwege in Oberdorf"),
    ("Schulwegplan Oberdorf Ansicht im neuen Fenster", "x.pdf", "Schulwege in Oberdorf"),
    ("Flyer Schulwegeplan Lindenschule Springe zu PDF-Datei „x.pdf“", "x.pdf", "Lindenschule"),
    ("OberdorfPDF-Dokument287,83 KB13.09.2022 Leitet Herunterladen der Datei ein", "1.pdf",
     "Schulwege in Oberdorf"),
])
def test_name_aus_link(text, datei, name):
    p = uebernahme.Fundplan(f"https://www.musterdorf.example/{datei}", text, 4)
    assert uebernahme.name_aus_link(p, "Musterdorf") == name


def test_kommunen_uebernehmen(pfade):
    stadt = "https://www.neustadt.example"
    f = {"ags": "08117003", "name": "Neustadt", "webseite": stadt + "/", "seiten": [
        seite(stadt + "/schulwegplaene", "Schulwegpläne",
              ("Schulwegplan Ostschule 2025", stadt + "/dok/schulwegplan_ost.pdf"),
              ("Schulwegplan Westschule 2021", stadt + "/dok/schulwegplan_west.pdf"))]}
    (pfade.suche / "funde").mkdir()
    (pfade.suche / "funde/08117003.json").write_text(json.dumps(f), encoding="utf-8")
    with (pfade.suche / "kommunen.csv").open("a", encoding="utf-8") as liste:
        liste.write("08117003;Neustadt;8000;9.8;48.8;" + stadt + "/\n")
    b = uebernahme.uebernimm_kommunen(pfade, HEUTE)
    assert b.plaene == 2
    config._kommunen.cache_clear()
    k = config.kommunen(pfade)["neustadt"]
    assert (k.zugang, k.umfang, k.liste) == ("plaene_online", 2, stadt + "/schulwegplaene")
    config._plaene.cache_clear()
    assert [(p.schulen, p.stand) for p in config.plaene(pfade) if p.kommune == "neustadt"] == [
        (("Ostschule",), "2025"), (("Westschule",), "2021")]


def test_kommune_ohne_lage_traegt_jemand_von_hand_ein(pfade):
    stadt = "https://www.neustadt.example"
    f = {"ags": "08117003", "name": "Neustadt", "webseite": stadt + "/", "seiten": [
        seite(stadt + "/schule", "Schule", ("Schulwegplan", stadt + "/dok/schulwegplan.pdf"))]}
    (pfade.suche / "funde").mkdir()
    (pfade.suche / "funde/08117003.json").write_text(json.dumps(f), encoding="utf-8")
    with (pfade.suche / "kommunen.csv").open("a", encoding="utf-8") as liste:
        liste.write("08117003;Neustadt;8000;;;" + stadt + "/\n")
    b = uebernahme.uebernimm_kommunen(pfade, HEUTE)
    assert (b.neu, dict(b.ausgelassen)) == ([], {"ohne Lage, von Hand eintragen": ["Neustadt"]})


def test_kommune_hat_bisher_nur_plaene_der_schulen(pfade):
    """Neue Pläne der Kommune kommen dazu, die Schule mit Plan behält ihren."""
    stadt = "https://www.neustadt.example"
    dateien = {"text": "", "url": stadt + "/resource/?id={}&download=1", "auf": stadt + "/schulen"}
    f = {"ags": "08117003", "name": "Neustadt", "webseite": stadt + "/", "seiten": [
        {"url": stadt + "/", "titel": "(Dateien)", "text": [], "fehler": "", "links": [
            dateien | {"text": f"Schulwegplan {s}", "url": dateien["url"].format(i)}
            for i, s in enumerate(("Ostschule", "Westschule 2021"))]}]}
    (pfade.suche / "funde").mkdir()
    (pfade.suche / "funde/08117003.json").write_text(json.dumps(f), encoding="utf-8")
    with (pfade.suche / "kommunen.csv").open("a", encoding="utf-8") as liste:
        liste.write("08117003;Neustadt;8000;9.8;48.8;" + stadt + "/\n")
    land = pfade.config / "kommunen/BW.yaml"
    land.write_text((land.read_text("utf-8") if land.is_file() else "") + uebernahme._eintrag(
        "neustadt", "08117003", "Neustadt", (9.8, 48.8), HEUTE, "Von der Schule."), "utf-8")
    (pfade.config / "plaene/neustadt.csv").write_text(
        "schule;zusatz;adresse;stand;stand_aus;datei\n"
        "Ostschule;;;;;https://ostschule.example/plan.pdf\n", "utf-8")
    config._kommunen.cache_clear()
    config._plaene.cache_clear()
    b = uebernahme.uebernimm_kommunen(pfade, HEUTE)
    assert (b.plaene, b.neu, len(b.ergaenzt)) == (1, [], 1)
    config._kommunen.cache_clear()
    config._plaene.cache_clear()
    k = config.kommunen(pfade)["neustadt"]
    assert (k.zugang, k.umfang, k.liste) == ("plaene_online", 2, stadt + "/schulen")
    assert [(p.schulen, p.link, p.stand) for p in config.plaene(pfade) if p.kommune == k.code] == [
        (("Ostschule",), "https://ostschule.example/plan.pdf", None),
        (("Westschule",), stadt + "/resource/?id=1&download=1", "2021")]


@pytest.mark.parametrize(("text", "dazu"), [
    ("Schulwegplan 2025", 0), ("Schulwegplan", 0), ("Schulwegplan 2026", 1)])
def test_eine_schule_ein_plan_vom_selben_jahr(pfade, text, dazu):
    """Den Plan der einzigen Schule zeigt auch die Gemeinde; ein neuerer kommt dazu."""
    stadt = "https://www.dorf.example"
    f = {"ags": "08117003", "name": "Neudorf", "webseite": stadt + "/", "seiten": [
        seite(stadt + "/schule", "Schule", (text, stadt + "/dok/schulwegplan.pdf"))]}
    (pfade.suche / "funde").mkdir()
    (pfade.suche / "funde/08117003.json").write_text(json.dumps(f), encoding="utf-8")
    with (pfade.suche / "kommunen.csv").open("a", encoding="utf-8") as liste:
        liste.write("08117003;Neudorf;900;9.8;48.8;" + stadt + "/\n")
    land = pfade.config / "kommunen/BW.yaml"
    land.write_text((land.read_text("utf-8") if land.is_file() else "") + uebernahme._eintrag(
        "neudorf", "08117003", "Neudorf", (9.8, 48.8), HEUTE, "Von der Schule."), "utf-8")
    (pfade.config / "plaene/neudorf.csv").write_text(
        "schule;zusatz;adresse;stand;stand_aus;datei\n"
        "Dorfschule;;;2025;dateiname;https://dorfschule.example/plan_2025.pdf\n", "utf-8")
    config._kommunen.cache_clear()
    config._plaene.cache_clear()
    assert uebernahme.uebernimm_kommunen(pfade, HEUTE).plaene == dazu


def test_ablaufende_links_und_vorschaubilder_fuehren_zur_seite():
    s = seite(NORD + "/verkehr", "Verkehr",
              ("hier", "https://cdn.example/Schulwegplan.pdf?Expires=1&Key-Pair-Id=K2"),
              ("(eingebettet)", NORD + "/bilder/schulwegplan.png"),
              ("Schulwegplan", NORD + "/bilder/schulwegplan-300x200.jpg"),
              ("Schulwegplan", NORD + "/mail/e.muster@nordschule.example/schulwegplan.pdf"))
    assert urls(fund("way/1", "Nordschule", s)) == ["verkehr"]


@pytest.mark.parametrize(("url", "titel"), [
    ("/wp-login.php?redirect_to=https://nordschule.example/?s=Schulwegplan", "Anmelden"),
    ("/suche/?q=Schulwegplan", "Suchergebnisse für Schulwegplan"),
    ("/leistungen/schulwegplan-schulwegprogramm-erstellung/", "Schulwegplan; Erstellung"),
])
def test_suche_und_buergerservice_sind_keine_plaene(url, titel):
    assert urls(fund("way/1", "Nordschule", seite(NORD + url, titel))) == []


def test_mit_und_ohne_https_ist_dieselbe_datei():
    s = seite(NORD, "Start", ("Schulwegplan", NORD + "/schulwegplan.pdf"),
              ("als PDF", "http://www.nordschule.example/schulwegplan.pdf"))
    assert urls(fund("way/1", "Nordschule", s)) == ["schulwegplan.pdf"]


def test_eine_schule_listet_die_plaene_aller_auf():
    """Der Name am Link zählt, nicht die Schule, auf deren Webseite die Liste steht."""
    def name(text, url="https://stadt.example/a.pdf", zahl=3):
        p = uebernahme.Fundplan(url, text, 4)
        return uebernahme._anderer_name(p, "Musterstadt", {"way/1": "Nordschule"}, zahl,
                                        {"stadt.example"})
    assert name("Schulwegplan Südschule") == "Südschule"
    assert name("Schulwegplan Oberdorf") == "Schulwege in Oberdorf"
    assert name("Schulwegplan Südschule", zahl=2) == ""
    assert name("Schulwegplan Südschule", NORD + "/a.pdf") == "Südschule"
    assert name("Schulwegplan Oberdorf", NORD + "/a.pdf") == ""
    assert name("Schulwegplan Nordschule", NORD + "/a.pdf") == ""


def test_teile_einer_schule_zaehlen_einmal():
    funde = [fund("way/2", "Nordschule, Neubau"), fund("way/1", "Nordschule"),
             fund("way/3", "Südschule")]
    assert uebernahme._schulen(funde, "X") == {"way/1": "Nordschule", "way/3": "Südschule"}


@pytest.mark.parametrize(("datei", "schon_da"), [
    ("Schulwegeplan_Musterstadt_2024.pdf", True),  # Plan der ganzen Stadt
    ("schulwegplan-nordschule-neu.pdf", True),
    ("Schulwegplan_Suedschule.pdf", False), ("Schulwegplan.pdf", False),
    ("liste-nord.pdf", True), ("Schulwegplan_Oberdorf_Musterstadt.pdf", False),
])
def test_plan_der_kommune_noch_einmal(datei, schon_da):
    da = [{"schule": "Nordschule", "zusatz": "", "adresse": "",
           "datei": "https://stadt.example/liste-nord.pdf"}]
    p = uebernahme.Fundplan(NORD + "/" + datei, "Schulwegplan", 4)
    assert uebernahme._schon_da(p, da, "Musterstadt") is schon_da
    assert uebernahme._schon_da(p, [], "Musterstadt") is False


@pytest.mark.parametrize(("texte", "zusaetze"), [
    (("Schulwegplan", "Radschulwegplan"), ["", "Radschulwegplan"]),
    (("Schulwegplan Oberdorf (PDF)", "Schulwegplan Unterdorf (PDF)"), ["Oberdorf", "Unterdorf"]),
    (("hier", "Download"), ["", "Plan 2"]),
    (("Schulwegplan zu Fuß", "Schulwegplan Rad"), ["zu Fuß", "Radschulwegplan"]),
    (("Schulwegplan der Nordschule", "Schulwegplan 2024"), ["", "Plan 2"]),
])
def test_zusatz_unterscheidet_plaene(texte, zusaetze):
    vergeben = set()
    for i, (text, zusatz) in enumerate(zip(texte, zusaetze, strict=True)):
        p = uebernahme.Fundplan(f"{NORD}/schulwegplan{i}.pdf", text, 4)
        assert uebernahme._zusatz(p, False, vergeben, "Nordschule") == zusatz
        vergeben.add(zusatz)
