"""Webseiten der Schulen: welche Schulen, welche Links, höchstens so viele Abrufe."""

import json

import pytest

from schulwegplaene import schulseiten as s
from schulwegplaene.config import Pfade

SCHULE = "https://www.nordschule.example"
CSV = """bundesland,osm_type,osm_id,osm_name,osm_centroid_lat,osm_centroid_lon,osm_website,\
official_name,official_website
BW,way,1,Nordschule,48.1,9.1,,Grundschule Nord,www.nordschule.example
BW,way,2,Musikschule,48.1,9.1,https://musik.example,,
BW,way,3,Südschule,48.1,9.1,https://www.stadt.example/suedschule,,
BW,,,,,,,Schule ohne Eintrag,https://ohne.example
BW,node,4,Westschule,48.2,9.2,https://west.example;https://alt.example,,
BW,node,5,Ostschule,48.2,9.2,,,
"""


def schule(webseite=SCHULE + "/"):
    return s.Schule("way/1", "Nordschule", 9.1, 48.1, "BW", webseite)


def test_schulen_mit_webseite_aber_nicht_bei_der_stadt():
    liste = s.schulen(CSV, ohne={"stadt.example"})
    assert [(x.osm, x.webseite) for x in liste] == [
        ("way/1", "https://www.nordschule.example"), ("node/4", "https://west.example")]


def test_weitere_webseiten():
    """Aus den Daten der Länder und den Links der Kommunen, ohne die bekannten."""
    amtlich = ("name,id,school_type,website,latitude,longitude\n"
               "Grundschule Nord,BW-1,,www.nordschule.example/start,48.1,9.1\n"
               "Bergschule,BW-2,,http://berg.example,48.3001,9.3\n"
               "Ohne Ort,BY-3,,https://ohne-ort.example/,,\n"
               "Musikschule,BY-4,,https://musik.example/,,\n"
               "Bei der Stadt,BY-5,,https://www.stadt.example/gs,,\n")
    osm = [s.Kandidat("node/7", ("Turnhalle Mitte",), 9.3, 48.3),
           s.Kandidat("way/8", ("Bergschule",), 9.301, 48.3, ars="084150001001"),
           s.Kandidat("way/9", ("Talschule",), 9.4, 48.3)]
    liste = s.weitere(amtlich, {"tal.example": ("https://tal.example/", "08415002")},
                      [schule()], osm, {"stadt.example"})
    assert [(x.osm, x.name, x.land, x.webseite, x.ags) for x in liste] == [
        ("way/8", "Bergschule", "BW", "http://berg.example", ""),
        ("web/ohne-ort.example", "", "BY", "https://ohne-ort.example/", ""),
        ("web/tal.example", "", "BW", "https://tal.example/", "08415002")]
    # hat die nächste Schule schon einen Fund, gehört die Webseite zu einer anderen
    assert s.weitere(amtlich, {}, [schule()], osm[1:2], {}, ["way/8"])[0].osm == "web/berg.example"


def test_spuren_fuehren_zum_plan(netz):
    """Eine Schule, die auf keiner Liste steht: Die Seite mit dem Plan kennt nur das Verzeichnis."""
    neu = "https://talschule.example"
    adressen = [{"wem": "", "host": "talschule.example", "url": neu + "/schulwegplan", "lauf": "2"},
                {"wem": "", "host": "talschule.example", "url": neu + "/mensa", "lauf": "2"},
                {"wem": "way/1", "host": "x", "url": SCHULE + "/schulwegeplan.pdf", "lauf": "1"},
                {"wem": "08415001", "host": "y", "url": "https://y.example/schulwegplan",
                 "lauf": "1"},
                {"wem": "", "host": "spd-x.example", "url": "https://spd-x.example/schulwegplan",
                 "lauf": "1"}]
    liste = s.aus_spuren(adressen, [schule()])
    assert [(x.osm, x.spuren) for x in liste] == [
        ("web/talschule.example", (neu + "/schulwegplan",)),
        ("way/1", (SCHULE + "/schulwegeplan.pdf",))]
    netz("", {
        neu + "/": '<html><head><title>Talschule</title></head><body><a href="/impressum">'
                   'Impressum</a></body></html>',
        neu + "/impressum": "<body>Talschule, Am Bach 1, 72135 Bad Tal am See</body>",
        neu + "/schulwegplan": '<body><a href="/dok/7.pdf">Plan der Schule</a></body>'})
    f = s.durchsuche(liste[0], pause=0)
    assert (f.ergebnis, f.name, f.ort) == ("treffer", "Talschule", "72135 Bad Tal am See")
    assert f.seiten[0].links[0]["url"] == neu + "/dok/7.pdf"


@pytest.mark.parametrize(("url", "text", "rang"), [
    ("/downloads/schulwegplan.pdf", "", 0), ("/dok/12", "Unser Schulwegplan", 0),
    ("/sicherer-schulweg", "", 1), ("https://karte.example/?q=Schulweg+3,+Nordstadt", "", None),
    ("/kontakt", "Schulweg 3", None), ("/mensa", "Speiseplan", None),
    ("/wp-login.php?redirect_to=https%3A%2F%2Fx.example%2F%3Fs%3DSchulwegplan", "Login", None),
])
def test_rang(url, text, rang):
    """„Schulweg 3“ ist die Adresse der Schule, kein Hinweis auf einen Plan, und in der Adresse der
    Anmeldung steht nur das Suchwort."""
    assert s.rang(url, text) == rang


def test_plan_auf_der_startseite(netz):
    netz("", {SCHULE + "/": """<body><a href="/dok/schulwegplan_2025.pdf">Schulwegplan</a>
      <a href="/kontakt">Schulweg 3</a></body>"""})
    f = s.durchsuche(schule(), pause=0)
    assert f.ergebnis == "treffer"
    assert [x["url"] for x in f.seiten[0].links] == [SCHULE + "/dok/schulwegplan_2025.pdf"]


def test_wordpress_hat_eine_suche(netz):
    geholt = netz("", {
        SCHULE + "/": '<body><img src="/wp-content/x"><a href="/eltern">Eltern</a></body>',
        SCHULE + "/?s=Schulwegplan":
            '<body><a href="/sicher-zur-schule">Neuer Schulwegplan</a></body>',
        SCHULE + "/sicher-zur-schule": """<html><head><title>Sicher zur Schule</title></head><body>
          <a href="/dok/plan.pdf">Schulwegplan</a><a href="/dok/mensa.pdf">Mensa</a></body>"""})
    f = s.durchsuche(schule(), pause=0)
    assert [x["url"] for x in f.seiten[0].links] == [SCHULE + "/dok/plan.pdf"]
    assert SCHULE + "/eltern" not in geholt


def test_download_seite_ohne_suche(netz):
    netz("", {SCHULE + "/": '<body><a href="/downloads">Downloads</a></body>',
              SCHULE + "/downloads": '<body><a href="/dok/swp.pdf">Schulwegeplan</a></body>'})
    f = s.durchsuche(schule(), pause=0)
    assert [x["url"] for x in f.seiten[0].links] == [SCHULE + "/dok/swp.pdf"]


def test_eingebettete_plaene_und_menues(netz):
    """Bilder und PDFs, die eine Seite nur zeigt, zählen mit; das Menü daneben nicht."""
    netz("", {SCHULE + "/": '<body><a href="/schulwegplan">Schulwegplan</a></body>',
              SCHULE + "/schulwegplan": """<html><head><title>Schulwegplan</title></head><body>
                <ul><li><a href="/mensa">Mensa</a> <a href="/schulwegplan/ost">Schulwegplan Ost</a>
                </li></ul><img src="/img/schulwegplan_west.png"><img src="/img/logo.png">
                <iframe src="/dok/karte.pdf"></iframe></body>"""})
    f = s.durchsuche(schule(), pause=0)
    assert [x["url"].removeprefix(SCHULE) for x in f.seiten[0].links] == [
        "/schulwegplan/ost", "/img/schulwegplan_west.png", "/dok/karte.pdf"]


def test_nichts_gesperrt_nicht_erreichbar(netz):
    netz("", {SCHULE + "/": "<body>Willkommen</body>"})
    assert s.durchsuche(schule(), pause=0).ergebnis == "nichts"
    netz("User-agent: *\nDisallow: /", {SCHULE + "/": "<body></body>"})
    assert s.durchsuche(schule(), pause=0).ergebnis == "gesperrt"
    netz("", {})
    assert s.durchsuche(schule(), pause=0).ergebnis == "nicht_erreichbar"


def test_hoechstens_so_viele_abrufe(netz):
    viele = "".join(f'<a href="/eltern/{i}">Eltern {i}</a><a href="/schulweg/{i}">Schulweg</a>'
                    for i in range(50))
    geholt = netz("", {SCHULE + "/": f"<body>{viele}</body>"})
    s.durchsuche(schule(), pause=0)
    assert len(geholt) <= s.HOECHSTENS


def test_schreiben(tmp_path):
    pfade = Pfade(pipeline=tmp_path, repo=tmp_path)
    s.schreibe(pfade, [s.Fund("way/1", "Nordschule", 9.1, 48.1, "BW", "treffer", "2026-12-29",
                              [s.Seite("https://x.example", "Schulwegplan")]),
                       s.Fund("way/2", "Südschule", 9.1, 48.1, "BW", "nichts", "2026-12-29")])
    funde = json.loads((tmp_path / "suche/schulen/BW.json").read_text("utf-8"))
    assert [f["osm"] for f in funde] == ["way/1"]
    zeilen = (tmp_path / "suche/schulen/protokoll.csv").read_text("utf-8").splitlines()
    assert zeilen == ["osm;land;ergebnis;gesucht;grund", "way/1;BW;treffer;2026-12-29;",
                      "way/2;BW;nichts;2026-12-29;"]


def test_zweiter_versuch_hebt_die_anderen_funde_auf(tmp_path):
    pfade = Pfade(pipeline=tmp_path, repo=tmp_path)
    seite = [s.Seite("https://x.example", "Schulwegplan")]
    s.schreibe(pfade, [
        s.Fund("way/1", "Nordschule", 9.1, 48.1, "BW", "treffer", "2026-12-29", seite),
        s.Fund("way/2", "Südschule", 9.1, 48.1, "BW", "nicht_erreichbar", "2026-12-29", [], "503")])
    s.schreibe(pfade, [
        s.Fund("way/2", "Südschule", 9.1, 48.1, "BW", "treffer", "2026-12-30", seite),
    ], ergaenze=True)
    assert [f["osm"] for f in s.lies_funde(pfade)] == ["way/1", "way/2"]
    assert s.lies_protokoll(pfade)["way/2"]["ergebnis"] == "treffer"


def test_was_diesmal_nicht_antwortet_behaelt_seinen_fund(tmp_path):
    pfade = Pfade(pipeline=tmp_path, repo=tmp_path)
    s.schreibe(pfade, [s.Fund("way/1", "Nordschule", 9.1, 48.1, "BW", "treffer", "2026-12-29",
                              [s.Seite("https://x.example", "Schulwegplan")])])
    s.schreibe(pfade, [s.Fund("way/1", "Nordschule", 9.1, 48.1, "BW", "nicht_erreichbar",
                              "2026-12-30", [], "503")], ergaenze=True)
    assert [f["osm"] for f in s.lies_funde(pfade)] == ["way/1"]
    assert s.lies_protokoll(pfade)["way/1"]["ergebnis"] == "treffer"


def test_funde_aus_dem_anderen_repo(tmp_path):
    """Dort liegen nur die Funde dieses Laufs, das Protokoll kennt auch die älteren."""
    hier, dort = (Pfade(pipeline=tmp_path / o, repo=tmp_path / o) for o in ("hier", "dort"))
    seite = [s.Seite("https://x.example", "Schulwegplan")]
    alt = [s.Fund("way/1", "Nordschule", 9.1, 48.1, "BW", "treffer", "2026-12-29", seite),
           s.Fund("way/2", "Südschule", 9.1, 48.1, "BY", "nichts", "2026-12-29")]
    for pfade in (hier, dort):
        s.schreibe(pfade, alt)
    (dort.suche / "schulen/BW.json").unlink()
    s.schreibe(dort, [s.Fund("way/2", "Südschule", 9.1, 48.1, "BY", "treffer", "2026-12-30",
                             seite)], ergaenze=True)
    assert s.aus_lauf(hier, dort.suche / "schulen") == 1
    assert [f["osm"] for f in s.lies_funde(hier)] == ["way/1", "way/2"]
    assert s.lies_protokoll(hier)["way/2"]["gesucht"] == "2026-12-30"


def test_alte_funde_ohne_brauchbare_seite_fallen_heraus(tmp_path):
    pfade = Pfade(pipeline=tmp_path, repo=tmp_path)
    s.schreibe(pfade, [s.Fund("way/1", "Nordschule", 9.1, 48.1, "BW", "treffer", "2026-12-29", [
        s.Seite("https://x.example/wp-login.php?redirect_to=%2F%3Fs%3DSchulwegplan", "Login")])])
    s.schreibe(pfade, [], ergaenze=True)
    assert s.lies_funde(pfade) == []
    assert s.lies_protokoll(pfade)["way/1"]["ergebnis"] == "nichts"


def test_varianten_der_adresse():
    assert s.varianten("http://www.nordschule.example/start") == [
        "http://www.nordschule.example/start", "https://www.nordschule.example/start",
        "https://nordschule.example/start", "http://nordschule.example/start"]
    assert s.varianten("https://nord.schule.example/") == [
        "https://nord.schule.example/", "http://nord.schule.example/"]


def test_geduldig_nimmt_die_adresse_die_antwortet(netz):
    netz("", {"https://nordschule.example/":
              '<body><a href="/dok/schulwegplan.pdf">Schulwegplan</a></body>'})
    f = s.durchsuche_geduldig(schule("http://www.nordschule.example/"), pause=0)
    assert (f.ergebnis, f.osm) == ("treffer", "way/1")
    f = s.durchsuche_geduldig(schule("http://www.suedschule.example/"), pause=0)
    assert (f.ergebnis, f.grund) == ("nicht_erreichbar", "Adresse gibt es nicht")


@pytest.mark.parametrize(("fehler", "grund"), [
    ("robots.txt von https://x.example nicht erreichbar (Status 503) – nach RFC 9309",
     "robots.txt: Status 503"),
    ("404 Client Error: Not Found for url: https://x.example", "404"),
    ("Failed to resolve 'x.example' ([Errno -2] Name or service not known)",
     "Adresse gibt es nicht"),
    ("Connection to x.example timed out.", "Zeitüberschreitung"), ("anderes", "OSError"),
])
def test_grund(fehler, grund):
    assert s._grund(OSError(fehler)) == grund
