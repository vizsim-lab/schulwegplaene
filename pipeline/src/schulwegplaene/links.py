"""Gehen die Links der Karte noch?

Öffnet jeden Link einmal und liest nur Status und Anfang der Antwort. Kein Plan wird geladen oder
aufgehoben. Ergebnis je Link:

- `gut`: Die Seite antwortet, ein Planlink liefert eine Datei (PDF oder Bild).
- `tot`: Status 404 oder 410.
- `keine_datei`: Statt des Plans kommt eine Webseite. So beantworten viele Webseiten den Aufruf
  gelöschter Dateien.
- `offen`: keine Antwort, Fehler des Servers oder von robots.txt gesperrt. Das sagt nichts über den
  Link.

Was tot ist oder keine Datei liefert, sieht jemand an: neuen Link suchen oder den Plan
herausnehmen.
"""

from __future__ import annotations

import re
import time
from collections import defaultdict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from schulwegplaene import abruf
from schulwegplaene.config import Kommune, Plan

PAUSE = 1.0  # Sekunden zwischen zwei Abrufen derselben Webseite
ANFANG = 1024
BILDER = (b"\xff\xd8", b"\x89PNG", b"GIF8", b"RIFF")
KARTE = re.compile(r"//umap\.|/maps/d/")  # der Plan ist selbst eine Karte im Netz, keine Datei


@dataclass
class Link:
    kommune: str  # Code
    url: str
    datei: bool  # soll zum Plan selbst führen
    plaene: int = 0
    ergebnis: str = ""
    grund: str = ""

    def __str__(self) -> str:
        was = f"{self.plaene} Pläne" if self.plaene > 1 else "1 Plan" if self.plaene else "Liste"
        return f"{self.ergebnis}: {self.kommune} ({was}) {self.url}" + (
            f" – {self.grund}" if self.grund else "")


def sammle(kommunen: Iterable[Kommune], plaene: Iterable[Plan]) -> list[Link]:
    """Jeder Link einmal, mit der Zahl der Pläne, die an ihm hängen."""
    alle: dict[str, Link] = {}
    for k in kommunen:
        if k.liste:
            alle.setdefault(k.liste, Link(k.code, k.liste, datei=False))
    for p in plaene:
        datei = p.direkt and not KARTE.search(p.link)
        link = alle.setdefault(p.link, Link(p.kommune, p.link, datei))
        link.plaene += 1
    return list(alle.values())


def _ist_datei(anfang: bytes, art: str) -> bool:
    return (b"%PDF" in anfang or anfang.startswith(BILDER)
            or art.startswith(("application/pdf", "image/", "application/msword",
                               "application/vnd.openxmlformats-officedocument.wordprocessingml")))


def _oeffne(link: Link, sitzung) -> None:
    try:
        with abruf.hole(link.url, sitzung=sitzung, stream=True, timeout=30,
                        status_pruefen=False) as r:
            status, art = r.status_code, r.headers.get("Content-Type", "").lower()
            anfang = next(iter(r.iter_content(ANFANG)), b"") if status < 400 else b""
    except (abruf.Gesperrt, abruf.Netzfehler, OSError, ValueError) as e:
        link.ergebnis, link.grund = "offen", f"{type(e).__name__}: {e}"[:160]
        return
    if status in (404, 410):
        link.ergebnis, link.grund = "tot", f"Status {status}"
    elif status >= 400:
        link.ergebnis, link.grund = "offen", f"Status {status}"
    elif link.datei and not _ist_datei(anfang, art):
        link.ergebnis, link.grund = "keine_datei", art.split(";")[0] or "ohne Angabe"
    else:
        link.ergebnis, link.grund = "gut", ""


def pruefe(links: Iterable[Link], pause: float = PAUSE) -> list[Link]:
    """Je Webseite nacheinander, mehrere Webseiten zugleich. Was offen bleibt, bekommt am Ende der
    Reihe einen zweiten Versuch."""
    abruf.auch_fuer(abruf.KENNUNGEN_CLAUDE)
    je: dict[str, list[Link]] = defaultdict(list)
    for x in links:
        je[x.url.split("/")[2]].append(x)

    def eine(meine: list[Link]) -> list[Link]:
        sitzung = abruf.sitzung()
        for runde in range(2):
            for x in meine:
                if runde == 0 or x.ergebnis == "offen" and not x.grund.startswith("Gesperrt"):
                    time.sleep(pause)
                    _oeffne(x, sitzung)
        return meine

    with ThreadPoolExecutor(24) as pool:
        return [x for meine in pool.map(eine, je.values()) for x in meine]
