"""Hilfen für das Durchsehen neuer Pläne."""

import subprocess

import pytest

from schulwegplaene import durchsicht
from schulwegplaene.config import Pfade, kommunen, plaene

KOPF = "schule;zusatz;adresse;stand;stand_aus;datei;osm\n"
KOMMUNE = """- code: {code}
  ags: "{ags}"
  name: {name}
  lage: [9.0, 49.0]
  zugang: einzeln
  recherche: 2026-12-30
  robots: erlaubt
  umfang: {umfang}
  hinweis: >-
    Test.
"""


@pytest.fixture
def pfade(tmp_path):
    p = Pfade(pipeline=tmp_path / "pipeline", repo=tmp_path)
    (p.config / "kommunen").mkdir(parents=True)
    (p.config / "plaene").mkdir()
    (p.config / "kommunen/BW.yaml").write_text(
        KOMMUNE.format(code="alt", ags="08111001", name="Altdorf", umfang=1), "utf-8")
    (p.config / "plaene/alt.csv").write_text(
        KOPF + "Waldschule;;;2024;plan;https://alt.de/wald.pdf;\n", "utf-8")
    for befehl in (("init", "-q"), ("add", "-A"),
                   ("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-qm", "x")):
        subprocess.run(["git", *befehl], cwd=tmp_path, check=True)
    return p


def test_neue_zeilen_und_fehler(pfade):
    with (pfade.config / "plaene/alt.csv").open("a", encoding="utf-8") as f:
        f.write("Waldschule;;;2025;plan;https://alt.de/wald2.pdf;\n")
    (pfade.config / "plaene/neu.csv").write_text(
        KOPF + "Bergschule;;;;;https://neu.de/berg.pdf;\n", "utf-8")
    with (pfade.config / "kommunen/BW.yaml").open("a", encoding="utf-8") as f:
        f.write("\n" + KOMMUNE.format(code="neu", ags="08111002", name="Neudorf", umfang=1))

    neu = [(c, ganz_neu, z["datei"]) for c, ganz_neu, z in durchsicht.neue_zeilen(pfade)]
    assert neu == [("alt", False, "https://alt.de/wald2.pdf"),
                   ("neu", True, "https://neu.de/berg.pdf")]
    assert durchsicht.gleiche_namen(pfade) == [
        ("alt", "Waldschule", ["https://alt.de/wald.pdf", "https://alt.de/wald2.pdf"])]


def test_falscher_umfang(pfade):
    with (pfade.config / "plaene/alt.csv").open("a", encoding="utf-8") as f:
        f.write("Waldschule;Rad;;2025;plan;https://alt.de/rad.pdf;\n")
    assert durchsicht.gleiche_namen(pfade) == []
    assert durchsicht.falscher_umfang(kommunen(pfade), plaene(pfade)) == {"alt": (1, 2)}


def test_zahlen_ersetzen_den_abschnitt(pfade):
    (pfade.suche / "schulen").mkdir(parents=True)
    (pfade.suche / "kommunen.csv").write_text(
        "ags;name;einwohner;lon;lat;webseite\n08111001;Altdorf;900;9;49;https://alt.de/\n", "utf-8")
    (pfade.suche / "protokoll.csv").write_text(
        "ags;ergebnis\n08111001;treffer\n09111;gesperrt\n", "utf-8")
    (pfade.suche / "schulen/protokoll.csv").write_text(
        "osm;land;ergebnis\nway/1;BW;nicht_erreichbar\n", "utf-8")
    (pfade.repo / "docs").mkdir()
    doku, readme = pfade.repo / "docs/QUELLEN.md", pfade.repo / "README.md"
    doku.write_text("# Quellen\n\n## Wie weit die Sammlung ist\n\nalt\n\n## Suche\n\nbleibt\n",
                    "utf-8")
    readme.write_text("# Karte\n\nDerzeit sind es drei.\nZeile zwei.\n\n## Mehr\n", "utf-8")
    durchsicht.schreibe_zahlen(pfade)
    text = doku.read_text("utf-8")
    assert "1 Pläne aus 1 Kommunen" in text and "alt\n" not in text and text.endswith("bleibt\n")
    assert "| Baden-Württemberg | 1 | 1 | 1 | 0 | 1 | 1 |" in text
    assert "bei 1 von 1 einen Plan" in " ".join(text.split())
    assert readme.read_text("utf-8").startswith("# Karte\n\nDerzeit sind es 1 Pläne")
    assert readme.read_text("utf-8").endswith("keinen Plan gibt.\n\n## Mehr\n")


def test_doku_hat_die_abschnitte():
    repo = Pfade().repo
    assert "## Wie weit die Sammlung ist\n" in (repo / "docs/QUELLEN.md").read_text("utf-8")
    assert "\nDerzeit sind es " in (repo / "README.md").read_text("utf-8")
