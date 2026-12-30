"""Hilfen für das Durchsehen: was ist neu, was heißt gleich, welche Zahl stimmt nicht mehr?

Nach `uebernehmen` steht viel Neues in config/, das ein Mensch ansehen muss. `neue_zeilen`
vergleicht mit einem Stand in Git, `gleiche_namen` und `falscher_umfang` suchen Fehler. `zahlen`
schreibt die Tabelle in docs/QUELLEN.md und den Satz in der README neu.
"""

from __future__ import annotations

import csv
import io
import re
import subprocess
import textwrap
import urllib.parse
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

from schulwegplaene.config import LAENDER, TRENNER, Kommune, Pfade, Plan, kommunen, plaene, slug

NAMEN = {
    "BW": "Baden-Württemberg", "BY": "Bayern", "BE": "Berlin", "BB": "Brandenburg", "HB": "Bremen",
    "HH": "Hamburg", "HE": "Hessen", "MV": "Mecklenburg-Vorpommern", "NI": "Niedersachsen",
    "NW": "Nordrhein-Westfalen", "RP": "Rheinland-Pfalz", "SL": "Saarland", "SN": "Sachsen",
    "ST": "Sachsen-Anhalt", "SH": "Schleswig-Holstein", "TH": "Thüringen",
}
UNLESBAR = ("nicht_erreichbar", "gesperrt", "claude_gesperrt")
BREITE = 108


def _zeilen(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text), delimiter=";"))


def _in_git(pfad: Path, stand: str) -> str:
    """Inhalt der Datei in diesem Stand, leer, wenn es sie dort nicht gibt."""
    r = subprocess.run(["git", "show", f"{stand}:./{pfad.name}"], cwd=pfad.parent,
                       capture_output=True, text=True, encoding="utf-8", check=False)
    return r.stdout if r.returncode == 0 else ""


def neue_zeilen(pfade: Pfade, stand: str = "HEAD") -> Iterator[tuple[str, bool, dict]]:
    """(Code, Kommune ist neu, Zeile) für jeden Plan, dessen Link es dort noch nicht gab."""
    for pfad in sorted((pfade.config / "plaene").glob("*.csv")):
        alt = {z["datei"] for z in _zeilen(_in_git(pfad, stand))}
        for z in _zeilen(pfad.read_text("utf-8")):
            if z["datei"] not in alt:
                yield pfad.stem, not alt, z


def gleiche_namen(pfade: Pfade) -> list[tuple[str, str, list[str]]]:
    """(Code, Schule, Links), wo Pläne gleich heißen: Einer ist zu viel, oder der Zusatz fehlt.
    `config.plaene` bricht beim ersten ab, hier stehen alle."""
    je = defaultdict(list)
    for pfad in sorted((pfade.config / "plaene").glob("*.csv")):
        for z in _zeilen(pfad.read_text("utf-8")):
            schule = z["schule"].split(TRENNER)[0].strip()
            je[pfad.stem, slug(f"{schule} {z['zusatz']}")].append((schule, z["datei"]))
    return [(code, z[0][0], [link for _, link in z]) for (code, _), z in je.items() if len(z) > 1]


def falscher_umfang(alle: dict[str, Kommune], liste: list[Plan]) -> dict[str, tuple[int, int]]:
    """Code -> (umfang, Pläne in der Liste), wo beides nicht passt. `mindestens` ist ausgenommen."""
    je = Counter(p.kommune for p in liste)
    return {c: (k.umfang, je[c]) for c, k in alle.items()
            if k.umfang and je[c] and not k.mindestens and je[c] != k.umfang}


def kurz(link: str) -> str:
    return urllib.parse.unquote(link)[-90:]


def _f(zahl: int) -> str:
    return f"{zahl:,}".replace(",", ".")


def _absatz(text: str, **wie: str) -> str:
    return textwrap.fill(text, BREITE, break_long_words=False, break_on_hyphens=False, **wie)


def _punkt(text: str) -> str:
    return _absatz(text, initial_indent="- ", subsequent_indent="  ")


def zahlen(pfade: Pfade) -> tuple[str, str]:
    """Der Abschnitt „Wie weit die Sammlung ist“ (QUELLEN) und der Absatz „Derzeit …“ (README)."""
    alle, liste = kommunen(pfade), plaene(pfade)
    land = {nummer: kuerzel for kuerzel, nummer in LAENDER.items()}
    gemeinden = _zeilen((pfade.suche / "kommunen.csv").read_text("utf-8"))
    kommunal = _zeilen((pfade.suche / "protokoll.csv").read_text("utf-8"))
    schulen = [z for z in _zeilen((pfade.suche / "schulen/protokoll.csv").read_text("utf-8"))
               if z["land"]]

    je_kommune = Counter(p.kommune for p in liste)
    in_karte = Counter(k.land for k in alle.values())
    je_land = Counter(alle[p.kommune].land for p in liste)
    durchsucht = Counter(land[z["ags"][:2]] for z in kommunal)
    zu = Counter(land[z["ags"][:2]] for z in kommunal if z["ergebnis"] in UNLESBAR)
    je_schulland = Counter(z["land"] for z in schulen)
    schulen_zu = Counter(z["land"] for z in schulen if z["ergebnis"] in UNLESBAR)
    ergebnis = Counter(z["ergebnis"] for z in kommunal)
    schulergebnis = Counter(z["ergebnis"] for z in schulen)
    art = Counter(len(z["ags"]) for z in kommunal)

    mit_plan = {k.ags for c, k in alle.items() if je_kommune[c]}
    klein, klein_mit = Counter(), Counter()
    for z in gemeinden:
        if len(z["ags"]) == 8 and int(z["einwohner"]) < 5000:
            wo = "BW" if land[z["ags"][:2]] == "BW" else "sonst"
            klein[wo] += 1
            klein_mit[wo] += z["ags"] in mit_plan

    tabelle = ["| Land | in der Karte | Pläne | Kommunen durchsucht | nicht lesbar "
               "| Schulen durchsucht | nicht lesbar |", "|---|---|---|---|---|---|---|"]
    for k in sorted(NAMEN, key=lambda k: (-je_land[k], NAMEN[k])):
        werte = (in_karte[k], je_land[k], durchsucht[k], zu[k], je_schulland[k], schulen_zu[k])
        tabelle.append(f"| {NAMEN[k]} | " + " | ".join(map(_f, werte)) + " |")

    kopf = f"{_f(len(liste))} Pläne aus {_f(len(alle))} Kommunen und Kreisen."
    quellen = "\n\n".join((
        "## Wie weit die Sammlung ist",
        f"{kopf} Durchsucht sind zwei Arten von Webseiten:",
        _punkt(f"**Kommunen:** alle {_f(art[8])} Gemeinden, {art[5]} Landkreise und die {art[9]} "
               f"Gemeindeverbände mit eigener Webseite. {_f(ergebnis['mitgesucht'])} Gemeinden "
               "haben keine eigene, sondern stehen bei ihrem Verband, bei "
               f"{ergebnis['ohne_webseite']} ist keine bekannt. "
               f"{_f(sum(ergebnis[x] for x in UNLESBAR))} Webseiten ließen sich nicht lesen: "
               f"{_f(ergebnis['nicht_erreichbar'])} antworteten nicht, "
               f"{ergebnis['claude_gesperrt']} sperren Claude, {ergebnis['gesperrt']} sperren alle "
               "Robots.") + "\n"
        + _punkt(f"**Schulen:** {_f(len(schulen))} eigene Webseiten, die Adressen nennen der "
                 "Schulabgleich, JedeSchule und die Kommunen. "
                 f"{_f(schulergebnis['nicht_erreichbar'])} antworteten nicht, "
                 f"{schulergebnis['gesperrt']} sperren Robots."),
        "\n".join(tabelle),
        _absatz("Dass Baden-Württemberg vorn liegt, passt zur Rechtslage: Dort sind Schulwegpläne "
                "Pflicht. Am deutlichsten ist das bei Gemeinden unter 5.000 Einwohnern: In "
                f"Baden-Württemberg haben wir bei {klein_mit['BW']} von {klein['BW']} einen Plan "
                f"gefunden, im übrigen Deutschland bei {_f(klein_mit['sonst'])} von "
                f"{_f(klein['sonst'])}."))) + "\n"
    readme = _absatz(
        f"Derzeit sind es {kopf} Durchsucht sind die Webseiten fast aller Gemeinden und Kreise in "
        f"Deutschland und von rund {_f(round(len(schulen), -3))} Schulen. Vollständig ist die "
        "Sammlung trotzdem nicht: Kein Punkt heißt nicht, dass es keinen Plan gibt.")
    return quellen, readme


def schreibe_zahlen(pfade: Pfade) -> None:
    quellen, readme = zahlen(pfade)
    for pfad, muster, text in (
            (pfade.repo / "docs/QUELLEN.md",
             r"## Wie weit die Sammlung ist\n.*?(?=\n## )", quellen),
            (pfade.repo / "README.md", r"Derzeit sind es .*?(?=\n\n)", readme)):
        alt = pfad.read_text("utf-8")
        neu, n = re.subn(muster, lambda _, t=text: t, alt, count=1, flags=re.S)
        if n != 1:
            raise ValueError(f"{pfad.name}: Abschnitt nicht gefunden")
        pfad.write_text(neu, "utf-8")
