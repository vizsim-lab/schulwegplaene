"""Plandateien vorprüfen: Was ist dran, was ist doppelt oder tot, für welche Schule?"""

import csv

import pytest
from test_daten import pdf

from schulwegplaene import abruf, vorpruefung
from schulwegplaene.config import Pfade
from schulwegplaene.verorten import Kandidat
from schulwegplaene.vorpruefung import Datei

SCHULEN = [Kandidat("way/1", ("Schillerschule",), 9.0, 48.0),
           Kandidat("way/2", ("Grundschule am Rathaus",), 9.0, 48.0),
           Kandidat("way/3", ("Grundschule Muster",), 9.0, 48.0)]


@pytest.mark.parametrize(("name", "text", "erwartet"), [
    ("Schulwegplan_Schillerschule_2024.pdf", "", ["way/1"]),
    ("SchulwegplanSchillerschule.pdf", "", ["way/1"]),
    ("Schulwegplan.pdf", "Schulwegplan der Schiller-Grundschule", ["way/1"]),
    ("Schulwegplan.pdf", "Rathaus Schillerstraße Marktplatz", []),
    ("Schulwegplan_Muster.pdf", "", []),  # der Name der Gemeinde sagt nichts
])
def test_schulen_im(name, text, erwartet):
    assert vorpruefung.schulen_im(name, text, SCHULEN, "Muster") == erwartet


class Antwort:
    def __init__(self, inhalt, status=200):
        self.content, self.status_code, self.headers = inhalt, status, {"Content-Type": "text/html"}


@pytest.fixture
def besuch(monkeypatch):
    netz = {}

    class Besuch:
        def __init__(self, **_):
            pass

        def hole(self, url, **_):
            if url not in netz:
                raise abruf.Netzfehler("keine Antwort")
            return netz[url]

    monkeypatch.setattr(vorpruefung, "Besuch", Besuch)
    monkeypatch.setattr(vorpruefung, "lies_liste", lambda _: [])
    monkeypatch.setattr(vorpruefung, "alle_schulen", lambda _: [])
    monkeypatch.setattr(abruf, "auch_fuer", lambda _: None)
    return netz


def test_pruefe(besuch, tmp_path):
    a = "https://a.example/"
    plan = pdf(["Schulwegplan", "Stand: Mai 2024"], "/CreationDate(D:20240512)")
    besuch |= {a + "eins.pdf": Antwort(plan), a + "zwei.pdf": Antwort(plan),
               a + "weg.pdf": Antwort(b"", 404), a + "seite.pdf": Antwort(b"<html>")}
    namen = ("eins", "zwei", "weg", "seite", "stumm")
    dateien = {d.url[len(a):-4]: d for d in vorpruefung.pruefe(
        Pfade(pipeline=tmp_path), [Datei(f"{a}{n}.pdf") for n in namen], lambda _: None)}
    assert [dateien[n].ergebnis for n in namen] == ["gut", "gut", "tot", "keine_datei", "offen"]
    assert dateien["eins"].abdruck == dateien["zwei"].abdruck
    assert dateien["eins"].erzeugt == "2024-05-12" and dateien["eins"].seiten == 1
    assert dateien["eins"].stellen == ["Stand: Mai 2024"]


def test_kandidaten(tmp_path, monkeypatch):
    pfade = Pfade(pipeline=tmp_path)
    (tmp_path / "suche" / "spuren").mkdir(parents=True)
    zeilen = [("08111000", "stadt.example", "https://stadt.example/Schulwegplan_Nord.pdf"),
              ("08111000", "stadt.example", "https://www.stadt.example/Schulwegplan_Nord.pdf"),
              ("08111000", "stadt.example", "https://stadt.example/schulwegplaene/Sued.pdf"),
              ("08111000", "stadt.example", "https://stadt.example/Radwegeplan.pdf"),
              ("way/1", "nordschule.example", "https://nordschule.example/Radwegeplan.pdf"),
              ("way/1", "nordschule.example", "https://nordschule.example/Elternbrief-Schulwegplan.pdf"),
              ("", "zeitung.example", "https://zeitung.example/Schulwegplan.pdf")]
    with (tmp_path / "suche" / "spuren" / "adressen.csv").open("w", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(("wem", "host", "url", "lauf"))
        w.writerows((*z, "CC-MAIN-2026-47") for z in zeilen)
    monkeypatch.setattr(vorpruefung, "alle_schulen", lambda _: [
        Kandidat("way/1", ("Nordschule",), 9.0, 48.0, ars="081110000000")])
    monkeypatch.setattr(vorpruefung, "plaene", lambda _: [])
    monkeypatch.setattr(vorpruefung, "kommunen", lambda _: {})
    monkeypatch.setattr(vorpruefung, "lies_liste", lambda _: [])
    raus = {d.url.rsplit("/", 1)[-1]: d for d in vorpruefung.kandidaten(pfade)}
    assert list(raus) == ["Schulwegplan_Nord.pdf", "Sued.pdf", "Radwegeplan.pdf"]
    assert raus["Radwegeplan.pdf"].osm == "way/1" and raus["Radwegeplan.pdf"].ags == "08111000"
