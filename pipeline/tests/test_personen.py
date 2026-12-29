"""Namen einzelner Beschäftigter bleiben aus den Funden heraus, Schulnamen bleiben drin."""

import pytest

from schulwegplaene import personen


@pytest.mark.parametrize(("text", "nennt"), [
    ("https://stadt.example/205 - Schulwegplan Nord - Muster, Sabine.pdf", True),
    ("Schulwegplan von Thomas Beispiel", True), ("https://stadt.example/Muster-staff1010", True),
    ("Schulwegplan Thomas Mann Schule", False), ("Schulwegplan Thomas-Mann-Schule.pdf", False),
    ("Schulwegplan Grundschule Nord, Musterstadt", False),
    ("Schulwegplan Sankt Martin Grundschule", False), ("Schulwegplan Peter Beispiel", True),
    ("https://stadt.example/schulwegplan-ulrich-schule.pdf", False),
    ("Schulwegeplan Grundschule Theodor Beispiel.pdf", False),
    ("Schulwegplan Erich Beispiel-Schule", False), ("Peter Beispiel-Muster", True),
    ("Schulwegplan Grundschule St. Johannes Musterdorf", False),
    ("Schulwegplan Hermann Beispiel Grund- und Mittelschule", False),
    ("Schulleitung Erika Beispiel", True), ("https://nord.example/Dateien/Erika/swp.pdf", True),
    ("https://nord.example/mail/e.muster@nord.example/swp.pdf", True),
    # klein geschrieben, wie in Adressen üblich
    ("https://nord.example/aktuelles/erika-beispiel-hoert-als-schulweghelferin-auf.html", True),
    ("https://nord.example/bilder/radverkehr_erika_beispiel.jpg", True),
    ("https://nord.example/dateien/Erika.Beispiel_260615.pdf", True),
    ("https://nord.example/schulwegplaene/03_erika_beispiel_2025.pdf", False),
    ("https://nord.example/erika-beispiel-schule/schulweg.html", False),
    ("https://nord.example/dateien/erika-beispiel-schulweg.pdf", False),
    ("https://www.erika-beispiel.example/schulweg/", False),
    ("https://nord.example/verkehr/baustelle-erika-beispiel-strasse.html", False),
])
def test_nennt(text, nennt):
    assert personen.nennt(text) is nennt


@pytest.mark.parametrize(("adresse", "nennt"), [
    ("/bilder/Rektorin_Frau_Muster.jpg", True), ("/bilder/Buergermeister_Beispiel.jpg", True),
    ("/aktuelles/frau-muster-geht.html", True), ("/dok/Herr_Dr_Muster.pdf", True),
    ("/alt/E._Muster/der_sichere_Schulweg.pdf", True), ("/bild-as-mit-ob-muster-.jpg", True),
    ("/schulen/Frau-Holle-Schule/plan.pdf", False), ("/frauenbeauftragte.html", False),
    ("/Buergermeister-Muster-Strasse.pdf", False), ("/Bürgermeister-Muster-Schule/", False),
    ("/buergermeister-uebergibt-schulwegplan", False), ("/der-herr-der-ringe", False),
    ("/wissen-ob-der-weg-sicher-ist", False), ("/plaene/GS_St._Anna_Schulwegplan.pdf", False),
])
def test_anrede_und_amt_in_adressen(adresse, nennt):
    assert personen.nennt("https://www.stadt.example" + adresse) is nennt


def test_ohne():
    assert personen.ohne("Zum Schulwegplan berät das Amt. Telefon 0123") == (
        "Zum Schulwegplan berät das Amt. ")
    assert personen.ohne("Schulwegplan beim Amt 0123/456789 holen") == "Schulwegplan beim Amt "
    assert personen.ohne("Schulwegplan Nord, Muster, Sabine") == "Schulwegplan Nord, …"
    assert personen.ohne("Plan der Thomas Mann Schule") == "Plan der Thomas Mann Schule"
    assert personen.ohne("Plan der Grundschule Thomas Beispiel, Leitung Erika Beispiel") == (
        "Plan der Grundschule Thomas Beispiel, Leitung …")


@pytest.mark.parametrize(("text", "ohne"), [
    # Seiten kleben Wörter aneinander
    ("NordschuleRektorin Erika BeispielHauptstraße 1", "NordschuleRektorin …Hauptstraße 1"),
    ("SchulwegplanErika Beispiel2026-08-05", "Schulwegplan…2026-08-05"),
    # neben einem Amt auch seltene Vornamen
    ("Hausmeister: Quintus BeispielPläne", "Hausmeister: …Pläne"),
    ("Beispiel ErikaMuster Sabine", "……"),
    ("Sportreferent Quintus Al Beispiel.", "Sportreferent …."),
    ("Schulwegplan Nord Maria-Muster-Schule", "Schulwegplan Nord Maria-Muster-Schule"),
    ("Muster, Sekretärin", "…, Sekretärin"), ("Schulleitung Kollegium", "Schulleitung Kollegium"),
    ("Rektorin Hauptstraße 22", "Rektorin Hauptstraße 22"),
    ("Schulwegplan. Viele Grüße Quintus Beispiel", "Schulwegplan. Viele "),
    # Anfangsbuchstabe und Nachname, aber nicht jede Abkürzung
    ("bereit. P. Beispiel – Schulleiterin", "bereit. … – Schulleiterin"),
    ("Ämter (z. B. Planungsamt)", "Ämter (z. B. Planungsamt)"),
    ("A. Wie komme ich zur Schule?", "A. Wie komme ich zur Schule?"),
    ("Plan der J. P. Beispiel Schule", "Plan der J. P. Beispiel Schule"),
    # am Rand eines Auszugs ohne Vornamen
    ("Muster von der Gemeinde Nord erklärt", "… von der Gemeinde Nord erklärt"),
    ("Die vom Ordnungsamt geprüften Pläne", "Die vom Ordnungsamt geprüften Pläne"),
    ("Anhand von Schulwegplänen sind Wege", "Anhand von Schulwegplänen sind Wege"),
    # Anmeldename im Dateinamen
    ("Erika.Beispiel_2606.pdf Dokument 643 KB", "…_2606.pdf Dokument 643 KB"),
])
def test_ohne_in_zusammengeklebten_texten(text, ohne):
    assert personen.ohne(text) == ohne
