"""Schulnamen und Jahre aus Links, wie sie auf den Seiten der Kommunen stehen."""

import pytest

from schulwegplaene import planliste as p


@pytest.mark.parametrize(("text", "name"), [
    ("Schulwegplan zur Rinnenäckerschule", "Rinnenäckerschule"),
    ("Adam-Remmele-Schule 6,48 MB (PDF) Adam-Remmele-Schule", "Adam-Remmele-Schule"),
    ("Schulwegplan Uedding", "Uedding"),
    ("Schulwegplan für die Gebrüder-Grimm-Schule und die Pestalozzischule",
     "Gebrüder-Grimm-Schule und die Pestalozzischule"),
    ("Radschulwegplan Gymnasium Alfeld: Datei in neuem Fenster öffnen Datei in neuem Fenster "
     "öffnen", "Gymnasium Alfeld"),
    ("Gehschulwegplan_GrundschuleOberzell", "GrundschuleOberzell"),
    ("Goetheschule Schulwegplan", "Goetheschule"),
    ("PDF Altstadtschule Vorsfelde Schulwegplan Altstadtschule Vorsfelde (PDF - öffnet sich in "
     "einem neuen Fenster)", "Altstadtschule Vorsfelde"),
    ("Bad Salzuflen Schötmar Externer Link öffnet im neuen Fenster.", "Bad Salzuflen Schötmar"),
    ("Schule im Lustgarten 1,25 MB (PDF) Schule im Lustgarten", "Schule im Lustgarten"),
])
def test_schulname(text, name):
    assert p.schulname(text) == name


@pytest.mark.parametrize(("text", "datei", "ergebnis"), [
    ("Schulwegplan Falkenbergschule 2025: Datei in neuem Fenster öffnen (PDF, 257 kB)", "x?FID=1.2",
     ("Falkenbergschule", "2025", "seite")),
    ("Schulwegplan 2026 - Goetheschule", "2874_9920_1.PDF", ("Goetheschule", "2026", "seite")),
    ("Andersenschule", "Schulwegplan_Andersenschule_2016.pdf",
     ("Andersenschule", "2016", "dateiname")),
    ("Atzelschule", "LMWL_20230328_Atzelschule_Schulwegplan.pdf",
     ("Atzelschule", "2023-03-28", "dateiname")),
    ("Keilberg", "schulwegplan-keilberg-2022-2023.pdf", ("Keilberg", "2022", "schuljahr")),
    ("Nordschule Schuljahr 2026/27", "nord.pdf", ("Nordschule Schuljahr", "2026", "schuljahr")),
    ("Schillerschule, Griesheim 2019/2023", "x.pdf",
     ("Schillerschule, Griesheim", "2023", "seite")),
    ("60. Schule", "schule_60.pdf", ("60. Schule", "", "")),
])
def test_jahr(text, datei, ergebnis):
    assert p.lies_link(text, "https://example.org/2024-07/" + datei) == ergebnis


def test_zeilen_und_basis():
    links = [("", "https://example.org/a/nord.pdf"),
             ("Schulwegplan Nordschule", "https://example.org/a/nord.pdf"),
             ("Südschule", "https://example.org/a/b/sued_2019.pdf")]
    z = p.zeilen(links)
    assert [(x["schule"], x["stand"], x["datei"].rsplit("/", 1)[1]) for x in z] == [
        ("Nordschule", "", "nord.pdf"), ("Südschule", "2019", "sued_2019.pdf")]
    assert p.basis(x["datei"] for x in z) == "https://example.org/a/"


@pytest.mark.parametrize(("name", "stand"), [
    ("Schulwegplan_20230328.pdf", ("2023-03-28", "dateiname")),
    ("schulwegplan05.11.13_2_.pdf", ("2013-11-05", "dateiname")),
    ("Schulwegplan-GS-v.-30.05.2025.pdf", ("2025-05-30", "dateiname")),
    ("stand-16.9.25.pdf", ("2025-09-16", "dateiname")),
    ("Schulwegplan_Schlier_10.2023.pdf", ("2023-10", "dateiname")),
    ("2026_11_Schulwegeplan.pdf", ("2026-11", "dateiname")),
    ("Schulwegplan-2000-10-2024.pdf", ("2024-10", "dateiname")),  # im Maßstab 1:2000
    ("Schulwegplan-2022-2023.pdf", ("2022", "schuljahr")),
    ("Schulwegplan_2020-21.pdf", ("2020", "schuljahr")),
    ("Schulwegplan2016.pdf", ("2016", "dateiname")),
    ("Schulwege_25_03_20.pdf", ("", "")),  # 25. März 2020 oder 20. März 2025?
    ("SWP-240215.pdf", ("", "")),  # 24. Februar 2015 oder 15. Februar 2024?
    ("231129_Schulwegplan.pdf", ("2023-11-29", "dateiname")),  # der 23.11.2029 kommt erst noch
    ("Schulwegplan-23-24.pdf", ("2023", "schuljahr")), ("Plan_26_27.pdf", ("2026", "schuljahr")),
    ("Schulwegplan_20262027.pdf", ("2026", "schuljahr")),
    ("202506-Schulweg.pdf", ("2025-06", "dateiname")), ("Plan_11-12.pdf", ("", "")),
    ("IMG_145249.jpg", ("", "")),
    ("Plan_12.pdf", ("", "")),
])
def test_stand_aus_namen(name, stand):
    assert p.stand_aus_namen(name) == stand
