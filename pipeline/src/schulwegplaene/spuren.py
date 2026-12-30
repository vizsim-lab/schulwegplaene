"""Webadressen, die vom Schulweg reden, aus dem Verzeichnis von Common Crawl -> suche/spuren/.

`suche` und `schulseiten` sehen nur Webseiten, deren Adresse bekannt ist, und davon nur wenige
Seiten. Common Crawl (https://commoncrawl.org) besucht alle paar Wochen Milliarden Seiten und legt
offen, welche das waren. Das Verzeichnis ist nach Adressen sortiert, darum reicht der Teil mit den
Endungen in `ENDUNGEN`, und davon die Spalten mit Adresse und Host: rund 3 GB je Lauf statt 250.

- `adressen.csv`: Adressen mit „schulweg“ oder Verwandtem (`SCHULWEG`: Gehwegeplan, „Sicher zur
  Schule“) und die Kommune oder Schule, der die Webseite gehört
- `schulen.csv`: Webseiten, die wie Schulen heißen und auf keiner Liste stehen

Das sind Spuren, noch keine Funde: Ob dort ein Plan ist, sieht `lesen` nach, und das öffnet eine
Seite nur, wenn robots.txt es erlaubt.
"""

from __future__ import annotations

import csv
import gzip
import io
import time
import urllib.parse
from collections import Counter
from collections.abc import Iterator

import pyarrow.compute as pc
import pyarrow.parquet as pq

from schulwegplaene import abruf, personen
from schulwegplaene.config import Pfade
from schulwegplaene.suche import KEINE_SCHULE, SCHULHOST

LISTE = "https://index.commoncrawl.org/collinfo.json"
WURZEL = "https://data.commoncrawl.org/"
ENDUNGEN = ("bayern", "berlin", "cologne", "de", "hamburg", "koeln", "nrw", "ruhr", "saarland",
            "schule")
VERSUCHE = 8  # Common Crawl bittet bei 403, 429 und 503 um einen neuen Versuch nach einer Pause
_L = r"(?:-|_|%20|\+|%2B)?"  # was zwischen zwei Wörtern stehen kann
_FUSS = r"fu(?:ss|%C3%9F|%C3%9f)"
SCHULWEG = (
    rf"schul{_L}(?:rad{_L})?weg|"
    # Pläne, die anders heißen: Gehwegeplan, Radwegeplan, Fußwegkarte, Wegeplan
    rf"(?:geh|rad|{_FUSS}){_L}wege?{_L}(?:pl(?:a|ae|%C3%A4)n|karte)|[-_/]wegeplan|"
    rf"schul{_L}(?:stadtplan|route)|"
    # „Sicher zur Schule“, „Mit dem Rad zur Schule“, „Sicherer Weg in die Schule“
    rf"(?:sicher\w*|wege?|{_FUSS}|rad|roller){_L}(?:zur|in{_L}die|nach){_L}schule")


class Fern(io.RawIOBase):
    """Eine Datei im Netz, von der nur die gebrauchten Stücke kommen."""

    def __init__(self, url: str, sitzung=None):
        self.url, self.sitzung, self.ort = url, sitzung, 0
        ende = self._hole("-65536")  # dort steht das Inhaltsverzeichnis
        self.groesse = int(ende.headers["Content-Range"].rsplit("/", 1)[1])
        self.schluss = ende.content

    def _hole(self, stueck: str) -> abruf.Antwort:
        for versuch in range(1, VERSUCHE + 1):
            try:
                r = abruf.hole(self.url, sitzung=self.sitzung, timeout=120,
                               kopf={"Range": f"bytes={stueck}", "Accept-Encoding": "identity"})
                if r.status_code != 206:
                    raise OSError(f"kein Teilstück von {self.url}: Status {r.status_code}")
                return r
            except abruf.Netzfehler:
                if versuch == VERSUCHE:
                    raise
                time.sleep(2 ** versuch)

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.ort

    def seek(self, wohin: int, ab: int = io.SEEK_SET) -> int:
        self.ort = wohin + {io.SEEK_SET: 0, io.SEEK_CUR: self.ort, io.SEEK_END: self.groesse}[ab]
        return self.ort

    def readinto(self, puffer) -> int:
        bis = min(self.ort + len(puffer), self.groesse)
        if bis <= self.ort:
            return 0
        ab_schluss = self.groesse - len(self.schluss)
        if self.ort >= ab_schluss:
            stueck = self.schluss[self.ort - ab_schluss:bis - ab_schluss]
        else:
            stueck = self._hole(f"{self.ort}-{bis - 1}").content
        puffer[:len(stueck)] = stueck
        self.ort += len(stueck)
        return len(stueck)


class Verzeichnis:
    """Das Verzeichnis eines Laufs: rund 300 Parquet-Dateien. Jede enthält einen Abschnitt der nach
    Adressen sortierten Liste, die Endung zuerst; welchen, steht an ihrem Ende."""

    def __init__(self, lauf: str):
        self.sitzung = abruf.sitzung()
        pfade = gzip.decompress(abruf.hole(
            f"{WURZEL}crawl-data/{lauf}/cc-index-table.paths.gz", sitzung=self.sitzung).content)
        self.dateien = [WURZEL + p for p in pfade.decode().split() if "/subset=warc/" in p]

    def stuecke(self) -> Iterator[tuple[pq.ParquetFile, int]]:
        """Alle Stücke, in denen Adressen mit einer der `ENDUNGEN` vorkommen können."""
        for url in self.dateien:
            datei = pq.ParquetFile(Fern(url, self.sitzung), buffer_size=0)
            for gruppe in range(datei.metadata.num_row_groups):
                erste, letzte = _spanne(datei, gruppe)
                if any(erste <= e <= letzte for e in ENDUNGEN):
                    yield datei, gruppe


def _spanne(datei: pq.ParquetFile, gruppe: int) -> tuple[str, str]:
    """Erste und letzte Endung in einem Stück einer Datei."""
    spalte = datei.schema_arrow.get_field_index("url_host_tld")
    s = datei.metadata.row_group(gruppe).column(spalte).statistics
    if s is not None and s.has_min_max:
        return str(s.min), str(s.max)
    werte = datei.read_row_group(gruppe, columns=["url_host_tld"]).column(0)
    grenzen = pc.min_max(werte).as_py()
    return grenzen["min"] or "", grenzen["max"] or ""  # leer: Adressen ohne Namen


def lies(lauf: str, melde=print) -> tuple[set[str], Counter[str]]:
    """(Adressen mit „schulweg“, Host einer Schule -> Zahl der Seiten) aus einem Lauf."""
    adressen, schulen, zeilen = set(), Counter(), 0
    verzeichnis = Verzeichnis(lauf)
    for datei, gruppe in verzeichnis.stuecke():
        stueck = datei.read_row_group(gruppe, columns=["url", "url_host_name"])
        zeilen += stueck.num_rows
        url, host = stueck.column("url"), stueck.column("url_host_name")
        adressen |= set(url.filter(
            pc.match_substring_regex(url, SCHULWEG, ignore_case=True)).to_pylist())
        meine = host.filter(pc.match_substring_regex(host, SCHULHOST.pattern, ignore_case=True))
        for paar in pc.value_counts(meine).to_pylist():
            schulen[paar["values"]] += paar["counts"]
        melde(f"{lauf}: {zeilen} Adressen gelesen, {len(adressen)} mit Schulweg")
    return {u for u in adressen if host_von(u).rsplit(".", 1)[-1] in ENDUNGEN}, Counter({
        h: n for h, n in schulen.items() if h.rsplit(".", 1)[-1] in ENDUNGEN
        and not KEINE_SCHULE.search(h)})


def host_von(url: str) -> str:
    return (urllib.parse.urlsplit(url).hostname or "").lower().removeprefix("www.")


def wem(host: str, kommunen: dict[str, str], schulen: dict[str, str]) -> str:
    """Schlüssel der Kommune oder Kennung der Schule, der die Webseite gehört, sonst leer. Bei
    Kommunen zählt auch „service.stadt.example“ zu „stadt.example“."""
    teile = host.split(".")
    # Manche Schule nennt als Webseite die ihrer Kommune
    return kommunen.get(host) or schulen.get(host) or next((k for i in range(len(teile) - 1)
                                                            if (k := kommunen.get(
                                                                ".".join(teile[i:])))), "")


def laeufe(wie_viele: int) -> list[str]:
    """Die Kennungen der jüngsten Läufe, der neueste zuerst."""
    return [x["id"] for x in abruf.hole(LISTE).json()[:wie_viele]]


def schreibe(pfade: Pfade, je_lauf: dict[str, tuple[set[str], Counter[str]]],
             kommunen: dict[str, str], schulen: dict[str, str]) -> tuple[int, int]:
    """Beide Listen ablegen (Zahl der Adressen, der neuen Schulseiten). `kommunen` und `schulen`
    sagen je Host, wem er gehört. Adressen, die Personen nennen, bleiben draußen."""
    ordner = pfade.suche / "spuren"
    ordner.mkdir(parents=True, exist_ok=True)
    zuletzt: dict[str, str] = {}
    seiten: Counter[str] = Counter()
    for lauf, (adressen, hosts) in sorted(je_lauf.items()):
        zuletzt |= dict.fromkeys(adressen, lauf)
        for host, n in hosts.items():
            seiten[host.removeprefix("www.")] = max(seiten[host.removeprefix("www.")], n)
    zeilen = sorted((wem(host_von(u), kommunen, schulen), host_von(u), u, lauf)
                    for u, lauf in zuletzt.items()
                    if not personen.nennt(urllib.parse.unquote_plus(u)))
    with (ordner / "adressen.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(("wem", "host", "url", "lauf"))
        w.writerows(zeilen)
    neue = sorted((h, n) for h, n in seiten.items()
                  if not wem(h, kommunen, schulen) and not personen.nennt(h))
    with (ordner / "schulen.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(("host", "seiten"))
        w.writerows(neue)
    return len(zeilen), len(neue)
