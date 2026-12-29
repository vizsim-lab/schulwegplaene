"""Links einer Planliste in Zeilen für config/plaene/<code>.csv verwandeln.

Eine Seite mit Planlisten nennt die Schulen im Linktext, oft mit Beiwerk: „Schulwegplan der
Nordschule 2025 (PDF, 1,2 MB)“. `lies_link` holt daraus Name und Jahr, `zeilen` baut die Tabelle.
Das ist ein Entwurf: Namen und Jahre sieht danach jemand durch.
"""

from __future__ import annotations

import csv
import os.path
import re
import urllib.parse
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from schulwegplaene.config import SPALTEN

_GROESSE = r"\d+(?:[.,]\d+)?\s*(?:[kKMG]i?B|Bytes?|Kilobyte|Megabyte)\b"
_BEIWERK = [re.compile(m, re.I) for m in (
    rf"\(?(?:PDF|JPE?G|PNG|Datei|Dateityp|Dateigröße|Dokument)?[-\s:,]*(?:PDF)?[-\s:,|]*{_GROESSE}\)?",
    r"\((?:PDF|JPE?G|PNG|(?:nicht )?barrierefrei|öffnet|externer link)[^)]*\)",
    r"(?:externer )?(?:link )?öffnet(?: sich)? (?:in|im) (?:einem )?neue[mnrs]* "
    r"(?:fenster|tab|reiter)\S*",
    r"leitet (?:das )?herunterladen (?:des|der) (?:pdf-)?(?:dokuments|datei) ein|&nbsp;?",
    r"ansicht im neuen fenster|öffnet eine pdf[- ]datei|\bspringe zu\b.*$",
    r"öffnet (?:die )?(?:datei|den link|pdf)?.{0,80} in einem neuen (?:fenster|tab)",
    r"datei in neuem fenster öffnen|externer link|dokument anzeigen:?|zum download|herunterladen",
    r"\bdownload\b:?|\[ \]|\.(?:pdf|jpe?g|png)\b|\bpdf(?:-dokument|-datei)?\b:?|­",
)]
_PLAN = (r"(?:(?:Geh|Rad|Fuß)-?)?[Ss]chul-?[Ww]eg(?:e|es|s)?-?[ _]?(?:[Pp]l[aä]n(?:e|es)?|"
         r"[Kk]arte|[Pp]lanung)")
_VORNE = re.compile(rf"^(?:(?:[Dd]en|[Dd]er|[Zz]um|[Hh]ier|[Aa]ktueller)\s+)*{_PLAN}\b[\s:_–-]*"
                    r"(?:(?:für|zu|der|des|zur|zum|die|das|den|an|von)\s+)*")
_HINTEN = re.compile(rf"[\s:_–-]*\b{_PLAN}$")
_JAHR = r"(?:19[89]\d|20[0-3]\d)"
HEUTE = date.today()


def _doppelt_weg(t: str) -> str:
    """„Nordschule Nordschule“ -> „Nordschule“: Text und title eines Links sind oft gleich."""
    w = t.split()
    klein = [x.lower().strip(".,:") for x in w]
    for n in range(len(w) // 2, 0, -1):
        if klein[:n] == klein[len(w) - n:]:
            return " ".join(w[:len(w) - n] if len(w) > 2 * n else w[:n])
    return t


def schulname(text: str) -> str:
    """„Schulwegplan zur Salier-Grundschule (PDF, 1,2 MB)“ -> „Salier-Grundschule“"""
    t = " ".join(re.sub("[\u200b-\u200f\"„“]", "", text).replace("_", " ").split())
    for m in _BEIWERK:
        t = m.sub(" ", t)
    t = _doppelt_weg(" ".join(t.split()).strip(" ,;:–-|·»›"))
    t = _HINTEN.sub("", _VORNE.sub("", t))
    return _doppelt_weg(" ".join(t.split()).strip(" ,;:–-|·»›/"))


def stand_aus_namen(name: str) -> tuple[str, str]:
    """(Stand, Herkunft) aus einem Dateinamen: „…_20230328_…“, „…-2022-2023.pdf“, „…2016.pdf“,
    „…_17.09.18.pdf“, „…_10-2025.pdf“. Was zwei Lesarten hat („25_03_20“), bleibt liegen."""
    if m := re.search(rf"(?<!\d)({_JAHR})[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])(?!\d)",
                      name):
        return "-".join(m.groups()), "dateiname"
    if m := re.search(rf"(?<!\d)(0?[1-9]|[12]\d|3[01])([._-])(0?[1-9]|1[0-2])\2({_JAHR})(?!\d)",
                      name) or re.search(
            r"(?<!\d)(0?[1-9]|[12]\d|3[01])(\.)(0?[1-9]|1[0-2])\.([012]\d)(?!\d)", name):
        jahr = m[4] if len(m[4]) == 4 else f"20{m[4]}"
        return f"{jahr}-{int(m[3]):02}-{int(m[1]):02}", "dateiname"
    if m := re.search(rf"(?<!\d)({_JAHR})[-_/]?(20)?(\d\d)(?!\d|[-_.]{_JAHR})", name):
        if int(m[3]) == (int(m[1]) + 1) % 100:
            return m[1], "schuljahr"
        if not m[2] and 1 <= int(m[3]) <= 12:
            return f"{m[1]}-{m[3]}", "dateiname"
    if (m := re.search(r"(?<!\d)(1[3-9]|2\d)[-_./](\d\d)(?![-_.]?\d)", name)) and (
            int(m[2]) == int(m[1]) + 1):
        return f"20{m[1]}", "schuljahr"  # „23-24“: Monate sind das nicht
    if m := re.search(r"(?<!\d)([012]\d)([01]\d)([0-3]\d)(?!\d)", name):
        # „231129“: Jahr, Monat, Tag – oder andersherum. Nur, wenn bloß eins davon ein Datum ist
        lesarten = {f"20{j}-{mo}-{t}" for j, mo, t in ((m[1], m[2], m[3]), (m[3], m[2], m[1]))
                    if "01" <= mo <= "12" and "01" <= t <= "31" and f"20{j}" <= f"{HEUTE.year}"}
        if len(lesarten) == 1:
            return lesarten.pop(), "dateiname"
    if m := re.search(rf"(?<!\d)(0[1-9]|1[0-2])[._-]({_JAHR})(?!\d)", name):
        return f"{m[2]}-{m[1]}", "dateiname"
    if m := re.search(rf"(?<!\d)({_JAHR})(?!\d)", name):
        return m[1], "dateiname"
    return "", ""


def lies_link(text: str, url: str) -> tuple[str, str, str]:
    """(Schule, Stand, Herkunft) eines Links. Das Jahr im Text geht vor dem im Dateinamen."""
    name = schulname(text)
    if m := re.search(rf"[\s,(–-]*(?<!\d)({_JAHR})(?:\s?/\s?(?:20)?(\d\d))?(?!\d)\)?", name):
        rest = " ".join(f"{name[:m.start()]} {name[m.end():]}".split()).strip(" ,;:–-|·()")
        if m[2] and int(m[2]) == (int(m[1]) + 1) % 100:
            return schulname(rest), m[1], "schuljahr"
        return schulname(rest), f"20{m[2]}" if m[2] else m[1], "seite"  # „2017/2023“: erneuert
    datei = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1])
    return name, *stand_aus_namen(datei)


def basis(adressen: Iterable[str]) -> str:
    """Gemeinsamer Anfang der Links bis zum letzten Schrägstrich, mindestens Schema und Host."""
    gemeinsam = os.path.commonprefix(list(adressen))
    return gemeinsam[:gemeinsam.rfind("/") + 1]


def zeilen(links: Iterable[tuple[str, str]]) -> list[dict[str, str]]:
    """(Text, Adresse) -> Zeilen der Planliste, jede Adresse einmal, mit dem längsten Text."""
    je: dict[str, str] = {}
    for text, url in links:
        if len(schulname(text)) > len(schulname(je.get(url, ""))) or url not in je:
            je[url] = text
    raus = []
    for url, text in je.items():
        schule, stand, aus = lies_link(text, url)
        raus.append(dict(zip(SPALTEN, (schule, "", "", stand, aus, url), strict=True)))
    return raus


def schreibe(pfad: Path, tabelle: list[dict[str, str]]) -> None:
    spalten = [*SPALTEN, *(["osm"] if any(z.get("osm") for z in tabelle) else [])]
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, spalten, delimiter=";", lineterminator="\n", extrasaction="ignore",
                           restval="")
        w.writeheader()
        w.writerows(tabelle)
