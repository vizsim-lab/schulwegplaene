"""Links der Karte prüfen: tote Links, Webseiten statt Dateien, Sperren."""

import pytest

from schulwegplaene import abruf, links
from schulwegplaene.config import Kommune, Plan

SEITE = "https://www.muster.example"


class Antwort:
    def __init__(self, status=200, inhalt=b"", art="text/html"):
        self.status_code, self.inhalt, self.headers = status, inhalt, {"Content-Type": art}

    def iter_content(self, n):
        yield self.inhalt[:n]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


@pytest.fixture
def antworten(monkeypatch):
    """antworten({Adresse: Antwort oder Fehler, auch mehrere nacheinander}) -> geholte Adressen"""

    def f(seiten):
        geholt = []

        def hole(url, **k):
            geholt.append(url)
            a = seiten[url]
            a = a.pop(0) if isinstance(a, list) else a
            if isinstance(a, Exception):
                raise a
            return a

        monkeypatch.setattr(abruf, "hole", hole)
        monkeypatch.setattr(abruf, "_WEITERE", [])
        return geholt

    return f


def kommune(**k):
    return Kommune("muster", "09999999", "Muster", "BY", (11.0, 48.0), "plaene_online",
                   "2026-01-01", "erlaubt", "–", **k)


def plan(schule, link, direkt=True):
    return Plan("muster", (schule,), "", "", None, None, link, direkt)


def test_sammle_nennt_jeden_link_einmal():
    alle = links.sammle([kommune(liste=SEITE + "/liste")], [
        plan("GS Nord", SEITE + "/alle.pdf"), plan("GS Süd", SEITE + "/alle.pdf"),
        plan("GS Ost", SEITE + "/liste", direkt=False),
        plan("GS West", "https://umap.example/map/west_1")])
    assert [(x.url, x.datei, x.plaene) for x in alle] == [
        (SEITE + "/liste", False, 1), (SEITE + "/alle.pdf", True, 2),
        ("https://umap.example/map/west_1", False, 1)]


@pytest.mark.parametrize(("antwort", "datei", "ergebnis"), [
    (Antwort(inhalt=b"%PDF-1.7", art="application/octet-stream"), True, "gut"),
    (Antwort(inhalt=b"\xff\xd8\xff", art=""), True, "gut"),
    (Antwort(inhalt=b"\xd0\xcf\x11", art="application/msword"), True, "gut"),
    (Antwort(inhalt=b"<html>"), True, "keine_datei"),
    (Antwort(inhalt=b"<html>"), False, "gut"),
    (Antwort(404), True, "tot"),
    (Antwort(410), False, "tot"),
    (Antwort(503), True, "offen"),
    (Antwort(403), True, "offen"),
    (abruf.requests.ConnectTimeout("x"), True, "offen"),
])
def test_ergebnis(antworten, antwort, datei, ergebnis):
    antworten({SEITE + "/a": antwort})
    x, = links.pruefe([links.Link("muster", SEITE + "/a", datei)], pause=0)
    assert x.ergebnis == ergebnis


def test_zweiter_versuch_nur_fuer_offene(antworten):
    geholt = antworten({
        SEITE + "/a": [Antwort(503), Antwort(inhalt=b"%PDF")],
        SEITE + "/b": Antwort(inhalt=b"%PDF"),
        SEITE + "/c": abruf.Gesperrt("robots.txt sperrt")})
    alle = links.pruefe([links.Link("muster", f"{SEITE}/{x}", True) for x in "abc"], pause=0)
    assert [x.ergebnis for x in alle] == ["gut", "gut", "offen"]
    assert [u[-1] for u in geholt] == ["a", "b", "c", "a"]


def test_bericht_nennt_kommune_zahl_und_grund():
    x = links.Link("muster", SEITE + "/a.pdf", True, 3, "tot", "Status 404")
    assert str(x) == f"tot: muster (3 Pläne) {SEITE}/a.pdf – Status 404"
