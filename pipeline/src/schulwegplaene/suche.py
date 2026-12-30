"""Kommunen der Reihe nach nach Schulwegplänen durchsuchen -> pipeline/suche/.

Jede Kommune wird gleich durchsucht, und das Ergebnis steht im Protokoll, auch wenn nichts da war.
So bleibt sichtbar, wo schon gesucht wurde:

1. Die Liste suche/kommunen.csv: alle Gemeinden, Kreise und Gemeindeverbände mit Webseite, geholt
   von `stammdaten`
2. `durchsuche`, je Kommune höchstens `HOECHSTENS` Abrufe mit einer Sekunde Abstand:
   a) die Sitemap der Webseite: Adressen mit „schulweg“
   b) ohne Treffer die Startseite und die Suche der Webseite (`suchfeld`)
   c) immer noch nichts: die Seiten über Schule und Verkehr, aus der Sitemap und von der Startseite
      aus zwei Ebenen tief
   d) die gefundenen Seiten: Titel, Textstellen und Links, die nach einem Plan aussehen
   -> suche/protokoll.csv (eine Zeile je Kommune), suche/funde/<ags>.json (nur mit Treffer)
   -> suche/schulwebseiten.csv: eigene Webseiten der Schulen, auf die diese Seiten verlinken

Was gefunden wird, ist ein Hinweis, noch kein Eintrag: Die Funde sieht jemand durch und trägt sie in
config/ ein. Namen von Ansprechpersonen bleiben draußen (`personen`).

Geholt wird nur, was robots.txt erlaubt, auch den Kennungen von Claude (`abruf.auch_fuer`). Kein
Treffer heißt nicht, dass es keine Pläne gibt: Viele Webseiten haben keine Sitemap oder sperren ihre
Suche (Spalte `weg`), manche weisen den Lauf ab (Spalte `notiz`).
"""

from __future__ import annotations

import csv
import gzip
import json
import re
import time
import urllib.parse
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import NamedTuple

import lxml.etree

from schulwegplaene import abruf, personen, suchfeld
from schulwegplaene.config import Pfade
from schulwegplaene.dokument import TEILEN, _dokument, _links, _pfad, _text

SPARQL = ("https://query-next.wikidata.org/sparql", "https://qlever.dev/api/wikidata")
SPALTEN_LISTE = ("ags", "name", "einwohner", "lon", "lat", "webseite")
SPALTEN_PROTOKOLL = ("ags", "name", "einwohner", "ergebnis", "weg", "seiten", "links", "gesucht",
                     "url", "notiz")
HOECHSTENS = 30  # Abrufe je Kommune
SITEMAPS = 14  # Teil-Sitemaps je Webseite
SEITEN = 6  # gefundene Seiten je Kommune
STOEBERN = 12  # Seiten beim Stöbern
JE_THEMA = 8  # Seiten aus der Sitemap je Eintrag in `THEMEN`
FOLGEN = 90  # weitere Seiten je Webseite bei `lies_seiten`
UMFELD = 90  # so viele Zeichen vor und hinter „Schulwegplan“ kommen höchstens mit
RAND = 60  # so viele mehr sieht der Namensfilter, sonst stehen am Rand Nachnamen ohne Vornamen
# Hier endet ein Satz oder ein Block, auch wo die Seite Wörter aneinanderklebt („DownloadsPlan“)
KANTE = re.compile(r"(?<=[.!?|•·»])\s+(?=[A-ZÄÖÜ„])|(?<=[a-zäöüß)])(?=[A-ZÄÖÜ])")
ABSTAND = 1.0  # Sekunden zwischen zwei Abrufen derselben Webseite
HOECHSTDAUER = 240.0  # Sekunden je Kommune, sonst halten langsame Webseiten den Lauf auf
BILD = re.compile(r"\.(?:jpe?g|png|gif|webp|svg)(?:$|[?#&])", re.I)
MAX_BYTES = 25_000_000

# „Schulradweg“, „Schul- und Radwegeplan“: So heißt er oft in Baden-Württemberg
_UND = r"[-_ /]*(?:(?:und|u\.?|&|\+)[-_ ]*)?"
# nicht: Schulwegweiser (Verzeichnis der Schulen), Schulwegkosten (Fahrkarte), Baumschulweg (Straße)
SCHULWEG = re.compile(rf"(?<!baum)schul-?_?weg(?!weis|-?kost)|(?:zu-?fu(?:ss|ß)|weg)-zur-schule|"
                      rf"schul{_UND}rad[-_ ]?weg|(?:geh|fu(?:ss|ß))[-_]?wegepl(?:a|ä|ae)n(?!ung)",
                      re.I)
# „Schulweg 4“ ist eine Adresse, „Schulweg 1.pdf“ nicht
HAUSNUMMER = re.compile(r"schulweg,?\s+(?:nr\.?\s*)?\d{1,3}(?!\d|\S*\.(?:pdf|jpe?g|png))", re.I)
# Schulweg(e)plan, je nach Kommune auch Schulwegsicherungsplan (Limburg), Schulwegempfehlung
# (Waldshut-Tiengen), Schulwegflyer (Germering) oder Schulwegbeschreibung (Freital)
PLAN = re.compile(rf"schul(?:-?_?|{_UND}(?:rad|fu(?:ss|ß))[-_ ]?)wege?-?_?(?:sicherungs-?_?)?"
                  r"pl(?:[aäe]|%C3%A4)|(?:geh|fu(?:ss|ß))[-_]?wegepl(?:a|ä|ae)n(?!ung)|"
                  r"schul-?_?weg-?_?(?:karte|empfehlung|flyer|beschreibung)", re.I)
DATEI = re.compile(r"\.(?:pdf|jpe?g|png)(?:$|[?#])|/download|download=|/blob|getfile|getmedia|"
                   r"file=|loaddocument|show_?pdf|dokument\.", re.I)
# Was sonst noch zum Plan führen kann: Schulen, Karten, Dateien ohne Endung. Der Rest einer Seite
# (Menüs, Teilen-Knöpfe, Ansprechpersonen) kommt nicht in die Funde
WICHTIG = re.compile(r"schul|gymnas|plan|karte|\bmaps?\b|geoportal|arcgis|masterportal|"
                     r"resource|/media/|/files?/|asset|attachment|dokument|document|download|"
                     r"[?&;][cm]?id=", re.I)
# Seiten, auf denen man beim Stöbern weitersucht, die aussichtsreichsten zuerst
THEMEN = [re.compile(m, re.I) for m in (
    r"grundschul", r"\bschulen\b|\bschule\b|schulverwalt|schulamt", r"verkehrssicher|verkehrserz",
    r"bildung|schul", r"mobil|zu-?\s?fu(?:ss|ß)|fu(?:ss|ß)verkehr|verkehr|kinder")]
ANDERES = re.compile(r"musikschul|volkshochschul|vhs|fahrschul|hochschul|schuldner|schulung|ferien|"
                     r"stellen|karriere|kalender|veranstalt|news|presse|bauleit|\.pdf", re.I)
STAND = re.compile(r"(?:Stand|aktualisiert|Letzte Änderung)\D{0,25}"
                   r"\d{1,2}\.\s?\d{1,2}\.\s?20\d\d")
# Hosts, die nach einer Schule heißen, zu der Kinder laufen: grundschule-…, …-schule.de, gs-…
SCHULHOST = re.compile(
    r"(?:grund|gemeinschafts|mittel|real|gesamt|ober|haupt|verbands|regel|stadtteil|foerder|"
    r"sekundar|volks|werkreal)schule|schulzentrum|schulverbund|schulcampus|gymnasium|"
    r"(?:^|[.-])schulen?[.-]|schule[.-]|(?:^|\.)(?:gs|ggs|kgs|egs|ghs|gms|igs|gym)-", re.I)
KEINE_SCHULE = re.compile(
    r"musik|volkshoch|vhs|beruf|fahrschul|hochschul|akademie|tanz|sprachschul|fachschul|hunde|"
    r"reitschul|skischul|surf|segel|flugschul|tauch|schwimm|yoga|kunstschul|malschul|pflege|"
    r"abend|kampf|ballett|koch|baum|mode|heilprak", re.I)
SUCHWORT = "Schulwegplan"  # damit geht die Suche in das Suchfeld einer Webseite
# So wiederholt eine Ergebnisseite, wonach gesucht wurde
ECHO = re.compile(rf"(?:\b(?:für|nach|search|for|eingabe)|such\w*|begriff|wort)\W{{0,12}}"
                  rf"{SUCHWORT}\b", re.I)
SUCHSEITE = re.compile(r"\bsuch(?:e|en|ergebnis\w*|treffer)\b|volltextsuche|gesucht|\bsearch|"
                       r"recherche|vyhled", re.I)
# Behördenwegweiser der Länder: derselbe Text bei jeder Kommune, ob sie einen Plan hat oder nicht.
# Erst das BayernPortal, dann die Zuständigkeitsfinder im Norden, in Rheinland-Pfalz und Thüringen,
# zuletzt Hessen
MUSTERTEXT = re.compile(
    r"schulweg(?:plan,? schulwegprogramm|dienste;? (?:informationen|benennung)|"
    r"sicherheit(?:;|:| -)? beratung)|"
    r"Schulwegplänen?(?: sind|, in denen) Gefahren reduzierte Wege|"
    r"In den Schulen werden Schulwegpläne erarbeitet", re.I)
# Allgemeines zur Verkehrserziehung und Behördenwegweiser, auf die Kommunen verlinken
ALLGEMEIN = re.compile(
    r"//(?:www\.)?(?:gib-acht-im-verkehr|hessenfinder|verwaltungsportal\.hessen)\.de/")

@dataclass(frozen=True)
class Ziel:
    """Eine Gemeinde (8 Ziffern) oder ein Kreis (5 Ziffern) mit Webseite."""

    ags: str
    name: str
    einwohner: int
    lage: tuple[float, float] | None  # Länge, Breite aus Wikidata
    webseite: str


@dataclass
class Seite:
    url: str
    titel: str = ""
    links: list[dict] = field(default_factory=list)  # {text, url} und zeile, wenn nötig
    text: list[str] = field(default_factory=list)  # Stellen mit „Schulwegplan“
    fehler: str = ""


@dataclass
class Fund:
    ags: str
    name: str
    einwohner: int
    webseite: str
    # treffer | nichts | claude_gesperrt | gesperrt | nicht_erreichbar | ohne_webseite
    ergebnis: str = "nichts"
    weg: str = ""  # sitemap | suche | startseite – wie weit die Suche kam
    gesucht: str = ""
    adressen: list[str] = field(default_factory=list)
    seiten: list[Seite] = field(default_factory=list)
    notiz: str = ""
    schulen: list[str] = field(default_factory=list)  # Webseiten, auf die ihre Seiten verlinken


# ---- Liste der Kommunen ----

# P439 Gemeindeschlüssel, P440 Kreisschlüssel, P1388 Regionalschlüssel (für Gemeindeverbände)
# Steht ein Name in allen Sprachen gleich, führt ihn Wikidata nur noch unter „mul“, nicht mehr unter
# „de“. Mehrere Zeilen je Schlüssel sind normal.
ABFRAGE = """PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?schluessel ?de ?mul ?einwohner ?web ?lage WHERE {{
  ?k wdt:{eigenschaft} ?schluessel .
  OPTIONAL {{ ?k rdfs:label ?de . FILTER(LANG(?de) = "de") }}
  OPTIONAL {{ ?k rdfs:label ?mul . FILTER(LANG(?mul) = "mul") }}
  OPTIONAL {{ ?k wdt:P1082 ?einwohner }}
  OPTIONAL {{ ?k wdt:P856 ?web }}
  OPTIONAL {{ ?k wdt:P625 ?lage }}
  MINUS {{ ?k wdt:P576 ?aufgeloest }}
}}"""
PUNKT = re.compile(r"Point\(([-\d.]+) ([-\d.]+)\)", re.I)


def _sparql(abfrage: str) -> list[dict]:
    fehler = []
    for server in SPARQL:
        try:
            r = abruf.hole(server, params={"query": abfrage}, timeout=180,
                           kopf={"Accept": "application/sparql-results+json"})
            return [{k: v["value"] for k, v in z.items()} for z in r.json()["results"]["bindings"]]
        except Exception as e:  # noqa: BLE001 – nächster Server
            fehler.append(f"{server}: {type(e).__name__} {e}"[:300])
    raise RuntimeError("Wikidata nicht erreichbar – " + "; ".join(fehler))


class Angaben(NamedTuple):
    """Was Wikidata zu einer Kommune weiß, leer oder 0 heißt: nichts."""

    name: str
    einwohner: int
    webseite: str
    lage: tuple[float, float] | None = None  # Länge, Breite


def lies_wikidata(zeilen: Iterable[dict]) -> dict[str, Angaben]:
    """Je Schlüssel: größte Einwohnerzahl, kürzeste Adresse der Webseite, erste Lage."""
    je: dict[str, dict] = {}
    for z in zeilen:
        e = je.setdefault(z["schluessel"].strip(),
                          {"name": "", "einwohner": 0, "webs": set(), "lage": None})
        e["name"] = e["name"] or z.get("de") or z.get("mul") or ""
        e["einwohner"] = max(e["einwohner"], int(float(z.get("einwohner") or 0)))
        if (web := z.get("web") or "").startswith("http"):
            e["webs"].add(web)
        if not e["lage"] and (m := PUNKT.match(z.get("lage") or "")):
            e["lage"] = (float(m[1]), float(m[2]))
    return {s: Angaben(e["name"], e["einwohner"],
                       min(e["webs"], key=lambda w: (len(w), w), default=""), e["lage"])
            for s, e in je.items()}


def aus_wikidata() -> dict[str, Angaben]:
    """Schlüssel wie in der Sammlung -> Name, Einwohner, Webseite und Lage aller Gemeinden, Kreise
    und Gemeindeverbände. Manchen Gemeinden fehlt dort der Gemeindeschlüssel, er steckt dann im
    Regionalschlüssel."""
    raus = {}
    for ars, a in lies_wikidata(_sparql(ABFRAGE.format(eigenschaft="P1388"))).items():
        if len(ars) == 12:  # bei Verbänden steht am Ende statt der Gemeinde 000
            raus[ars[:9] if ars.endswith("000") and ars[5] == "5" else ars[:5] + ars[9:]] = a
    for eigenschaft, ziffern in (("P440", 5), ("P439", 8)):
        angaben = lies_wikidata(_sparql(ABFRAGE.format(eigenschaft=eigenschaft)))
        raus |= {s: a for s, a in angaben.items() if len(s) == ziffern and s.isdigit()}
    return raus


# ---- Eine Webseite durchsuchen ----

class Ende(Exception):
    """Genug Abrufe für diese Kommune."""


class Besuch:
    """Zählt und bremst die Abrufe einer Kommune."""

    def __init__(self, pause: float = ABSTAND, hoechstens: int = HOECHSTENS,
                 geduldig: bool = False, dauer: float | None = None):
        self.n = 0
        self.pause = pause
        self.hoechstens = hoechstens
        self.geduldig = geduldig  # auch bei großen Abständen alles holen
        self.schluss = time.monotonic() + dauer if dauer else None
        self.sitzung = abruf.sitzung()
        self.schulen: dict[str, str] = {}  # Host -> Webseite einer Schule, auf die etwas verlinkt

    def hole(self, url: str, timeout: float = 25, **wie) -> abruf.Antwort:
        """`wie`: `daten` und `kopf` für `abruf.hole`"""
        if self.n >= self.hoechstens or (self.schluss and time.monotonic() > self.schluss):
            raise Ende
        if not self.geduldig and (abruf.regeln(url).abstand or 0) > 20 and self.n >= 4:
            raise Ende  # große Abstände: nur das Nötigste
        self.n += 1
        time.sleep(self.pause)
        with abruf.hole(url, sitzung=self.sitzung, stream=True, timeout=timeout, **wie) as r:
            inhalt = b""
            for block in r.iter_content(1 << 16):
                inhalt += block
                if len(inhalt) > MAX_BYTES:
                    break
            r._content = inhalt  # noqa: SLF001 – fertig gelesen, begrenzt
        return r


def _entpackt(r: abruf.Antwort) -> str:
    roh = r.content
    if roh[:2] == b"\x1f\x8b":
        roh = gzip.decompress(roh)
    return roh.decode("utf-8", "replace")


def sitemap_adressen(b: Besuch, webseite: str) -> tuple[list[str], list[str]]:
    """(Adressen mit „schulweg“, alle Adressen) aus den Sitemaps einer Webseite."""
    _, robots = abruf.robots_txt(webseite)
    offen = re.findall(r"^\s*sitemap:\s*(\S+)", robots, re.I | re.M)
    offen = [urllib.parse.urljoin(webseite, u) for u in offen]
    offen = offen or [urllib.parse.urljoin(webseite, "/sitemap.xml")]
    gesehen, alle = set(), []
    while offen and len(gesehen) < SITEMAPS:
        url = offen.pop(0)
        if url in gesehen:
            continue
        gesehen.add(url)
        try:
            text = _entpackt(b.hole(url))
        except (abruf.Netzfehler, abruf.Gesperrt, OSError, EOFError):
            continue
        orte = [o.strip().replace("&amp;", "&")
                for o in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?([^<\]]+)", text)]
        if "<sitemapindex" in text[:3000] or ("<sitemap>" in text and "<url>" not in text):
            # Seiten vor Bildern, Nachrichten und Terminen
            offen += sorted(orte, key=lambda u: bool(re.search(
                r"image|bild|news|termin|event|video|veranstalt|product", u, re.I)))
        else:
            alle += orte
    alle = list(dict.fromkeys(alle))
    return [o for o in alle if SCHULWEG.search(urllib.parse.unquote(o))], alle


def _thema(url: str, text: str, start: str) -> int | None:
    """Wie aussichtsreich ist die Seite beim Stöbern? 0 am meisten, None gar nicht."""
    beides = f"{urllib.parse.unquote(url.split('//', 1)[-1])} {text}"
    if _pfad(url)[0] != _pfad(start)[0] or ANDERES.search(beides):
        return None
    return next((i for i, m in enumerate(THEMEN) if m.search(beides)), None)


def themenseiten(adressen: Iterable[str], start: str) -> list[tuple[int, int, str]]:
    """Seiten über Schule und Verkehr aus einer Sitemap, die oberen Ebenen zuerst, für
    `stoebere`."""
    je: dict[int, list[str]] = {}
    for url in adressen:
        if not DATEI.search(url) and (i := _thema(url, "", start)) is not None:
            je.setdefault(i, []).append(url)
    return [(i, 2, u) for i, urls in je.items()
            for u in sorted(urls, key=lambda u: (u.rstrip("/").count("/"), len(u)))[:JE_THEMA]]


def _zeile(doc) -> dict[str, str]:
    """Adresse -> Text der Tabellenzeile oder des Listenpunkts, wo der Link selbst nichts sagt
    („Dokument herunterladen“)."""
    raus = {}
    for a in doc.iter("a"):
        url, text = (a.get("href") or "").split("#")[0], _text(a)
        for el in a.iterancestors("tr", "li", "dd", "p", "div"):
            ganz = " | ".join(filter(None, map(_text, el))) if el.tag == "tr" else _text(el)
            if len(ganz) > len(text) + 3:
                raus.setdefault(url, personen.ohne(ganz)[:160])
                break
    return raus


def _mit_schulweg(doc, seite: str) -> dict[str, str]:
    """Links einer Seite, die „Schulweg“ nennen – ohne die auf sie selbst (Schriftgröße, Kontrast,
    Blättern)."""
    return {u: t for t, u in _links(doc) if _pfad(u) != _pfad(seite)
            and SCHULWEG.search(f"{urllib.parse.unquote(u)} {t}")}


def merke_schulen(b: Besuch, doc) -> None:
    """Eigene Webseiten der Schulen, auf die eine Seite verlinkt."""
    for _, url in _links(doc):
        host = _pfad(url)[0]
        if SCHULHOST.search(host) and not KEINE_SCHULE.search(host):
            b.schulen.setdefault(host, url)


def aus_der_suche(treffer: list[suchfeld.Treffer], start: str,
                  ) -> tuple[dict[str, str], dict[str, str], list[str]]:
    """Adresse -> Linktext der Treffer, die selbst einen Schulweg nennen, dasselbe für die, bei
    denen nur der Auszug vom Plan spricht, und bis zu drei andere zum Nachsehen."""
    nennt, vage, andere = {}, {}, []
    for t in treffer:
        if re.search(r"such|search", t.url.split("?")[0], re.I) or _pfad(t.url) == _pfad(start):
            continue
        if SCHULWEG.search(f"{urllib.parse.unquote(t.url)} {t.titel}"):
            nennt[t.url] = t.titel
        elif m := PLAN.search(text := ECHO.sub(" ", t.text)):
            vage[t.url] = f"{t.titel} | {auszug(text, m)}"
        elif not DATEI.search(t.url):
            andere.append(t.url)
    return nennt, vage, andere[:3]


def stoebere(b: Besuch, doc, start: str, seiten: int, merke,
             zuerst: Iterable[tuple[int, int, str]] = ()) -> None:
    """Durch die Seiten über Schule und Verkehr, bis ein Link einen Schulwegplan nennt: die in
    `zuerst` (Rang, Ebene, Adresse) und ab der Startseite zwei Ebenen tief. Was dabei auftaucht,
    geht an `merke(links, seite)`."""
    def neue(doc, ebene: int) -> list[tuple[int, int, str]]:
        return [(r, ebene, u) for t, u in _links(doc) if (r := _thema(u, t, start)) is not None]

    gesehen, treffer = {_pfad(start)}, {}
    offen = [*zuerst, *neue(doc, 1)]
    while offen and len(gesehen) <= seiten and not any(_rang(u, t) == 0
                                                       for u, t in treffer.items()):
        offen.sort()
        _, ebene, url = offen.pop(0)
        if _pfad(url) in gesehen:
            continue
        gesehen.add(_pfad(url))
        try:
            r = b.hole(url)
            unten = _dokument(r)
        except (abruf.Gesperrt, abruf.Netzfehler, OSError, ValueError, lxml.etree.LxmlError):
            continue
        if unten is None:
            continue
        merke_schulen(b, unten)
        treffer |= (links := _mit_schulweg(unten, r.url))
        merke(links, r.url)
        if ebene < 2:
            offen += neue(unten, ebene + 1)


def ohne_suchwort(url: str) -> str:
    """Die Adresse, lesbar und ohne das Wort, nach dem dort gesucht wurde."""
    lesbar = urllib.parse.unquote_plus(urllib.parse.unquote_plus(url))
    return re.sub(rf"(=\W*|(?:such\w*|search)/){SUCHWORT}(?=\W*(?:$|[&;#]))", r"\1", lesbar,
                  flags=re.I)


def _nennt_schulweg(url: str, text: str = "") -> bool:
    return bool(SCHULWEG.search(HAUSNUMMER.sub(" ", f"{ohne_suchwort(url)} {text}")))


def _mustertext(url: str, text: str) -> bool:
    return bool(MUSTERTEXT.search(f"{re.sub('[-_]+', ' ', ohne_suchwort(url))} {text}"))


def _nur_gesucht(url: str) -> bool:
    """Teilen-Knopf oder eine Adresse, in der nur das Suchwort vom Schulweg redet."""
    return bool(TEILEN.search(url)) or (
        bool(SCHULWEG.search(urllib.parse.unquote(url))) and not _nennt_schulweg(url))


def brauchbar(s: Seite) -> bool:
    """Kann die Seite zu einem Plan führen? Eine Ergebnisseite nennt den Schulwegplan auch, wenn
    dort keiner ist: Bei ihr zählen nur Links, die von selbst vom Schulweg reden. Die anderen nimmt
    die Funktion heraus, ebenso Teilen-Knöpfe und Mustertexte."""
    s.links = [x for x in s.links if not TEILEN.search(x["url"])
               and not _mustertext(x["url"], x["text"])]
    vom_schulweg = [x for x in s.links if _nennt_schulweg(x["url"], x["text"])]
    if TEILEN.search(s.url) or ALLGEMEIN.search(s.url):
        return False
    if _nennt_schulweg(s.url) and not _mustertext(s.url, f"{s.titel} {' '.join(s.text)}"):
        return True
    if SUCHSEITE.search(f"{ohne_suchwort(s.url)} {s.titel}"):
        s.links = vom_schulweg
        return bool(s.links)
    if _mustertext(s.url, f"{s.titel} {' '.join(s.text)}"):  # verlinkt sind dort auch Erlasse
        return any(DATEI.search(x["url"]) and PLAN.search(f"{ohne_suchwort(x['url'])} {x['text']}")
                   for x in vom_schulweg)
    return bool(vom_schulweg or _nennt_schulweg("", f"{s.titel} {' '.join(s.text)}"))


def wichtig(url: str, text: str = "") -> bool:
    """Kann der Link zu einem Plan führen? Bilder nur, wenn sie so heißen: Alles andere sind Fotos,
    oft mit den Namen derer, die darauf sind oder sie gemacht haben."""
    beides = f"{urllib.parse.unquote(url)} {text}"
    if BILD.search(url):
        return bool(PLAN.search(beides))
    return bool(DATEI.search(url) or WICHTIG.search(beides))


def auszug(text: str, m: re.Match | None = None, umfeld: int = UMFELD) -> str:
    """Der Satz um „Schulwegplan“. Drumherum stehen oft nur Menü, Kontakt oder Namen."""
    if not (m := m or PLAN.search(text)):
        return text if len(text) < 60 else ""  # „Stand: 28.09.2026“
    vor = personen.ersetze(text[max(0, m.start() - umfeld - RAND):m.start()])
    nach = personen.ersetze(text[m.end():m.end() + umfeld + RAND])
    if len(vor) > umfeld:
        vor = re.sub(r"^\S+", "", vor[-umfeld:])  # angeschnittenes Wort
    if len(nach) > umfeld:
        nach = re.sub(r"\S+$", "", nach[:umfeld])
    return f"{KANTE.split(vor + m[0])[-1]}{KANTE.split(nach)[0]}".strip()


def lies_seite(url: str, r: abruf.Antwort, alle: bool = False, umfeld: int = UMFELD) -> Seite:
    """Titel, Textstellen und Links, die nach einem Schulwegplan aussehen. Mit `alle` und auf
    Seiten, die selbst „Schulwegplan“ heißen, jeder Link, der zu einem führen kann."""
    doc = _dokument(r)
    if doc is None:
        return Seite(url, fehler="keine HTML-Seite")
    s = Seite(r.url, (doc.findtext(".//title") or "").strip()[:200])
    for el in list(doc.iter("script", "style", "nav", "header", "footer", "noscript")):
        el.drop_tree()
    adresse, kopf = ohne_suchwort(r.url), f"{s.titel} {' '.join(map(_text, doc.iter('h1')))}"
    planseite = bool(PLAN.search(adresse) or (PLAN.search(kopf)
                                              and not SUCHSEITE.search(f"{adresse} {kopf}")))
    alle = alle or planseite
    zeilen = _zeile(doc) if alle else {}
    for text, link in dict.fromkeys(_links(doc)):
        if _pfad(link) == _pfad(r.url) and not DATEI.search(link):
            continue
        nennt = SCHULWEG.search(urllib.parse.unquote(link)) or SCHULWEG.search(text)
        if nennt or (alle and wichtig(link, text)):
            if personen.KONTAKT.search(text):
                continue
            if personen.nennt(f"{urllib.parse.unquote_plus(link)} {text}"):
                # Der Link nennt eine Person: Text ohne Namen behalten, sonst nur die Seite
                text, link = personen.ohne(text), r.url
            s.links.append({"text": text, "url": link}
                           | ({"zeile": zeilen[link]} if link in zeilen else {}))
    s.links = s.links[:400 if alle else 200]
    ganz = _text(doc)
    letzte = -1000
    for m in PLAN.finditer(ganz):
        if (i := m.start()) - letzte > 300 and len(s.text) < 4:
            s.text.append(personen.ohne(auszug(ganz, m, umfeld)))
            letzte = i
    if m := STAND.search(ganz):
        s.text.append(m[0])
    return s


def _rang(url: str, text: str = "") -> int:
    beides = f"{ohne_suchwort(url)} {text}"
    if (re.search(r"/(?:en|fr|tr|ar|ru|uk|pl|ro|bg|el|it|es|nl|cs)/|bayernportal", url)
            or _mustertext(url, text)):
        return 4  # Übersetzungen und Mustertexte
    if re.search(r"/(?:news|aktuell|presse|termin|veranstalt|meldung)", url, re.I):
        return 3
    return 0 if PLAN.search(beides) else 1 if _nennt_schulweg(url, text) else 2


def varianten(url: str) -> list[str]:
    """Die Adresse und andere Schreibweisen davon: mit und ohne www, http und https. In den Listen
    stehen oft alte Adressen."""
    t = urllib.parse.urlsplit(url)
    hosts = [t.netloc]
    if t.netloc.startswith("www."):
        hosts.append(t.netloc[4:])
    elif t.netloc.count(".") == 1:
        hosts.append(f"www.{t.netloc}")
    return list(dict.fromkeys([url] + [
        urllib.parse.urlunsplit((schema, h, t.path, t.query, ""))
        for h in hosts for schema in ("https", "http")]))


def durchsuche_geduldig(z: Ziel, pause: float = ABSTAND) -> Fund:
    """Zweiter Versuch, gründlicher: mehr Seiten, auch bei großen Abständen in robots.txt.
    Antwortet eine Adresse nicht, die nächste Schreibweise."""
    f = Fund(z.ags, z.name, z.einwohner, z.webseite, "nicht_erreichbar",
             gesucht=date.today().isoformat())
    for url in varianten(z.webseite):
        if fehler := abruf.klopfe(url):
            f.notiz = f.notiz or fehler[:200]
            continue
        f = durchsuche(replace(z, webseite=url), pause, gruendlich=True)
        if f.ergebnis != "nicht_erreichbar":
            break
    return f


def durchsuche(z: Ziel, pause: float = ABSTAND, gruendlich: bool = False) -> Fund:
    f = Fund(z.ags, z.name, z.einwohner, z.webseite, gesucht=date.today().isoformat())
    if not z.webseite:
        f.ergebnis = "ohne_webseite"
        return f
    b = Besuch(pause, HOECHSTENS * (2 if gruendlich else 1), gruendlich, HOECHSTDAUER)
    kandidaten: dict[str, str] = {}  # Adresse -> Linktext
    wo: dict[str, str] = {}  # Adresse -> Seite, auf der sie steht
    vage: dict[str, str] = {}  # wie kandidaten, aber nur der Auszug in der Suche nennt den Plan

    def merke(links: dict[str, str], seite: str) -> None:
        kandidaten.update(links)
        wo.update({u: seite for u in links if u not in wo})

    try:
        try:
            abruf.pruefe(z.webseite)
        except abruf.Gesperrt as e:
            f.ergebnis = ("claude_gesperrt" if "Claude" in str(e) else
                          "nicht_erreichbar" if "nicht erreichbar" in str(e) else "gesperrt")
            f.notiz = str(e)[:200]
            return f
        adressen, alle = sitemap_adressen(b, z.webseite)
        kandidaten |= dict.fromkeys(adressen, "")
        f.weg = "sitemap" if alle else ""
        if not any(_rang(u) == 0 for u in kandidaten):
            r = b.hole(z.webseite)
            doc = _dokument(r)
            f.weg = f.weg or "startseite"
            if doc is not None:
                merke_schulen(b, doc)
                merke(_mit_schulweg(doc, r.url), r.url)
                zuerst = themenseiten(alle, r.url)
                antwort = suchfeld.frage(b.hole, doc, r.content.decode("utf-8", "replace"), r.url,
                                         SUCHWORT)
                if antwort is not None:
                    f.weg = "suche" if f.weg == "startseite" else f"{f.weg}+suche"
                    gefunden, vage, andere = aus_der_suche(antwort, r.url)
                    kandidaten |= gefunden
                    zuerst += [(-1, 2, u) for u in andere]
                if not any(_rang(u, t) == 0 for u, t in kandidaten.items()):
                    f.weg += "+stöbern"
                    stoebere(b, doc, r.url, STOEBERN * (3 if gruendlich else 1), merke, zuerst)
    except Ende:
        f.notiz = "abgebrochen: zu viele Abrufe"
    except abruf.Gesperrt as e:
        f.notiz = str(e)[:200]
    except (abruf.Netzfehler, OSError, ValueError, lxml.etree.LxmlError) as e:
        f.notiz = f"{type(e).__name__}: {e}"[:200]
        if not f.weg:
            f.ergebnis = "nicht_erreichbar"
            return f
    vage = {u: t for u, t in vage.items() if u not in kandidaten}
    kandidaten |= vage
    f.adressen = sorted(kandidaten, key=lambda u: (_rang(u, kandidaten[u]), len(u)))[:60]
    dateien = [u for u in f.adressen if DATEI.search(u)]
    if dateien:  # PDFs nennt die Sitemap oder die Suche direkt
        f.seiten.append(Seite(z.webseite, "(Dateien aus Sitemap oder Suche)", [
            {"text": kandidaten[u], "url": u} | ({"auf": wo[u]} if u in wo else {})
            for u in dateien]))
    for url in [u for u in f.adressen if u not in dateien][:SEITEN]:
        try:
            f.seiten.append(lies_seite(url, b.hole(url)))
        except Ende:
            break
        except (abruf.Gesperrt, abruf.Netzfehler, OSError, ValueError,
                lxml.etree.LxmlError) as e:
            f.seiten.append(Seite(url, fehler=f"{type(e).__name__}: {e}"[:200]))
        if (url not in vage and SCHULWEG.search(kandidaten[url])
                and not _nennt_schulweg(f.seiten[-1].url, f.seiten[-1].titel)):
            # Ein Geoportal etwa sagt nicht selbst, dass es um Schulwege geht, nur der Link dorthin
            f.seiten[-1].links.insert(0, {"text": kandidaten[url], "url": url})
    f.schulen = sorted(b.schulen.values())
    f.seiten = [s for s in f.seiten if brauchbar(s)]
    if f.seiten:
        f.ergebnis = "treffer"
    return f


def _orte(r: abruf.Antwort) -> list[str]:
    """Die Adressen einer Sitemap, sonst nichts."""
    if not r.url.split("?")[0].endswith((".xml", ".xml.gz")):
        return []
    return [o.strip().replace("&amp;", "&")
            for o in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?([^<\]]+)", _entpackt(r))][:5000]


def _rahmen(doc) -> list[tuple[str, str]]:
    """Seiten in Rahmen: Manche Portale zeigen ihre Planliste nur so."""
    return [("(Rahmen)", el.get("src").strip()) for el in doc.iter("iframe", "frame")
            if (el.get("src") or "").strip().startswith("http")]


def lies_seiten(adressen: Iterable[str], folgen: str = "", melde=print,
                umfeld: int = UMFELD) -> dict[str, Seite]:
    """Bekannte Seiten lesen, etwa Planlisten oder eine Sitemap, mit allen Links. Mit `folgen`
    (regulärer Ausdruck) auch die Seiten derselben Webseite, auf die sie damit verlinken,
    höchstens `FOLGEN` je Webseite. Je Webseite nacheinander, mehrere zugleich."""
    abruf.auch_fuer(abruf.KENNUNGEN_CLAUDE)
    muster = re.compile(folgen, re.I) if folgen else None
    je: dict[str, list[str]] = {}
    for url in adressen:
        je.setdefault(urllib.parse.urlsplit(url).netloc, []).append(url)

    def eine(offen: list[str]) -> dict[str, Seite]:
        b = Besuch(hoechstens=FOLGEN + len(offen), geduldig=True)
        gelesen: dict[str, Seite] = {}
        erste = set(offen)
        while offen and len(gelesen) < FOLGEN + len(erste):
            url = offen.pop(0)
            if url in gelesen:
                continue
            try:
                r = b.hole(url)
                if orte := _orte(r):  # eine Sitemap, etwa die eines Portals
                    gelesen[url] = Seite(url, "Sitemap", [{"text": "", "url": o} for o in orte])
                    offen += [o for o in orte if o.endswith(".xml")]
                    continue
                gelesen[url] = lies_seite(url, r, alle=url in erste, umfeld=umfeld)
                doc = _dokument(r) if url in erste else None
                rahmen = _rahmen(doc) if doc is not None else []
                gelesen[url].links += [{"text": t, "url": u} for t, u in rahmen]
                if muster and doc is not None:
                    offen += [u for t, u in rahmen + list(_links(doc))
                              if _pfad(u)[0] == _pfad(r.url)[0]
                              and muster.search(f"{urllib.parse.unquote(u)} {t}")
                              and not DATEI.search(u)]
            except Ende:
                break
            except (abruf.Gesperrt, abruf.Netzfehler, OSError, ValueError,
                    lxml.etree.LxmlError) as e:
                gelesen[url] = Seite(url, fehler=f"{type(e).__name__}: {e}"[:200])
            melde(f"{url}: {len(gelesen[url].links)} Links {gelesen[url].fehler}".strip())
        return gelesen

    with ThreadPoolExecutor(12) as pool:
        return {u: s for g in pool.map(eine, je.values()) for u, s in g.items()}


def je_webseite(ziele: Iterable[Ziel], schon: Iterable[Ziel]) -> tuple[list[Ziel], list[Fund]]:
    """Viele kleine Gemeinden haben nur eine Unterseite bei ihrem Verband. Jede Webseite kommt nur
    einmal dran, die in `schon` nicht noch einmal: (zu durchsuchen, bei anderen mitgesucht)."""
    wer = {_pfad(z.webseite)[0]: z.ags for z in schon if z.webseite}
    dran, mit = [], []
    for z in ziele:
        erste = wer.setdefault(_pfad(z.webseite)[0], z.ags) if z.webseite else z.ags
        if erste == z.ags:
            dran.append(z)
        else:
            mit.append(Fund(z.ags, z.name, z.einwohner, z.webseite, "mitgesucht",
                            gesucht=date.today().isoformat(), notiz=f"Webseite wie {erste}"))
    return dran, mit


def im_kreis(protokoll: dict[str, dict]) -> set[str]:
    """Kommunen, die laut Protokoll bei einer anderen mitgesucht sind, die selbst auf eine andere
    verweist: Diese Webseite hat in Wahrheit niemand durchsucht."""
    return {ags for ags, z in protokoll.items() if z["ergebnis"] == "mitgesucht"
            and protokoll.get(z["notiz"].rpartition(" ")[2], z)["ergebnis"] == "mitgesucht"}


def durchsuche_alle(ziele: list[Ziel], gleichzeitig: int = 80, melde=print,
                    wie=durchsuche) -> list[Fund]:
    """Viele Webseiten zugleich, jede für sich langsam."""
    abruf.auch_fuer(abruf.KENNUNGEN_CLAUDE)

    def eine(z: Ziel) -> Fund:
        try:
            f = wie(z)
        except Exception as e:  # noqa: BLE001 – eine kaputte Webseite hält die anderen nicht auf
            f = Fund(z.ags, z.name, z.einwohner, z.webseite, "nicht_erreichbar",
                     gesucht=date.today().isoformat(), notiz=f"{type(e).__name__}: {e}"[:200])
        melde(f"{z.name}: {f.ergebnis} ({f.weg or '–'}), {len(f.seiten)} Seiten, "
              f"{sum(len(s.links) for s in f.seiten)} Links {f.notiz}".strip())
        return f

    with ThreadPoolExecutor(gleichzeitig) as pool:
        return list(pool.map(eine, ziele))


# ---- Dateien ----

def lies_liste(pfade: Pfade) -> list[Ziel]:
    with (pfade.suche / "kommunen.csv").open(encoding="utf-8", newline="") as f:
        return [Ziel(z["ags"], z["name"], int(z["einwohner"]),
                     (float(z["lon"]), float(z["lat"])) if z["lon"] else None, z["webseite"])
                for z in csv.DictReader(f, delimiter=";")]


def schreibe_liste(pfade: Pfade, ziele: list[Ziel]) -> None:
    pfade.suche.mkdir(parents=True, exist_ok=True)
    with (pfade.suche / "kommunen.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(SPALTEN_LISTE)
        w.writerows([z.ags, z.name, z.einwohner,
                     *([f"{x:.5f}" for x in z.lage] if z.lage else ["", ""]), z.webseite]
                    for z in ziele)


def lies_protokoll(pfade: Pfade) -> dict[str, dict]:
    pfad = pfade.suche / "protokoll.csv"
    if not pfad.is_file():
        return {}
    with pfad.open(encoding="utf-8", newline="") as f:
        return {z["ags"]: z for z in csv.DictReader(f, delimiter=";")}


def _kurz(notiz: str) -> str:
    """Woran es lag, in zwei, drei Worten fürs Protokoll."""
    for muster, kurz in ((r"^HTTPError: (\d{3})", r"abgewiesen (\1)"),
                         (r"nicht erreichbar \(Status (\d+)", r"robots.txt: Status \1"),
                         (r"[Tt]imeout", "Zeitüberschreitung"), (r"SSL", "Zertifikat"),
                         (r"ConnectionError", "keine Verbindung"),
                         (r"sperrt \S+ für (\S+)", r"robots.txt sperrt \1")):
        if m := re.search(muster, notiz):
            return m.expand(kurz) if "\\" in kurz else kurz
    return notiz.split("\n")[0][:60]


def ohne_namen(seiten: list[dict]) -> list[dict]:
    """Letzte Kontrolle, bevor Funde in eine Datei kommen, denn die sind öffentlich: keine Namen und
    nur Links, die zu einem Plan führen können. Zweimal angewandt ändert es nichts mehr."""
    seiten = [s for s in seiten if not personen.nennt(urllib.parse.unquote_plus(s["url"]))]
    for s in seiten:
        s["titel"] = personen.ohne(s["titel"])
        if "text" in s:
            s["text"] = [t for t in (personen.ohne(auszug(x)) for x in s["text"]) if t]
        links = []
        for x in s["links"]:
            text, url = x["text"], x["url"]
            if personen.KONTAKT.search(text) or not wichtig(url, text):
                continue
            if personen.nennt(f"{urllib.parse.unquote_plus(url)} {text}"):
                text, url = personen.ohne(text), s["url"]
            if url:
                zeile = personen.ohne(x.get("zeile", ""))[:160]
                links.append({"text": text, "url": url} | ({"zeile": zeile} if zeile else {}))
                if (auf := x.get("auf")) and not personen.nennt(urllib.parse.unquote_plus(auf)):
                    links[-1]["auf"] = auf  # die Seite, auf der die Datei verlinkt ist
        s["links"] = links
    return seiten


def _json(daten) -> str:
    return json.dumps(daten, ensure_ascii=False, indent=1) + "\n"


def schreibe_seiten(pfade: Pfade, gelesen: dict[str, Seite]) -> None:
    pfade.suche.mkdir(parents=True, exist_ok=True)
    seiten = {url: s for url, seite in gelesen.items() for s in ohne_namen([asdict(seite)])}
    (pfade.suche / "seiten.json").write_text(_json(seiten), "utf-8")


def _ohne_personen(adressen: Iterable[str]) -> list[str]:
    """Ohne Adressen, die jemanden nennen, und ohne Fotos."""
    return [a for a in adressen if not personen.nennt(urllib.parse.unquote_plus(a))
            and not (BILD.search(a) and not wichtig(a))]


DATEINAME = re.compile(r"^.*\.(?:pdf|jpe?g|png|docx?)\s*$", re.I | re.S)
GEHEIM = re.compile(r"/\.(?:env|git|ht\w+)\b", re.I)  # versehentlich verlinkt, nicht weitertragen


def _oeffentlich(fund: dict) -> dict:
    """Ein Fund, wie er veröffentlicht wird: Seiten mit Titel und Links. Textauszüge bleiben
    intern, dort stehen am ehesten noch Namen, die kein Filter kennt. Auch die Suche einer Webseite
    liefert welche, sie stehen im Linktext hinter „ | “. Ist der Linktext ein Dateiname, bleibt er
    weg: Darin stehen manchmal Kürzel von Leuten, die an der Datei gearbeitet haben."""
    kurz = [{"url": s["url"], "titel": s["titel"],
             "links": [x | {"text": DATEINAME.sub("", x["text"].split(" | ")[0])}
                       for x in s["links"] if not GEHEIM.search(x["url"])]}
            for s in fund["seiten"]]
    seiten = [s | {"links": [{"text": x["text"], "url": x["url"]} for x in s["links"]]}
              for s in ohne_namen(kurz)]
    return {k: v for k, v in fund.items() if k not in ("adressen", "notiz", "ort")
            } | {"seiten": seiten}


def funde_oeffentlich(quelle: Path, ziel: Path) -> int:
    """Funde und Protokolle unter `quelle` (suche/) so nach `ziel` schreiben, wie sie veröffentlicht
    werden. Liefert die Zahl der Dateien.

    Was in `schulen/` kein Land hat, ist noch keiner Schule zugeordnet. Darunter sind auch Parteien
    und Zeitungen, das bleibt intern."""
    ohne_land = quelle / "schulen" / ".json"
    dateien = [d for d in sorted(quelle.rglob("*")) if d.is_file() and d != ohne_land]
    for datei in dateien:
        neu = ziel / datei.relative_to(quelle)
        neu.parent.mkdir(parents=True, exist_ok=True)
        if datei == quelle / "protokoll.csv":
            _schreibe_protokoll(neu, lies_protokoll(Pfade(pipeline=quelle.parent)))
            continue
        if datei == quelle / "schulen" / "protokoll.csv":
            with datei.open(encoding="utf-8", newline="") as ein, \
                    neu.open("w", encoding="utf-8", newline="") as aus:
                zeilen = csv.DictReader(ein, delimiter=";")
                w = csv.DictWriter(aus, zeilen.fieldnames, delimiter=";", lineterminator="\n")
                w.writeheader()
                w.writerows(z for z in zeilen if z["land"])
            continue
        if datei.suffix != ".json":
            neu.write_bytes(datei.read_bytes())
            continue
        inhalt = json.loads(datei.read_text("utf-8"))
        neu.write_text(_json([_oeffentlich(f) for f in inhalt] if isinstance(inhalt, list)
                             else _oeffentlich(inhalt)), "utf-8")
    return len(dateien)


def nennt_personen(ordner: Path) -> list[str]:
    """Wo in Funden und Protokollen unter `ordner` (suche/) der Namensfilter noch etwas findet. Vor
    dem Veröffentlichen muss die Liste leer sein."""
    raus = []
    for datei in sorted([*ordner.glob("funde/*.json"), *ordner.glob("schulen/*.json")]):
        vorher = datei.read_text("utf-8")
        inhalt = json.loads(vorher)  # je Kommune ein Fund, je Land eine Liste von Schulen
        for f in inhalt if isinstance(inhalt, list) else [inhalt]:
            f["seiten"] = ohne_namen(f["seiten"])
            if "adressen" in f:
                f["adressen"] = _ohne_personen(f["adressen"])
        if _json(inhalt) != vorher:
            raus.append(f"{datei.parent.name}/{datei.name}")
    for datei in (ordner / "protokoll.csv", ordner / "schulen" / "protokoll.csv"):
        if datei.is_file():
            with datei.open(encoding="utf-8", newline="") as f:
                raus += [f"{datei.relative_to(ordner)}: {z.get('ags') or z.get('osm')}"
                         for z in csv.DictReader(f, delimiter=";")
                         if len(_ohne_personen([z.get("url") or "", z.get("notiz") or ""])) < 2]
    return raus


def schreibe_funde(pfade: Pfade, funde: list[Fund]) -> None:
    """Protokoll fortschreiben, Funde je Kommune ablegen. Antwortet eine Webseite diesmal nicht,
    gilt weiter, was früher dort zu lesen war. Kommunen, die es laut kommunen.csv nicht mehr gibt,
    fallen heraus. Auch Älteres läuft noch einmal durch die Filter für Namen und leere Treffer,
    falls sie seitdem strenger geworden sind."""
    protokoll = lies_protokoll(pfade)
    ordner = pfade.suche / "funde"
    ordner.mkdir(parents=True, exist_ok=True)
    for f in funde:
        vorher = protokoll.get(f.ags, {}).get("ergebnis")
        if f.ergebnis == "nicht_erreichbar" and vorher in ("treffer", "nichts"):
            continue
        protokoll[f.ags] = {
            "ags": f.ags, "name": f.name, "einwohner": f.einwohner, "ergebnis": f.ergebnis,
            "weg": f.weg, "seiten": 0, "links": 0, "gesucht": f.gesucht, "url": "",
            "notiz": _kurz(f.notiz)}
        datei = ordner / f"{f.ags}.json"
        if f.ergebnis == "treffer":
            datei.write_text(_json({k: v for k, v in asdict(f).items() if k != "schulen"}),
                             "utf-8")
        else:
            datei.unlink(missing_ok=True)
    amtlich = {z.ags for z in lies_liste(pfade)}
    for datei in ordner.glob("*.json"):
        if datei.stem not in amtlich:
            datei.unlink()
            continue
        d = json.loads(datei.read_text("utf-8"))
        seiten = [Seite(**s) for s in ohne_namen(d["seiten"])]
        d["seiten"] = [asdict(s) for s in seiten if brauchbar(s)]
        d["adressen"] = [a for a in _ohne_personen(d["adressen"]) if not _nur_gesucht(a)]
        z = protokoll.setdefault(datei.stem, {"ags": datei.stem, "name": d["name"],
                                              "einwohner": d["einwohner"], "gesucht": d["gesucht"]})
        if d["seiten"]:
            z |= {"ergebnis": "treffer", "seiten": len(d["seiten"]),
                  "links": sum(len(s["links"]) for s in d["seiten"]),
                  "url": [*d["adressen"], *(s["url"] for s in d["seiten"])][0]}
            datei.write_text(_json(d), "utf-8")
        else:
            z |= {"ergebnis": "nichts", "seiten": 0, "links": 0, "url": ""}
            datei.unlink()
    _schreibe_protokoll(pfade.suche / "protokoll.csv",
                        {ags: z for ags, z in protokoll.items() if ags in amtlich})
    _schreibe_schulwebseiten(pfade, funde)


def lies_schulwebseiten(pfade: Pfade) -> dict[str, tuple[str, str]]:
    """Host -> (Webseite einer Schule, Schlüssel der Kommune, die auf sie verlinkt)."""
    pfad = pfade.suche / "schulwebseiten.csv"
    if not pfad.is_file():
        return {}
    with pfad.open(encoding="utf-8", newline="") as f:
        return {_pfad(z["webseite"])[0]: (z["webseite"], z["ags"])
                for z in csv.DictReader(f, delimiter=";")}


def _schreibe_schulwebseiten(pfade: Pfade, funde: list[Fund]) -> None:
    alle = lies_schulwebseiten(pfade)
    for f in funde:
        for url in _ohne_personen(f.schulen):
            alle.setdefault(_pfad(url)[0], (url, f.ags))
    with (pfade.suche / "schulwebseiten.csv").open("w", encoding="utf-8", newline="") as aus:
        w = csv.writer(aus, delimiter=";", lineterminator="\n")
        w.writerow(("ags", "webseite"))
        w.writerows(sorted((ags, url) for url, ags in alle.values()))


def _schreibe_protokoll(pfad: Path, protokoll: dict[str, dict]) -> None:
    for z in protokoll.values():
        z["url"] = "".join(_ohne_personen([z["url"]]))
    with pfad.open("w", encoding="utf-8", newline="") as aus:
        w = csv.DictWriter(aus, SPALTEN_PROTOKOLL, delimiter=";", lineterminator="\n", restval="")
        w.writeheader()
        w.writerows(sorted(protokoll.values(), key=lambda z: (-int(z["einwohner"]), z["ags"])))
