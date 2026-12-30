"""Das Verzeichnis von Common Crawl, nachgestellt mit kleinen Parquet-Dateien."""

import gzip
import io
import re

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from schulwegplaene import abruf, spuren
from schulwegplaene.config import Pfade

LAUF = "CC-MAIN-2026-47"
SEITEN = [  # sortiert wie im Verzeichnis: die Endung zuerst
    ("", "http://10.0.0.1/schulweg"),
    ("com", "https://www.laden.com/schulweg-spiele"),
    ("com", "https://www.zeitung.com/"),
    ("de", "https://www.dorf.de/"),
    ("de", "https://www.dorf.de/leben/Schulwegpl%C3%A4ne"),
    ("de", "https://www.dorf.de/rathaus"),
    ("de", "https://gs-dorf.de/eltern"),
    ("de", "https://gs-dorf.de/eltern/anfahrt"),
    ("de", "https://www.grundschule-neu.de/schul-weg.html"),
    ("de", "https://www.musikschule-dorf.de/"),
    ("de", "https://service.stadt.de/dok/schulwegplan-gs-nord.pdf"),
    ("de", "https://www.stadt.de/Schulwegplan%20Erika%20Muster.pdf"),
    ("dev", "https://schulweg.dev/"),
    ("schule", "https://nord.schule/schulwegplan"),
]


@pytest.fixture
def verzeichnis(monkeypatch):
    """Drei Dateien mit je zwei Zeilen am Stück; liefert die geholten Adressen und Stücke."""
    dateien, geholt = {}, []
    for nr, ab in enumerate(range(0, len(SEITEN), 5)):
        teil = SEITEN[ab:ab + 5]
        tabelle = pa.table({
            "url": [u for _, u in teil], "url_host_tld": [e or None for e, _ in teil],
            "url_host_name": [u.split("/")[2] for _, u in teil], "fetch_status": [200] * len(teil)})
        puffer = io.BytesIO()
        pq.write_table(tabelle, puffer, row_group_size=2, write_statistics=nr != 1)
        name = f"cc-index/table/cc-main/warc/crawl={LAUF}/subset=warc/part-{nr:05}.parquet"
        dateien[spuren.WURZEL + name] = puffer.getvalue()
    liste = "\n".join(["cc-index/x/subset=robotstxt/part-0.parquet",
                       *(k.removeprefix(spuren.WURZEL) for k in reversed(dateien))])
    dateien[f"{spuren.WURZEL}crawl-data/{LAUF}/cc-index-table.paths.gz"] = gzip.compress(
        liste.encode())

    class Antwort:
        status_code, headers = 200, {}

    def hole(url, kopf=None, **_):
        geholt.append((url, (kopf or {}).get("Range")))
        a = Antwort()
        a.content = dateien[url]
        if m := re.fullmatch(r"bytes=(\d*)-(\d+)", (kopf or {}).get("Range", "")):
            ganz, ab = len(a.content), int(m[1]) if m[1] else max(0, len(a.content) - int(m[2]))
            a.content = a.content[ab:int(m[2]) + 1 if m[1] else None]
            a.status_code, a.headers = 206, {"Content-Range": f"bytes {ab}-/{ganz}"}
        return a

    monkeypatch.setattr(abruf, "hole", hole)
    return geholt


def test_liest_nur_deutsche_endungen(verzeichnis):
    adressen, schulen = spuren.lies(LAUF, melde=lambda _: None)
    assert adressen == {u for e, u in SEITEN if e in ("de", "schule")
                        and re.search("schul-?weg", u, re.I)}
    assert schulen == {"gs-dorf.de": 2, "www.grundschule-neu.de": 1}  # Musikschulen zählen nicht


def test_holt_nur_stuecke(verzeichnis, monkeypatch):
    monkeypatch.setattr(spuren, "ENDUNGEN", ("schule",))
    spuren.lies(LAUF, melde=lambda _: None)
    assert all(stueck for url, stueck in verzeichnis if url.endswith(".parquet"))


def test_wem_gehoert_die_webseite():
    kommunen, schulen = {"stadt.de": "08111000"}, {"gs-dorf.de": "way/1"}
    assert spuren.wem("service.stadt.de", kommunen, schulen) == "08111000"
    assert spuren.wem("gs-dorf.de", kommunen, schulen) == "way/1"
    assert spuren.wem("andere-stadt.de", kommunen, schulen) == ""


def test_schreibe_ohne_personen(verzeichnis, tmp_path):
    pfade = Pfade(tmp_path)
    je_lauf = {LAUF: spuren.lies(LAUF, melde=lambda _: None)}
    n, neue = spuren.schreibe(pfade, je_lauf, {"dorf.de": "08111000", "stadt.de": "08111001"},
                              {"gs-dorf.de": "way/1"})
    text = (pfade.suche / "spuren/adressen.csv").read_text("utf-8")
    assert "Erika" not in text and n == text.count("\n") - 1 == 4
    assert "\n08111001;service.stadt.de;https://service.stadt.de/dok/schulwegplan-gs-" in text
    assert (neue, (pfade.suche / "spuren/schulen.csv").read_text("utf-8")) == (
        1, "host;seiten\ngrundschule-neu.de;1\n")
