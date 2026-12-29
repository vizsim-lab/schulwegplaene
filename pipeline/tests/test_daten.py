"""Datum aus Plänen: Textstellen, Metadaten, Fehler ohne Abbruch."""

import pytest

from schulwegplaene import abruf, daten
from schulwegplaene.config import Pfade, Plan


def pdf(zeilen: list[str], info: str = "") -> bytes:
    """Ein kleines PDF mit Text (Latin-1), ohne Querverweistabelle – das repariert der Leser."""
    text = "BT /F1 12 Tf 40 700 Td " + " ".join(
        f"({z}) Tj 0 -20 Td" for z in (z.replace("(", r"\(").replace(")", r"\)") for z in zeilen))
    strom = (text + " ET").encode("latin-1")
    return b"".join([
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n",
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n",
        b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R",
        b"/Resources<</Font<</F1 5 0 R>>>>>>endobj\n",
        b"4 0 obj<</Length %d>>stream\n" % len(strom), strom, b"\nendstream endobj\n",
        b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>endobj\n",
        f"6 0 obj<<{info}>>endobj\n".encode(), b"trailer<</Root 1 0 R/Info 6 0 R>>\n%%EOF"])


@pytest.mark.parametrize("text, teil", [
    ("Schulwegplan\nStand: 05/2026\nMaßstab", "Stand: 05/2026"),
    ("Herausgeber: Stadt Muster, Referat Schule, September 2025", "September 2025"),
    ("© Stadt Muster, Mai 2026", "© Stadt Muster, Mai 2026"),
    ("Erstellt im Juni 2023 vom Amt", "Erstellt im Juni 2023"),
    ("Stand der Bearbeitung\n12.03.24", "Stand der Bearbeitung 12.03.24"),
    ("gültig im Schuljahr 2026/27", "Schuljahr 2026/27"),
])
def test_stellen(text, teil):
    assert any(teil in s for s in daten.stellen(text)), daten.stellen(text)


@pytest.mark.parametrize(("text", "teil"), [
    ("Erstellt am: 19.09.2023\nErstellt von: Erika Muster", "Erstellt am: 19.09.2023"),
    ("Kontakt: Erika Muster, Stand: Mai 2026", "Stand: Mai 2026"),
    ("Erstellt von Erika Muster, 12.03.2024", "12.03.2024"),
])
def test_ohne_namen_von_beschaeftigten(text, teil):
    gefunden = daten.stellen(text)
    assert any(teil in s for s in gefunden), gefunden
    assert "Erika" not in str(gefunden) and "Muster" not in str(gefunden)


def test_keine_stelle_ohne_datum():
    assert daten.stellen("Buslinie 2020\nTelefon 0123 2019\nStand der Feuerwehr") == []


def test_pdf_datum():
    assert daten._pdf_datum("D:20250912083000+02'00'") == "2025-09-12"
    assert daten._pdf_datum("D:19700101000000") == ""
    assert daten._pdf_datum(None) == ""


def test_lies_pdf():
    roh = pdf(["Schulwegplan Grundschule Nord", "Stand: Mai 2026"],
              "/CreationDate(D:20260512)/Author(Erika Muster)")
    b = daten.lies_pdf(roh, daten.Blick("x:nord", "https://example.org/a.pdf"))
    assert (b.erzeugt, b.fehler) == ("2026-05-12", "")
    assert any("Mai 2026" in s for s in b.stellen)
    assert "Erika" not in str(b)


class Antwort:
    def __init__(self, inhalt, kopf=None):
        self.content, self.headers = inhalt, kopf or {}


def test_fehler_halten_den_lauf_nicht_auf(monkeypatch):
    seiten = {"a": Antwort(pdf(["Stand 2024"]), {"Last-Modified": "Mon, 05 Aug 2024 10:00:00 GMT"}),
              "b": Antwort(b"<html>", {"Content-Type": "text/html"}), "c": Antwort(b"%PDF-kaputt")}

    class Besuch:
        def __init__(self, **_):
            pass

        def hole(self, url, timeout=0):
            if url.endswith("d"):
                raise abruf.Gesperrt("robots.txt sperrt")
            return seiten[url[-1]]

    monkeypatch.setattr(daten, "Besuch", Besuch)
    monkeypatch.setattr(abruf, "auch_fuer", lambda k: None)
    plaene = [Plan("x", (n,), "", "", None, None, f"https://example.org/{n}", True) for n in "abcd"]
    b = daten.lies_alle(plaene, melde=lambda z: None)
    assert [bool(x["fehler"]) for x in b] == [False, True, True, True]
    assert (b[0]["geaendert"], b[0]["stellen"]) == ("2024-08-05", ["Stand 2024"])


def test_datum_der_datei_eintragen(tmp_path):
    """Nur wo es kein besseres Datum gibt."""
    (tmp_path / "config/kommunen").mkdir(parents=True)
    (tmp_path / "config/plaene").mkdir()
    (tmp_path / "config/kommunen/NI.yaml").write_text("""
- {code: x, ags: "03101000", name: X, lage: [10.5, 52.3], zugang: plaene_online, robots: erlaubt,
   recherche: 2026-12-29, basis: "https://example.org/", hinweis: Test}
""", "utf-8")
    csv = tmp_path / "config/plaene/x.csv"
    csv.write_text("""schule;zusatz;adresse;stand;stand_aus;datei;osm
Nord;;;;;nord.pdf;
Süd;;;2025-07;upload;sued.pdf;way/1
Ost;;;2025;plan;ost.pdf;
West;;;;;west.pdf;
""", "utf-8")
    pfade = Pfade(pipeline=tmp_path, repo=tmp_path)
    blicke = [{"url": f"https://example.org/{n}.pdf", "erzeugt": tag} for n, tag in (
        ("nord", "2026-05-19"), ("sued", "2025-06-30"), ("ost", "2026-01-01"), ("west", ""))]
    assert daten.trage_ein(pfade, blicke) == 2
    assert csv.read_text("utf-8").splitlines()[1:] == [
        "Nord;;;2026-05-19;datei;nord.pdf;", "Süd;;;2025-06-30;datei;sued.pdf;way/1",
        "Ost;;;2025;plan;ost.pdf;", "West;;;;;west.pdf;"]
