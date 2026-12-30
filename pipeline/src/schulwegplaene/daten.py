"""Datum in den Plänen selbst nachsehen -> pipeline/suche/daten.json.

Viele Webseiten nennen kein Datum, im PDF steht es klein in Legende oder Impressum. `lies_alle` holt
jeden Plan einmal, der kein Datum hat oder nur eins vom Hochladen, und hält fest:

- `stellen`: Textstellen mit einem Datum, das nach dem Stand des Plans aussieht („Stand: Mai 2026“,
  „© Stadt Muster 2025“, „Schuljahr 2026/27“)
- `erzeugt`: wann die PDF-Datei erzeugt wurde, `geaendert`: `Last-Modified` des Servers

Das PDF selbst wird nicht aufgehoben, Namen von Personen (auch der „Autor“ der Datei) auch nicht.

Was im Text steht, trägt jemand von Hand ein (`stand_aus: plan`), denn „© 2019“ kann auch die
Kartengrundlage meinen. Wo danach noch ein Datum fehlt oder nur das Hochladen bekannt ist, nimmt
`trage_ein` das Datum der Datei (`stand_aus: datei`). Geholt wird nur, was robots.txt erlaubt, auch
den Kennungen von Claude.
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from email.utils import parsedate_to_datetime
from threading import Lock

import pypdfium2

from schulwegplaene import abruf, personen
from schulwegplaene.config import Pfade, Plan, plaene
from schulwegplaene.suche import Besuch, Ende

_PDFIUM = Lock()  # die Bibliothek verträgt keine gleichzeitigen Zugriffe
OFFEN = (None, "upload")  # Herkunft, bei der ein Blick in den Plan lohnt
SEITEN = 4  # je PDF
MAX_STELLEN = 6

_JAHR = r"(?:19[89]\d|20[0-3]\d)"
_MONAT = (r"(?:Jan(?:uar)?|Feb(?:ruar)?|März|Mrz|Apr(?:il)?|Mai|Juni?|Juli?|Aug(?:ust)?|"
          r"Sept?(?:ember)?|Okt(?:ober)?|Nov(?:ember)?|Dez(?:ember)?)\.?")
_DATUM = (rf"(?:\d{{1,2}}\s?[./-]\s?\d{{1,2}}\s?[./-]\s?(?:{_JAHR}|\d\d)|"
          rf"(?:\d{{1,2}}\.\s?)?{_MONAT}\s*{_JAHR}|\d{{1,2}}\s?[./]\s?{_JAHR}|{_JAHR})")
WORT = re.compile(r"(Stand|Erstellt|Erstellung|Erscheinungsdatum|Ausgabe|Auflage|Aktualisiert|"
                  r"Aktualisierung|Überarbeitet|Fassung|Bearbeitet|Datum|Druck|Schuljahre?|"
                  r"Impressum|Herausgeber|©|\(c\)|Copyright)"
                  rf"([^\n]{{0,80}}?)\b({_DATUM}(?:\s?[/–-]\s?(?:20)?\d\d)?)", re.I)


@dataclass
class Blick:
    """Was in einem Plan steht."""

    plan: str  # Kennung wie in der Karte
    url: str
    stellen: list[str] = field(default_factory=list)
    erzeugt: str = ""
    geaendert: str = ""
    textlaenge: int = 0  # 0: gescannt oder nur Bild
    fehler: str = ""


def _pdf_datum(roh: str | None) -> str:
    """„D:20250912083000+02'00'“ -> „2025-09-12“"""
    m = re.match(r"D?:?(\d{4})(\d\d)(\d\d)", roh or "")
    return "-".join(m.groups()) if m and "1990" < m[1] else ""


def _stelle(m: re.Match) -> str:
    """Wort und Datum, dazwischen nur das erste Glied: Es sagt, wessen Datum es ist („© GeoBasis-DE
    2016“). Hinter dem Komma oder nach „von“ folgen Referat und Person, die bleiben draußen."""
    erstes, *rest = re.split(r"[,;|]|\b(?:von|vom|durch)\b", m[2], maxsplit=1)
    mitte = m[2] if not rest or not re.search(r"\w", rest[0]) else f"{erstes} … "
    luecke = " " if mitte[-1:].isalnum() else ""
    return " ".join(f"{m[1]}{personen.ohne(mitte)}{luecke}{m[3]}".split())


def stellen(text: str) -> list[str]:
    """Textstellen mit einem Datum, das nach dem Stand des Plans aussieht."""
    text = re.sub(r"[ \t]+", " ", text)
    # In Legenden steht das Datum oft eine Zeile tiefer
    flach = re.sub(r"\s*\n\s*", " ", text)
    gefunden = dict.fromkeys(_stelle(m) for t in (text, flach) for m in WORT.finditer(t))
    # „Stand der Bearbeitung 12.03.24“ steht für „12.03.24“ mit
    return [s for s in gefunden if not any(s != x and s in x for x in gefunden)][:MAX_STELLEN]


def oeffne_pdf(inhalt: bytes) -> tuple[str, str, int]:
    """(Text der ersten Seiten, wann die Datei erzeugt wurde, Zahl der Seiten)"""
    with _PDFIUM:
        doc = pypdfium2.PdfDocument(inhalt)
        try:
            text = "\n".join(doc[i].get_textpage().get_text_range()
                             for i in range(min(SEITEN, len(doc))))
            erzeugt, zahl = doc.get_metadata_value("CreationDate"), len(doc)
        finally:
            doc.close()
    return text.replace("\r\n", "\n"), _pdf_datum(erzeugt), zahl


def lies_pdf(inhalt: bytes, b: Blick) -> Blick:
    text, b.erzeugt, _ = oeffne_pdf(inhalt)
    b.textlaenge = len(text.strip())
    b.stellen = stellen(text)
    return b


def _blick(p: Plan, besuch: Besuch) -> Blick:
    b = Blick(p.id, p.link)
    try:
        r = besuch.hole(p.link, timeout=60)
        if (roh := r.headers.get("Last-Modified")):
            b.geaendert = parsedate_to_datetime(roh).date().isoformat()
        if not r.content.startswith(b"%PDF"):
            b.fehler = f"kein PDF ({r.headers.get('Content-Type', '?')[:40]})"
            return b
        return lies_pdf(r.content, b)
    except Ende:
        b.fehler = "nicht geholt: zu viele Abrufe"
    except (abruf.Gesperrt, abruf.Netzfehler, OSError, ValueError, RuntimeError) as e:
        b.fehler = f"{type(e).__name__}: {e}"[:200]
    return b


def trage_ein(pfade: Pfade, blicke: Iterable[dict]) -> int:
    """Datum der Datei nach config/plaene/, wo es kein besseres gibt. Liefert die Zahl der
    geänderten Pläne."""
    erzeugt = {b["url"]: b["erzeugt"] for b in blicke if b["erzeugt"]}
    je: dict[str, list[Plan]] = defaultdict(list)
    for p in plaene(pfade):
        je[p.kommune].append(p)
    geaendert = 0
    for code, meine in je.items():
        pfad = pfade.config / "plaene" / f"{code}.csv"
        with pfad.open(encoding="utf-8", newline="") as f:
            leser = csv.DictReader(f, delimiter=";")
            kopf, zeilen = leser.fieldnames, list(leser)
        vorher = geaendert
        for p, z in zip(meine, zeilen, strict=True):
            tag = erzeugt.get(p.link)
            # Bei einer Datei nach dem Hochladen wurde sie ersetzt, das Hochladedatum ist älter
            if (tag and p.stand_aus in (*OFFEN, "datei")
                    and (z["stand"], z["stand_aus"]) != (tag, "datei")):
                z["stand"], z["stand_aus"] = tag, "datei"
                geaendert += 1
        if geaendert > vorher:
            with pfad.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, kopf, delimiter=";", lineterminator="\n")
                w.writeheader()
                w.writerows(zeilen)
    return geaendert


def lies_alle(alle: Iterable[Plan], melde=print) -> list[dict]:
    """Je Webseite nacheinander, mehrere Webseiten zugleich."""
    abruf.auch_fuer(abruf.KENNUNGEN_CLAUDE)
    je: dict[str, dict[str, Plan]] = defaultdict(dict)
    for p in alle:
        je[p.link.split("/")[2]].setdefault(p.link, p)

    def eine(paar: tuple[str, dict[str, Plan]]) -> list[Blick]:
        host, meine = paar
        besuch = Besuch(hoechstens=len(meine), geduldig=True)
        blicke = [_blick(p, besuch) for p in meine.values()]
        melde(f"{host}: {len(blicke)} Pläne, {sum(bool(b.stellen) for b in blicke)} mit Datum im "
              f"Text, {sum(bool(b.fehler) for b in blicke)} nicht gelesen")
        return blicke

    with ThreadPoolExecutor(16) as pool:
        return [asdict(b) for blicke in pool.map(eine, je.items()) for b in blicke]
