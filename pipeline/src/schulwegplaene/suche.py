"""Kommunen der Reihe nach nach Schulwegplänen durchsuchen -> pipeline/suche/.

Jede Kommune wird gleich durchsucht, und das Ergebnis steht im Protokoll, auch wenn nichts da war.
So bleibt sichtbar, wo schon gesucht wurde:

1. Die Liste suche/kommunen.csv: alle Gemeinden, Kreise und Gemeindeverbände mit Webseite, geholt
   von `stammdaten`
2. `durchsuche`, je Kommune höchstens `HOECHSTENS` Abrufe mit einer Sekunde Abstand:
   a) die Sitemap der Webseite: Adressen mit „schulweg“
   b) ohne Treffer die Startseite und die Suche der Webseite, wenn sie ein einfaches Formular hat
   c) immer noch nichts: von der Startseite aus die Seiten über Schule und Verkehr, zwei Ebenen tief
   d) die gefundenen Seiten: Titel, Textstellen und Links, die nach einem Plan aussehen
   -> suche/protokoll.csv (eine Zeile je Kommune), suche/funde/<ags>.json (nur mit Treffer)

Was gefunden wird, ist ein Hinweis, noch kein Eintrag: Die Funde sieht jemand durch und trägt sie in
config/ ein. Namen von Ansprechpersonen bleiben draußen (`personen`).

Geholt wird nur, was robots.txt erlaubt, auch den Kennungen von Claude (`abruf.auch_fuer`). Kein
Treffer heißt nicht, dass es keine Pläne gibt: Viele Webseiten haben keine Sitemap oder eine Suche,
die nur mit JavaScript läuft (Spalte `weg`), manche weisen den Lauf ab (Spalte `notiz`).
"""

from __future__ import annotations

import base64
import csv
import gzip
import html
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

import lxml.html

from schulwegplaene import abruf, personen
from schulwegplaene.config import Pfade

SPARQL = ("https://query-next.wikidata.org/sparql", "https://qlever.dev/api/wikidata")
SPALTEN_LISTE = ("ags", "name", "einwohner", "lon", "lat", "webseite")
SPALTEN_PROTOKOLL = ("ags", "name", "einwohner", "ergebnis", "weg", "seiten", "links", "gesucht",
                     "url", "notiz")
HOECHSTENS = 30  # Abrufe je Kommune
SITEMAPS = 14  # Teil-Sitemaps je Webseite
SEITEN = 6  # gefundene Seiten je Kommune
STOEBERN = 12  # Seiten beim Stöbern ab der Startseite
FOLGEN = 90  # weitere Seiten je Webseite bei `lies_seiten`
UMFELD = 90  # so viele Zeichen vor und hinter „Schulwegplan“ kommen höchstens mit
RAND = 60  # so viele mehr sieht der Namensfilter, sonst stehen am Rand Nachnamen ohne Vornamen
# Hier endet ein Satz oder ein Block, auch wo die Seite Wörter aneinanderklebt („DownloadsPlan“)
KANTE = re.compile(r"(?<=[.!?|•·»])\s+(?=[A-ZÄÖÜ„])|(?<=[a-zäöüß)])(?=[A-ZÄÖÜ])")
ABSTAND = 1.0  # Sekunden zwischen zwei Abrufen derselben Webseite
BILD = re.compile(r"\.(?:jpe?g|png|gif|webp|svg)(?:$|[?#&])", re.I)
MAX_BYTES = 25_000_000

# nicht: Schulwegweiser (Verzeichnis der Schulen), Schulwegkosten (Fahrkarte), Baumschulweg (Straße)
SCHULWEG = re.compile(r"(?<!baum)schul-?_?weg(?!weis|-?kost)|(?:zu-?fu(?:ss|ß)|weg)-zur-schule",
                      re.I)
# „Schulweg 4“ ist eine Adresse, „Schulweg 1.pdf“ nicht
HAUSNUMMER = re.compile(r"schulweg,?\s+(?:nr\.?\s*)?\d{1,3}(?!\d|\S*\.(?:pdf|jpe?g|png))", re.I)
# Schulweg(e)plan, je nach Kommune auch Schulwegsicherungsplan (Limburg), Schulwegempfehlung
# (Waldshut-Tiengen), Schulwegflyer (Germering) oder Schulwegbeschreibung (Freital)
PLAN = re.compile(r"schul-?_?wege?-?_?(?:sicherungs-?_?)?pl(?:[aäe]|%C3%A4)|"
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
SUCHWORT = "Schulwegplan"  # damit geht die Suche in das Suchfeld einer Webseite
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
SUCHFELD = re.compile(r"^(?:q|qs|s|k|query|suche?|such(?:begriff|wort|text|wörter|en)|sword|text|"
                      r"search\w*|keys?|keywords?|term|stichwort|volltext|fulltext|"
                      r"tx_\w+\[(?:q|sword|query|searchterm)\])$", re.I)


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
                 geduldig: bool = False):
        self.n = 0
        self.pause = pause
        self.hoechstens = hoechstens
        self.geduldig = geduldig  # auch bei großen Abständen alles holen
        self.sitzung = abruf.sitzung()

    def hole(self, url: str, timeout: float = 25) -> abruf.Antwort:
        if self.n >= self.hoechstens:
            raise Ende
        if not self.geduldig and (abruf.regeln(url).abstand or 0) > 20 and self.n >= 4:
            raise Ende  # große Abstände: nur das Nötigste
        self.n += 1
        time.sleep(self.pause)
        with abruf.hole(url, sitzung=self.sitzung, stream=True, timeout=timeout) as r:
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


def sitemap_adressen(b: Besuch, webseite: str) -> tuple[list[str], int]:
    """(Adressen mit „schulweg“, Zahl aller Adressen) aus den Sitemaps einer Webseite."""
    _, robots = abruf.robots_txt(webseite)
    offen = re.findall(r"^\s*sitemap:\s*(\S+)", robots, re.I | re.M)
    offen = [urllib.parse.urljoin(webseite, u) for u in offen]
    offen = offen or [urllib.parse.urljoin(webseite, "/sitemap.xml")]
    gesehen, treffer, alle = set(), [], 0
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
            alle += len(orte)
            treffer += [o for o in orte if SCHULWEG.search(urllib.parse.unquote(o))]
    return list(dict.fromkeys(treffer)), alle


def _dokument(r: abruf.Antwort):
    art = r.headers.get("Content-Type", "html").lower()
    if "html" not in art or not r.content.strip():
        return None
    m = re.search(r"charset=[\"']?([\w-]+)", art + r.content[:3000].decode("latin-1").lower())
    try:
        parser = lxml.html.HTMLParser(encoding=m[1] if m else "utf-8")
    except LookupError:  # erfundene Kodierung
        parser = lxml.html.HTMLParser(encoding="utf-8")
    doc = lxml.html.fromstring(r.content, parser=parser)
    doc.make_links_absolute(r.url, resolve_base_href=True, handle_failures="ignore")
    return doc


def _text(el) -> str:
    return " ".join(el.text_content().split())


def _links(doc) -> list[tuple[str, str]]:
    raus = []
    for a in doc.iter("a", "area"):  # area: Flächen in einer Karte zum Anklicken
        url = (a.get("href") or "").split("#")[0]
        text = " ".join(f"{_text(a)} {a.get('title') or a.get('alt') or ''}".split())[:250]
        url = _ohne_zaehler(url)
        # ohne Register A bis Z, Teilen-Knöpfe und Vorlesedienste
        if url.startswith("http") and not re.fullmatch(r"[A-Z]", text) and not TEILEN.search(url):
            raus.append((text, url))
    return raus


def _ohne_zaehler(url: str) -> str:
    """Manche Webseiten zählen Klicks auf ihre Suchergebnisse über eine Zwischenadresse, die für
    Robots gesperrt ist. Das Ziel steht darin, dafür gelten die Regeln der Zielseite."""
    if m := re.search(r"/output/vt_stats\.php\?query=([^&]+)", url):
        roh = urllib.parse.unquote(m[1])
        try:
            ziel = json.loads(base64.b64decode(roh + "=" * (-len(roh) % 4)))["target"]
        except (ValueError, KeyError, TypeError):
            return url
        return urllib.parse.urljoin(url, html.unescape(ziel))
    return url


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


TEILEN = re.compile(r"//(?:www\.)?(?:facebook|twitter|x|linkedin|xing|pinterest|t|telegram|reddit|"
                    r"addtoany)\.\w+/|//(?:api|wa|web)\.?(?:whatsapp)?\.\w+/|readspeaker|translate|"
                    r"plus\.google|google\.\w+/bookmarks|/share/|[?&]referrer=", re.I)


def _pfad(url: str) -> tuple[str, str]:
    t = urllib.parse.urlsplit(url)
    return t.netloc.lower().removeprefix("www."), t.path.rstrip("/")


def suchadresse(doc, seite: str, begriff: str) -> str | None:
    """Adresse der Suche einer Webseite, wenn sie ein GET-Formular mit einem Textfeld hat."""
    for form in doc.iter("form"):
        if (form.get("method") or "get").lower() != "get":
            continue
        felder = [i for i in form.iter("input") if i.get("name")]
        texte = [i for i in felder if (i.get("type") or "text").lower() in ("text", "search")]
        merkmal = " ".join(form.get(x) or "" for x in ("action", "id", "class", "role", "name"))
        feld = next((i for i in texte if SUCHFELD.match(i.get("name"))), None)
        if feld is None and len(texte) == 1 and re.search(r"such|search", merkmal, re.I):
            feld = texte[0]
        if feld is None:
            continue
        werte = {i.get("name"): i.get("value") or "" for i in felder
                 if (i.get("type") or "").lower() == "hidden"}
        werte[feld.get("name")] = begriff
        ziel = urllib.parse.urljoin(seite, form.get("action") or "").split("#")[0]
        trenner = "&" if "?" in ziel else "?"
        return ziel + trenner + urllib.parse.urlencode(werte)
    return None


def _mit_schulweg(doc, seite: str) -> dict[str, str]:
    """Links einer Seite, die „Schulweg“ nennen – ohne die auf sie selbst (Schriftgröße, Kontrast,
    Blättern)."""
    return {u: t for t, u in _links(doc) if _pfad(u) != _pfad(seite)
            and SCHULWEG.search(f"{urllib.parse.unquote(u)} {t}")}


def stoebere(b: Besuch, doc, start: str, seiten: int, merke) -> None:
    """Ab der Startseite zwei Ebenen tief durch die Seiten über Schule und Verkehr, bis ein Link
    einen Schulwegplan nennt. Was dabei auftaucht, geht an `merke(links, seite)`."""
    def rang(text: str, url: str) -> int | None:
        beides = f"{urllib.parse.unquote(url.split('//', 1)[-1])} {text}"
        if _pfad(url)[0] != _pfad(start)[0] or ANDERES.search(beides):
            return None
        return next((i for i, m in enumerate(THEMEN) if m.search(beides)), None)

    def neue(doc, ebene: int) -> list[tuple[int, int, str]]:
        return [(r, ebene, u) for t, u in _links(doc) if (r := rang(t, u)) is not None]

    gesehen, treffer = {_pfad(start)}, {}
    offen = neue(doc, 1)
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
    if TEILEN.search(s.url):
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
    b = Besuch(pause, HOECHSTENS * (2 if gruendlich else 1), gruendlich)
    kandidaten: dict[str, str] = {}  # Adresse -> Linktext
    wo: dict[str, str] = {}  # Adresse -> Seite, auf der sie steht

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
                merke(_mit_schulweg(doc, r.url), r.url)
                if suche := suchadresse(doc, r.url, SUCHWORT):
                    try:
                        treffer = _dokument(b.hole(suche))
                    except (abruf.Gesperrt, abruf.Netzfehler):
                        treffer = None
                    if treffer is not None:
                        f.weg = "suche" if f.weg == "startseite" else f"{f.weg}+suche"
                        kandidaten |= {u: t for u, t in _mit_schulweg(treffer, suche).items()
                                       if not re.search(r"such|search", u.split("?")[0], re.I)}
                if not any(_rang(u, t) == 0 for u, t in kandidaten.items()):
                    f.weg += "+stöbern"
                    stoebere(b, doc, r.url, STOEBERN * (3 if gruendlich else 1), merke)
    except Ende:
        f.notiz = "abgebrochen: zu viele Abrufe"
    except abruf.Gesperrt as e:
        f.notiz = str(e)[:200]
    except (abruf.Netzfehler, OSError, ValueError, lxml.etree.LxmlError) as e:
        f.notiz = f"{type(e).__name__}: {e}"[:200]
        if not f.weg:
            f.ergebnis = "nicht_erreichbar"
            return f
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
        if SCHULWEG.search(kandidaten[url]) and not _nennt_schulweg(f.seiten[-1].url,
                                                                    f.seiten[-1].titel):
            # Ein Geoportal etwa sagt nicht selbst, dass es um Schulwege geht, nur der Link dorthin
            f.seiten[-1].links.insert(0, {"text": kandidaten[url], "url": url})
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


def durchsuche_alle(ziele: list[Ziel], gleichzeitig: int = 40, melde=print,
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


def _oeffentlich(fund: dict) -> dict:
    """Ein Fund, wie er veröffentlicht wird: Seiten mit Titel und Links. Textauszüge bleiben intern,
    dort stehen am ehesten noch Namen, die kein Filter kennt."""
    seiten = [{"url": s["url"], "titel": s["titel"],
               "links": [{"text": x["text"], "url": x["url"]} for x in s["links"]]}
              for s in ohne_namen(fund["seiten"])]
    return {k: v for k, v in fund.items() if k not in ("adressen", "notiz")} | {"seiten": seiten}


def funde_oeffentlich(quelle: Path, ziel: Path) -> int:
    """Funde und Protokolle unter `quelle` (suche/) so nach `ziel` schreiben, wie sie veröffentlicht
    werden. Liefert die Zahl der Dateien."""
    dateien = [d for d in sorted(quelle.rglob("*")) if d.is_file()]
    for datei in dateien:
        neu = ziel / datei.relative_to(quelle)
        neu.parent.mkdir(parents=True, exist_ok=True)
        if datei == quelle / "protokoll.csv":
            _schreibe_protokoll(neu, lies_protokoll(Pfade(pipeline=quelle.parent)))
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
            datei.write_text(_json(asdict(f)), "utf-8")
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


def _schreibe_protokoll(pfad: Path, protokoll: dict[str, dict]) -> None:
    for z in protokoll.values():
        z["url"] = "".join(_ohne_personen([z["url"]]))
    with pfad.open("w", encoding="utf-8", newline="") as aus:
        w = csv.DictWriter(aus, SPALTEN_PROTOKOLL, delimiter=";", lineterminator="\n", restval="")
        w.writeheader()
        w.writerows(sorted(protokoll.values(), key=lambda z: (-int(z["einwohner"]), z["ags"])))
