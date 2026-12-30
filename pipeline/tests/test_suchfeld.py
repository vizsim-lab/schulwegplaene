"""Die Suche von Webseiten fragen: Formulare, Schnittstellen, Suchseiten."""

import base64
import json

import lxml.html
import pytest

from schulwegplaene import suchfeld
from schulwegplaene.suche import aus_der_suche

STADT = "https://www.stadt.example"
SEITE = f"{STADT}/schule"


class Antwort:
    headers = {"Content-Type": "text/html; charset=utf-8"}

    def __init__(self, inhalt: str, url: str):
        self.content, self.url = inhalt.encode(), url

    def json(self):
        return json.loads(self.content)


def frage(startseite: str, antworten: dict[str, str]):
    """(Treffer, gestellte Fragen) – `antworten` je Adresse"""
    gefragt = []

    def hole(url, daten=None, kopf=None):
        gefragt.append((url, daten))
        if url not in antworten:
            raise suchfeld.abruf.requests.HTTPError(f"404 {url}")
        return Antwort(antworten[url], url)

    doc = lxml.html.fromstring(startseite)
    doc.make_links_absolute(STADT + "/")
    return suchfeld.frage(hole, doc, startseite, STADT + "/", "Schulwegplan"), gefragt


ERGEBNIS = f"""<nav><a href="{STADT}/menue">Schulwegplan-Menü</a></nav>
  <ul><li><h3><a href="{SEITE}">Grundschule</a></h3><p>Hier steht der Schulwegplan.</p></li>
  <li><header><a href="{STADT}/bad">Freibad</a></header><p>Öffnungszeiten</p></li></ul>"""


@pytest.mark.parametrize(("startseite", "adresse", "daten"), [
    # GET, POST mit versteckten Feldern, schema.org, WordPress
    ('<form action="/suche"><input name="q"></form>', "/suche?q=Schulwegplan", None),
    ('<form action="/suche" method="post"><input type="hidden" name="id" value="7">'
     '<input name="tx_indexedsearch_pi2[search][sword]"></form>', "/suche",
     {"id": "7", "tx_indexedsearch_pi2[search][sword]": "Schulwegplan"}),
    ('<script>{"urlTemplate":"https:\\/\\/www.stadt.example\\/find?x={search_term_string}"}'
     '</script>', "/find?x=Schulwegplan", None),
    ('<link href="/wp-content/x.css">', "/?s=Schulwegplan", None),
])
def test_suche_mit_ergebnisseite(startseite, adresse, daten):
    treffer, gefragt = frage(startseite, {STADT + adresse: ERGEBNIS})
    assert gefragt == [(STADT + adresse, daten)]
    assert [(t.url, t.titel) for t in treffer] == [(SEITE, "Grundschule"),
                                                   (STADT + "/bad", "Freibad")]
    assert "Hier steht der Schulwegplan" in treffer[0].text
    assert "Schulwegplan" not in treffer[1].text


def test_eigene_suchseite():
    treffer, gefragt = frage('<a href="/service/suche">Suche</a>', {
        STADT + "/service/suche": '<form><input name="suchbegriff"></form>',
        STADT + "/service/suche?suchbegriff=Schulwegplan": ERGEBNIS})
    assert len(gefragt) == 2 and treffer[0].url == SEITE


def test_gufi_und_ionas():
    gufi = STADT + "/search/api/search?pool=website"
    treffer, gefragt = frage(f"<script>Gufi({{search: '{gufi}'}})</script>", {gufi: json.dumps(
        {"results": [{"id": "1", "source": {"title": "Grundschule", "url": SEITE, "description":
                                            "Der <mark>Schulwegplan</mark> als PDF"}}]})})
    assert treffer == [(SEITE, "Grundschule", "1 Grundschule Der Schulwegplan als PDF")]
    assert json.loads(gefragt[0][1])["query"] == "Schulwegplan"

    start = '<x-search config=\'{"url":"{contextPath}/:sa2-search/{currentPath}"}\'></x-search>'
    wunsch = []

    def hole(url, **_):
        wunsch.append(json.loads(base64.b64decode(url.split("?query=")[1].replace("%3D", "="))))
        return Antwort(json.dumps(
            {"items": [{"name": "Schulwegplan.pdf", "self": {"webUrl": SEITE}}]}), url)

    doc = lxml.html.fromstring(start)
    assert suchfeld.frage(hole, doc, start, STADT + "/", "Schulwegplan")[0].url == SEITE
    assert wunsch[0]["query"] == "Schulwegplan"


@pytest.mark.parametrize("startseite", [
    '<form method="post" action="/login"><input name="search"><input type="password" name="p">'
    '</form>',
    '<form method="post" action="https://andere.example/suche"><input name="suche"></form>',
    "<p>Keine Suche</p>",
])
def test_was_keine_suche_ist(startseite):
    assert frage(startseite, {}) == (None, [])


def test_gesperrte_suche_bleibt_zu():
    def hole(url, **_):
        raise suchfeld.abruf.Gesperrt("robots.txt")

    doc = lxml.html.fromstring('<form action="/suche"><input name="q"></form>')
    assert suchfeld.frage(hole, doc, "", STADT + "/", "Schulwegplan") is None


def test_was_die_treffer_sagen():
    T = suchfeld.Treffer
    nennt, vage, andere = aus_der_suche([
        T(STADT + "/dok/schulwegplan.pdf", "Download"), T(SEITE, "Schulweg"),
        T(STADT + "/gs", "Grundschule", "Grundschule Dort liegt der Schulwegplan aus."),
        T(STADT + "/kontakt", "Kontakt", "Ihre Suche nach „Schulwegplan“ ergab nichts. Kontakt"),
        T(STADT + "/suche?seite=2", "2", "Schulwegplan"), T(STADT + "/", "Start", "Schulwegplan"),
    ], STADT + "/")
    assert list(nennt) == [STADT + "/dok/schulwegplan.pdf", SEITE]
    assert vage == {STADT + "/gs": "Grundschule | Grundschule Dort liegt der Schulwegplan aus."}
    assert andere == [STADT + "/kontakt"]
