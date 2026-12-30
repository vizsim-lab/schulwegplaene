"""Suche auf den Webseiten der Kommunen, mit nachgestellten Seiten statt Netz."""

import base64
import json

import pytest
from conftest import Antwort

from schulwegplaene import dokument, suche
from schulwegplaene.config import Pfade

STADT = "https://www.stadt.example"


def ziel(webseite=STADT + "/"):
    return suche.Ziel("03101000", "Musterstadt", 30000, (10.5, 52.3), webseite)


PLANSEITE = """<html><head><title>Schulwegpläne | Musterstadt</title></head><body>
<nav><a href="/schulwegplaene">Schulwegpläne</a></nav>
<h1>Schulwegpläne</h1><p>Die Schulwegpläne zeigen den sichersten Weg. Stand: 03.09.2025</p>
<a href="/media/plaene/nord.pdf">Grundschule Nord (PDF, 1 MB)</a>
<a href="/media/schulwegplan_sued.pdf" title="öffnet neues Fenster">Südschule</a>
<a href="/kontakt">Kontakt</a></body></html>"""


def test_ueber_die_sitemap(netz):
    geholt = netz(f"User-agent: *\nDisallow: /intern\nSitemap: {STADT}/karte.xml", {
        STADT + "/karte.xml": f"<sitemapindex><sitemap><loc>{STADT}/bilder.xml</loc></sitemap>"
                              f"<sitemap><loc>{STADT}/seiten.xml</loc></sitemap></sitemapindex>",
        STADT + "/seiten.xml": f"<urlset><url><loc>{STADT}/schule</loc></url>"
                               f"<url><loc><![CDATA[{STADT}/schulwegplaene]]></loc></url></urlset>",
        STADT + "/bilder.xml": "<urlset></urlset>",
        STADT + "/schulwegplaene": PLANSEITE,
    })
    f = suche.durchsuche(ziel(), pause=0)
    assert (f.ergebnis, f.weg, f.adressen) == ("treffer", "sitemap", [STADT + "/schulwegplaene"])
    assert geholt[1] == STADT + "/seiten.xml"  # Seiten vor Bildern
    s = f.seiten[0]
    assert [x["url"] for x in s.links] == [STADT + "/media/plaene/nord.pdf",
                                           STADT + "/media/schulwegplan_sued.pdf"]
    assert s.links[1]["text"] == "Südschule öffnet neues Fenster"
    assert any("Stand: 03.09.2025" in t for t in s.text)


def test_ueber_das_suchformular(netz):
    start = """<body><form action="/suche" method="get" role="search"><input type="hidden"
      name="lang" value="de"><input type="search" name="q"></form><a href="/x">X</a></body>"""
    ergebnis = '<body><a href="/schule/schulwegplan">Der Schulwegplan</a><a href="/y">Y</a></body>'
    netz("", {STADT + "/": start, STADT + "/suche?lang=de&q=Schulwegplan": ergebnis,
              STADT + "/schule/schulwegplan": "<body><p>Pläne gibt es in der Schule.</p></body>"})
    f = suche.durchsuche(ziel(), pause=0)
    assert (f.ergebnis, f.weg) == ("treffer", "suche")
    assert [s.url for s in f.seiten] == [STADT + "/schule/schulwegplan"]


def test_stoebern_ohne_sitemap_und_suche(netz):
    geholt = netz("", {
        STADT + "/": """<body><a href="/kinder">Kinder</a><a href="/bildung">Bildung</a>
          <a href="/musikschule">Musikschule</a><a href="https://fremd.example/schulen">S</a></body>""",
        STADT + "/bildung": '<body><a href="/bildung/grundschulen">Grundschulen</a></body>',
        STADT + "/bildung/grundschulen": '<body><a href="/dok/12">Schulwegpläne</a></body>',
        STADT + "/dok/12": PLANSEITE, STADT + "/kinder": "<body></body>"})
    f = suche.durchsuche(ziel(), pause=0)
    assert (f.ergebnis, f.weg, f.adressen) == ("treffer", "startseite+stöbern", [STADT + "/dok/12"])
    assert STADT + "/kinder" not in geholt and STADT + "/musikschule" not in geholt


def test_dateien_nennen_die_seite_auf_der_sie_stehen(netz):
    netz("", {STADT + "/": '<body><a href="/schulen">Schulen</a></body>',
              STADT + "/schulen": '<body><a href="/dok/nord.pdf">Schulwegplan Nord</a></body>'})
    f = suche.durchsuche(ziel(), pause=0)
    link = {"text": "Schulwegplan Nord", "url": STADT + "/dok/nord.pdf", "auf": STADT + "/schulen"}
    assert f.seiten[0].links == [link]
    assert suche.ohne_namen([suche.asdict(f.seiten[0])])[0]["links"] == [link]


def test_nichts_gefunden_steht_auch_da(netz):
    netz("", {STADT + "/": "<body><a href='/rathaus'>Rathaus</a></body>"})
    f = suche.durchsuche(ziel(), pause=0)
    assert (f.ergebnis, f.weg, f.seiten) == ("nichts", "startseite+stöbern", [])


def test_links_auf_die_seite_selbst_zaehlen_nicht():
    doc = suche.lxml.html.fromstring(f"""<body><a href="{STADT}/schulweg?schrift=2">Größer</a>
      <a href="{STADT}/az?such=Schulwegplan">B</a>
      <a href="{STADT}/schulweg/plaene">Pläne</a></body>""")
    assert list(suche._mit_schulweg(doc, STADT + "/schulweg")) == [STADT + "/schulweg/plaene"]


@pytest.mark.parametrize(("notiz", "kurz"), [
    ("HTTPError: 403 Client Error: Forbidden for url: https://x/", "abgewiesen (403)"),
    ("robots.txt von https://x nicht erreichbar (Status 503) – nach RFC", "robots.txt: Status 503"),
    ("robots.txt von https://x nicht erreichbar (keine Antwort: ConnectTimeout)",
     "Zeitüberschreitung"),
    ("robots.txt sperrt https://x/ für ClaudeBot", "robots.txt sperrt ClaudeBot"), ("", ""),
])
def test_grund_im_protokoll(notiz, kurz):
    assert suche._kurz(notiz) == kurz


@pytest.mark.parametrize(("robots", "ergebnis"), [
    ("User-agent: *\nDisallow: /", "gesperrt"),
    ("User-agent: *\nDisallow:\n\nUser-agent: ClaudeBot\nDisallow: /", "claude_gesperrt"),
])
def test_robots_txt(netz, robots, ergebnis):
    geholt = netz(robots, {})
    assert suche.durchsuche(ziel(), pause=0).ergebnis == ergebnis
    assert geholt == []


def test_hoechstens_so_viele_abrufe(netz):
    viele = "".join(f"<sitemap><loc>{STADT}/s{i}.xml</loc></sitemap>" for i in range(99))
    geholt = netz("", {STADT + "/sitemap.xml": f"<sitemapindex>{viele}</sitemapindex>"})
    suche.durchsuche(ziel(), pause=0)
    assert len(geholt) <= suche.SITEMAPS + 2


@pytest.mark.parametrize(("adresse", "passt"), [
    ("/bildung/schulwegplaene.php", True), ("/Schulwegpl%C3%A4ne", True), ("/schulweg-plan", True),
    ("/verkehr/zu-fuss-zur-schule", True), ("/schule/anmeldung", False),
    ("/schulverweigerung", False), ("/schulwegweiser/grundschulen", False),
    ("/schulwegkostenfreiheit", False), ("/strassen/baumschulweg", False),
])
def test_schulweg(adresse, passt):
    assert bool(suche.SCHULWEG.search(suche.urllib.parse.unquote(adresse))) is passt


@pytest.mark.parametrize(("name", "passt"), [
    ("Schulwegeplan Nord", True), ("schul-weg-plan.pdf", True), ("Schulwegpl%C3%A4ne", True),
    ("Schulwegsicherungspläne der Grundschulen", True), ("Schulwegempfehlung_Schule.pdf", True),
    ("Schulwegflyer_24", True), ("Schulweghelfer gesucht", False),
    ("Schulweg-Tagebuch", False), ("Schulwegtraining", False),
])
def test_so_heissen_die_plaene(name, passt):
    assert bool(suche.PLAN.search(name)) is passt


def test_keine_kontaktdaten_in_den_funden():
    html = """<body><h1>Schulwegpläne</h1><p>Zum Schulwegplan der Schule Nord berät das Amt.
      Kontakt: Erika Muster, Telefon 0123</p>
      <a href="/schulwege/a?id=7">Erika Muster Detailansicht der Adresse anzeigen</a>
      <a href="/schulwege/nord.pdf">Nord</a></body>"""
    s = suche.lies_seite(STADT, Antwort(html, STADT + "/schulwegplaene"))
    assert [x["text"] for x in s.links] == ["Nord"]
    assert s.text == ["Schulwegpläne"] and "Muster" not in str(s)


def test_name_im_dateinamen():
    """Der Plan bleibt im Fund, der Link mit dem Namen nicht: Er führt nur noch zur Seite."""
    html = """<body><h1>Schulwegpläne</h1>
      <a href="/pdf/Schulwegplan%20Nord%20-%20Muster,%20Sabine.pdf">Nord - Muster, Sabine.pdf</a>
      <a href="/pdf/sued.pdf">Süd</a></body>"""
    s = suche.lies_seite(STADT, Antwort(html, STADT + "/schulwegplaene"))
    assert [(x["text"], x["url"]) for x in s.links] == [
        ("Nord - ….pdf", STADT + "/schulwegplaene"), ("Süd", STADT + "/pdf/sued.pdf")]
    assert "Sabine" not in str(s)


def test_zeile_wo_der_link_nichts_sagt():
    html = """<body><table><tr><td>1. Grundschule</td><td>Am Markt 1</td>
      <td><a href="/?download=7">Dokument herunterladen</a></td></tr></table></body>"""
    s = suche.lies_seite(STADT, Antwort(html, STADT + "/schulwege"), alle=True)
    assert s.links == [{"text": "Dokument herunterladen", "url": STADT + "/?download=7",
                        "zeile": "1. Grundschule | Am Markt 1 | Dokument herunterladen"}]


def test_seiten_lesen_und_links_folgen(netz):
    netz("", {
        STADT + "/schulen": """<body><a href="/schulen/nord">Nord</a><a href="/schulen/sued">Süd</a>
          <a href="/x">X</a><a href="https://www.facebook.com/sharer?u=schulweg">Teilen</a></body>""",
        STADT + "/schulen/nord": '<body><a href="/dl/1.pdf">Schulwegplan</a></body>'})
    s = suche.lies_seiten([STADT + "/schulen"], folgen="/schulen/", melde=lambda z: None)
    assert [(u.removeprefix(STADT), len(x.links), bool(x.fehler)) for u, x in s.items()] == [
        ("/schulen", 2, False), ("/schulen/nord", 1, False), ("/schulen/sued", 0, True)]


def test_geoportal_nur_am_link_zu_erkennen(netz):
    netz("", {
        STADT + "/": '<body><a href="https://gis.example/index.html">Schulwegkarte</a></body>',
        "https://gis.example/index.html": "<title>GeoPortal</title><body>Karte</body>"})
    f = suche.durchsuche(ziel(), pause=0)
    assert f.ergebnis == "treffer"
    assert [(s.titel, s.links) for s in f.seiten] == [("GeoPortal", [
        {"text": "Schulwegkarte", "url": "https://gis.example/index.html"}])]


def test_planliste_im_rahmen(netz):
    """Manche Portale zeigen ihre Liste nur in einem Rahmen."""
    netz("", {
        STADT + "/": f'<body><iframe src="{STADT}/liste/nord.html"></iframe></body>',
        STADT + "/liste/nord.html": """<body><a href="/dl/schulwegplan.pdf">Nord</a>
          <map><area href="/dl/sued_swp.pdf" alt="Süd"></map></body>"""})
    s = suche.lies_seiten([STADT + "/"], folgen="/liste/", melde=lambda z: None)
    assert s[STADT + "/"].links == [{"text": "(Rahmen)", "url": STADT + "/liste/nord.html"}]
    s = suche.lies_seiten([STADT + "/liste/nord.html"], melde=lambda z: None)
    assert [x["text"] for x in s[STADT + "/liste/nord.html"].links] == ["Nord", "Süd"]


def test_sitemap_lesen(netz):
    netz("", {
        STADT + "/sitemap.xml": f"<sitemapindex><sitemap><loc>{STADT}/seiten.xml</loc></sitemap>"
                                "</sitemapindex>",
        STADT + "/seiten.xml": f"<urlset><url><loc>{STADT}/orte/nord/?a=1&amp;b=2</loc></url>"
                               f"<url><loc><![CDATA[{STADT}/orte/sued/]]></loc></url></urlset>"})
    s = suche.lies_seiten([STADT + "/sitemap.xml"], melde=lambda z: None)
    assert [x["url"].removeprefix(STADT) for x in s[STADT + "/seiten.xml"].links] == [
        "/orte/nord/?a=1&b=2", "/orte/sued/"]


def test_wikidata():
    """Mehrere Zeilen je Schlüssel; der Name steht unter „de“ oder nur noch unter „mul“."""
    def z(schluessel, einwohner=None, web=None, **mehr):
        return {"schluessel": schluessel, "einwohner": einwohner, "web": web, **mehr}

    assert suche.lies_wikidata([
        z("03101000", "30000", "https://www.stadt.example/de/start", de="Musterstadt", mul="M"),
        z("03101000", "31000.0", "https://www.stadt.example", de="Musterstadt", mul="M",
          lage="Point(10.5 52.3)"),
        z("09184", "350000", mul="Südkreis", lage="POINT(11.7 48.1)"),
        z("071315001", web="ftp://alt.example"),
    ]) == {"03101000": ("Musterstadt", 31000, "https://www.stadt.example", (10.5, 52.3)),
           "09184": ("Südkreis", 350000, "", (11.7, 48.1)), "071315001": ("", 0, "", None)}


def test_aus_wikidata_nach_schluessel(monkeypatch):
    """Kreise haben fünf Ziffern, Gemeinden acht, Verbände und manche Gemeinden dort nur zwölf."""
    def sparql(abfrage):
        schluessel = {"P440": ["03357", "031"], "P439": ["03101000"],
                      "P1388": ["033575401000", "031010000000", "033575401012"]}
        eigenschaft = next(e for e in schluessel if f"wdt:{e} " in abfrage)
        return [{"schluessel": a, "de": a} for a in schluessel[eigenschaft]]

    monkeypatch.setattr(suche, "_sparql", sparql)
    assert set(suche.aus_wikidata()) == {"03357", "03101000", "033575401", "03357012"}


def test_jede_webseite_nur_einmal():
    def z(ags, webseite):
        return suche.Ziel(ags, ags, 100, None, webseite)

    verband = z("071315001", "https://www.verband.example/")
    dran, mit = suche.je_webseite(
        [z("07131001", "https://verband.example/gemeinden/a"), z("07131002", "https://b.example"),
         z("07131003", "https://www.b.example/c"), z("07131004", "")], [verband])
    assert [x.ags for x in dran] == ["07131002", "07131004"]
    assert [(f.ags, f.ergebnis, f.notiz) for f in mit] == [
        ("07131001", "mitgesucht", "Webseite wie 071315001"),
        ("07131003", "mitgesucht", "Webseite wie 07131002")]


@pytest.mark.parametrize(("text", "ja"), [
    ("Schul- und Radwegeplan", True), ("schul-und-radwegeplan", True), ("Schulradwegeplan", True),
    ("Gehwegeplan", True), ("Gehwegplatten", False), ("Schulen und Radwege", False),
    ("Fußwegeplanung", False), ("Schulstraße, Radwegeplan", False)])
def test_andere_namen(text, ja):
    assert bool(suche.PLAN.search(text)) == bool(suche.SCHULWEG.search(text)) == ja


def test_im_kreis():
    """Verband -> Gemeinde -> Verband: keiner von beiden ist durchsucht."""
    def z(ergebnis, wie=""):
        return {"ergebnis": ergebnis, "notiz": wie and f"Webseite wie {wie}"}
    protokoll = {"1": z("mitgesucht", "2"), "2": z("mitgesucht", "1"), "3": z("mitgesucht", "4"),
                 "4": z("nichts"), "5": z("treffer")}
    assert suche.im_kreis(protokoll) == {"1", "2"}


def seite(url, titel="", *links, text=()):
    return suche.Seite(url, titel, [{"text": t, "url": u} for t, u in links], list(text))


@pytest.mark.parametrize(("s", "gut", "links"), [
    # Ergebnisseite ohne Ergebnis: Das Wort steht nur im Suchfeld und in der Adresse
    (seite(STADT + "/en/?s=Schulwegplan", "Search Results for “Schulwegplan” – Stadt",
           ("Kontakt", STADT + "/id=7"), ("Deutsch", STADT + "/?s=Schulwegplan"),
           text=["Search Results for Schulwegplan. Nothing found."]), False, 0),
    # … und mit einem
    (seite(STADT + "/suche/?q=Schulwegplan", "Suche | Stadt",
           ("Seite 2", STADT + "/suche/?q=Schulwegplan&seite=2"),
           ("Mein Schulweg", STADT + "/index.php?id=12")), True, 1),
    # Die Suche hängt ihr Wort an jede Adresse
    (seite(STADT + "/kompostplatz?suche=Schulwegplan", "Kompostplatz"), False, 0),
    (seite(STADT + "/bildung/schulwegeplan?suche=Schulwegplan", "Schulen"), True, 0),
    # Teilen-Knöpfe
    (seite("https://www.addtoany.com/add_to/x?linkurl=" + STADT + "/?s=Schulwegplan"), False, 0),
    # Mustertexte der Länder, einer davon mit einem eigenen Plan
    (seite(STADT + "/leistung/schulwegsicherheit-248394107", "Schulwegsicherheit",
           ("Erlass Schulwegsicherung", "https://land.example/Downloads/erlass.pdf"),
           text=["Anhand von Schulwegplänen sind Gefahren reduzierte Wege"]), False, 1),
    (seite(STADT + "/bayern-260/schulwegplan-schulwegprogramm-erstellung", "Service",
           ("Schulwegdienste; Informationen", "https://www.bayernportal.de/lei/67")), False, 0),
    (seite(STADT + "/leistung/260", "Schulwegplan, Schulwegprogramm; Erstellung",
           ("Schulwegplan Nord", STADT + "/nord.pdf")), True, 1),
    # Eine Straße, die Schulweg heißt
    (seite(STADT + "/hort", "Kinderhort", ("Karte", "https://www.google.de/maps/dir//Schulweg+4,+Ort"),
           ("Schulweg 4, Nordstadt", STADT + "/hort?id=3")), False, 2),
    (seite(STADT + "/hort", "Kinderhort", ("Schulweg 1.pdf", STADT + "/id=3"),
           ("Schulweg 2022", STADT + "/id=4")), True, 2),
    # Was von selbst vom Schulweg redet
    (seite(STADT + "/id=5", "Sicherer Schulweg"), True, 0),
    (seite(STADT + "/id=5", "Kinder", text=["Den Schulwegplan gibt es im Rathaus."]), True, 0),
    (seite(STADT, "(Dateien aus Sitemap oder Suche)", ("", STADT + "/Schulweg.pdf")), True, 1),
])
def test_brauchbar(s, gut, links):
    assert (suche.brauchbar(s), len(s.links)) == (gut, links)


def test_klickzaehler_verraet_sein_ziel():
    ziel = json.dumps({"search": "U2NodWx3ZWc=", "target": "/index.php?ModID=6&amp;FID=1.2.1"})
    zaehler = f"{STADT}/output/vt_stats.php?query={base64.b64encode(ziel.encode()).decode()}"
    assert dokument._ohne_zaehler(zaehler) == STADT + "/index.php?ModID=6&FID=1.2.1"
    for anders in (STADT + "/output/vt_stats.php?query=kaputt", STADT + "/a?query=eyJ9"):
        assert dokument._ohne_zaehler(anders) == anders


@pytest.fixture
def zwei_staedte(tmp_path):
    """Pfade mit einer Liste aus zwei Kommunen."""
    pfade = Pfade(pipeline=tmp_path, repo=tmp_path)
    suche.schreibe_liste(pfade, [suche.Ziel(ags, ags, 30000, None, STADT)
                                 for ags in ("03101000", "03102000")])
    return pfade


def test_protokoll_waechst_und_funde_liegen_je_kommune(zwei_staedte):
    pfade = zwei_staedte
    funde = pfade.suche / "funde"
    link = {"text": "Schulwegplan", "url": STADT + "/plan.pdf"}
    a = suche.Fund("03101000", "A", 30000, STADT, "treffer", "sitemap", "2026-12-29",
                   [STADT + "/x"], [suche.Seite(STADT + "/x", links=[dict(link)])])
    b = suche.Fund("03102000", "B", 50000, STADT, gesucht="2026-12-29")
    suche.schreibe_funde(pfade, [a])
    suche.schreibe_funde(pfade, [b])
    p = suche.lies_protokoll(pfade)
    assert list(p) == ["03102000", "03101000"]  # der Größe nach
    assert (p["03101000"]["links"], p["03102000"]["ergebnis"]) == ("1", "nichts")
    fund = json.loads((funde / "03101000.json").read_text("utf-8"))
    assert fund["seiten"][0]["links"] == [link]
    a.adressen = [STADT + "/aktuelles/erika-beispiel-hoert-auf.html", STADT + "/y"]
    suche.schreibe_funde(pfade, [a])  # keine Namen, auch nicht in Adressen
    assert suche.lies_protokoll(pfade)["03101000"]["url"] == STADT + "/y"
    a.ergebnis = "nicht_erreichbar"
    suche.schreibe_funde(pfade, [a])  # keine Antwort heißt nicht, dass der Plan weg ist
    assert suche.lies_protokoll(pfade)["03101000"]["ergebnis"] == "treffer"
    assert (funde / "03101000.json").exists()
    a.ergebnis = "nichts"
    suche.schreibe_funde(pfade, [a])  # beim nächsten Mal weg: der alte Fund verschwindet
    assert not (funde / "03101000.json").exists()


def test_aufgeloeste_gemeinden_fallen_heraus(zwei_staedte):
    s = suche.Seite(STADT + "/x", links=[{"text": "Schulwegplan", "url": STADT + "/plan.pdf"}])
    suche.schreibe_funde(zwei_staedte, [suche.Fund(
        ags, ags, 30000, STADT, "treffer", "sitemap", "2026-12-29", [STADT + "/x"], [s])
        for ags in ("03101000", "03102000")])
    suche.schreibe_liste(zwei_staedte, suche.lies_liste(zwei_staedte)[:1])
    suche.schreibe_funde(zwei_staedte, [])
    assert list(suche.lies_protokoll(zwei_staedte)) == ["03101000"]
    assert [p.stem for p in (zwei_staedte.suche / "funde").iterdir()] == ["03101000"]


def test_vor_dem_veroeffentlichen_fallen_namen_auf(zwei_staedte):
    pfade, ordner = zwei_staedte, zwei_staedte.suche
    s = suche.Seite(STADT + "/x", links=[{"text": "Schulwegplan", "url": STADT + "/plan.pdf"}])
    suche.schreibe_funde(pfade, [suche.Fund(
        "03101000", "A", 30000, STADT, "treffer", "sitemap", "2026-12-29", [STADT + "/x"], [s])])
    (ordner / "schulen").mkdir()
    schule = {"osm": "way/1", "seiten": [{"url": STADT, "titel": "", "text": [], "links": []}]}
    (ordner / "schulen" / "NI.json").write_text(suche._json([schule]), "utf-8")
    assert suche.nennt_personen(ordner) == []
    schule["seiten"][0]["text"] = ["Den Schulwegplan stellte Erika Beispiel vor."]
    (ordner / "schulen" / "NI.json").write_text(suche._json([schule]), "utf-8")
    protokoll = ordner / "protokoll.csv"
    protokoll.write_text(protokoll.read_text("utf-8").replace(
        STADT + "/x", STADT + "/aktuelles/erika-beispiel-hoert-auf.html"), "utf-8")
    assert suche.nennt_personen(ordner) == ["schulen/NI.json", "protokoll.csv: 03101000"]


def test_veroeffentlicht_werden_seiten_und_links_aber_keine_auszuege(zwei_staedte, tmp_path):
    intern, oeffentlich = zwei_staedte.suche, tmp_path / "oeffentlich"
    s = suche.Seite(STADT + "/x", "Schulwegplan", text=["Schulwegplan von Seltener Name."],
                    links=[{"text": "Schulwegplan", "url": STADT + "/plan.pdf", "zeile": "Name"}])
    suche.schreibe_funde(zwei_staedte, [suche.Fund(
        "03101000", "A", 30000, STADT, "treffer", "sitemap", "2026-12-29", [STADT + "/x"], [s])])
    protokoll = intern / "protokoll.csv"  # aus der Zeit vor einem strengeren Filter
    protokoll.write_text(protokoll.read_text("utf-8").replace("/x", "/foto_schulweg.jpg"), "utf-8")
    # Fund, Protokoll, Liste der Kommunen, Webseiten der Schulen
    assert suche.funde_oeffentlich(intern, oeffentlich) == 4
    fund = json.loads((oeffentlich / "funde" / "03101000.json").read_text("utf-8"))
    assert fund["seiten"] == [{"url": STADT + "/x", "titel": "Schulwegplan", "links": [
        {"text": "Schulwegplan", "url": STADT + "/plan.pdf"}]}]
    assert "Name" not in str(fund) and "adressen" not in fund
    assert suche.nennt_personen(oeffentlich) == []


def test_ohne_schule_bleibt_intern(tmp_path):
    """Webseiten ohne Land sind keiner Schule zugeordnet, der Ort aus dem Impressum ist Notiz."""
    ordner = tmp_path / "suche" / "schulen"
    ordner.mkdir(parents=True)
    fund = {"osm": "web/a.de", "name": "A", "ort": "72135 Musterstadt", "seiten": [
        {"url": STADT, "titel": "", "text": [], "links": [
            {"text": "Plan | Beispiel (Büro) Plan", "url": STADT + "/vortrag.pdf"},
            {"text": "Plan - KUERZEL - 2024.pdf", "url": STADT + "/plan.pdf"},
            {"text": "Schulwegplan", "url": STADT + "/kuerzel-2024-schulwegplan-in-bearbe.pdf"},
            {"text": "Downloads", "url": STADT + "/downloads/.env"}]}]}
    for name in (".json", "BW.json"):
        (ordner / name).write_text(json.dumps([fund]), "utf-8")
    (ordner / "protokoll.csv").write_text(
        "osm;land;ergebnis\nweb/a.de;BW;treffer\nweb/partei.de;;treffer\n", "utf-8")
    ziel = tmp_path / "ziel"
    assert suche.funde_oeffentlich(tmp_path / "suche", ziel) == 2
    assert not (ziel / "schulen" / ".json").exists()
    assert "partei" not in (ziel / "schulen" / "protokoll.csv").read_text("utf-8")
    fund = json.loads((ziel / "schulen" / "BW.json").read_text("utf-8"))[0]
    assert "ort" not in fund
    assert fund["seiten"][0]["links"] == [{"text": "Plan", "url": STADT + "/vortrag.pdf"},
                                          {"text": "", "url": STADT + "/plan.pdf"},
                                          {"text": "Schulwegplan", "url": STADT}]


def test_protokoll_im_repo_nennt_keine_personen(tmp_path):
    (tmp_path / "protokoll.csv").write_bytes((Pfade().suche / "protokoll.csv").read_bytes())
    assert suche.nennt_personen(tmp_path) == []


def test_gelesene_seiten_ohne_die_mit_namen(tmp_path):
    pfade = Pfade(pipeline=tmp_path, repo=tmp_path)
    suche.schreibe_seiten(pfade, {u: suche.Seite(u, "Schulwege") for u in (
        STADT + "/schulwege.html", STADT + "/aktuelles/erika-beispiel-hoert-auf.html")})
    assert list(json.loads((tmp_path / "suche" / "seiten.json").read_text("utf-8"))) == [
        STADT + "/schulwege.html"]


def test_auszug():
    """Nur der Satz um den Plan, auch wo die Seite Wörter aneinanderklebt."""
    assert suche.auszug("Rektorin Erika BeispielPläneSchulwegplan der Schule NordMensa") == (
        "Schulwegplan der Schule Nord")
    assert suche.auszug("Willkommen! Hier ist der Schulwegplan. Viele Grüße Erika Beispiel") == (
        "Hier ist der Schulwegplan.")
    lang = "Vorspann " * 30 + "unser Schulwegplan für alle " + "Nachspann " * 30
    kurz = suche.auszug(lang)
    assert kurz.startswith("Vorspann") and kurz.endswith("Nachspann") and len(kurz) < 200
    assert suche.auszug(kurz) == kurz
    assert suche.auszug("Stand: 28.09.2026") == "Stand: 28.09.2026"
    # Der Vorname liegt schon außerhalb: Der Nachname bleibt trotzdem nicht stehen
    lang = f"Gestern stellte Erika Beispiel {'und viele andere ' * 5}den Schulwegplan vor."
    assert "Beispiel" not in suche.auszug(lang) and "Schulwegplan vor." in suche.auszug(lang)


def test_ohne_namen():
    """Was in den Funden liegt, ist öffentlich: keine Beschäftigten, keine Menüs."""
    seiten = [{"url": "https://stadt.example/schulwege", "titel": "Schulwegpläne", "fehler": "",
               "text": ["Der Schulwegplan liegt aus. Ansprechpartnerin: Erika Beispiel"],
               "links": [
                   {"text": "Beispiel, Erika", "url": "https://stadt.example/amt32"},
                   {"text": "Teilen", "url": "https://stadt.example/teilen"},
                   {"text": "Schulwegplan Nord", "url": "https://stadt.example/nord.pdf",
                    "zeile": "Schulwegplan Nord, Auskunft Erika Beispiel, Tel. 0123"},
                   {"text": "Süd", "url": "https://stadt.example/S%C3%BCd%20-%20Beispiel,%20Erika.pdf"},
                   {"text": "Übersicht", "url": "https://geoportal.example/x"}]}]
    neu = suche.ohne_namen(seiten)
    assert "Beispiel" not in str(neu) and "Erika" not in str(neu)
    assert neu[0]["text"] == ["Der Schulwegplan liegt aus."]
    assert [(x["text"], x["url"].rsplit("/", 1)[-1]) for x in neu[0]["links"]] == [
        ("Schulwegplan Nord", "nord.pdf"), ("Süd", "schulwege"), ("Übersicht", "x")]
    assert suche.ohne_namen(neu) == neu
