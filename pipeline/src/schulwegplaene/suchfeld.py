"""Die Suche einer Webseite fragen, so wie es ein Besucher täte.

`frage` probiert der Reihe nach, was bei Kommunen verbreitet ist:

1. ein Formular auf der Startseite, das die Suche über die Adresse aufruft (GET), oder eins, das
   abgeschickt werden muss (POST, etwa TYPO3 und Contao)
2. zwei Systeme, deren Suchfeld nur mit JavaScript läuft, über dieselbe Schnittstelle, die auch
   ihre Webseite benutzt: Gufi von hitcom (viele Gemeinden in Baden-Württemberg) und Ionas (vor
   allem Hessen, Rheinland-Pfalz und Mecklenburg-Vorpommern)
3. die Suchadresse, die eine Webseite den Suchmaschinen nennt (schema.org), bei WordPress `?s=`
4. eine eigene Suchseite, auf die die Startseite verlinkt

Jeder Abruf geht durch die Prüfung von robots.txt. Viele Webseiten sperren dort ihre Suche, dann
bleibt sie zu. Schnittstellen, die einen Schlüssel verlangen, benutzt `frage` nicht.
"""

from __future__ import annotations

import base64
import html
import json
import re
import urllib.parse
from collections.abc import Callable, Iterator
from typing import NamedTuple

import lxml.etree

from schulwegplaene import abruf
from schulwegplaene.dokument import TEILEN, _dokument, _links, _ohne_zaehler, _pfad, _text

FEHLER = (abruf.Gesperrt, abruf.Netzfehler, OSError, ValueError, lxml.etree.LxmlError)
SUCHFELD = re.compile(
    r"^(?:q|qs|s|k|query|suche?|such(?:begriff|wort|text|wörter|en|feld)|sword|text|search\w*|"
    r"keys?|keywords?|term|stichwort|volltext|fulltext|phrase|publish\[search\]|"
    r"tx_\w+(?:\[\w+\])?\[(?:q|sword|query|searchterm)\])$", re.I)
GUFI = re.compile(r"[\"'](https?://[^\"']+/search/api/search\?pool=[\w-]+)[\"']")
IONAS = re.compile(r"url\"?[=:]\s*\"([^\"]*/:sa2-search/[^\"]*)\"")
VORLAGE = re.compile(r"\"urlTemplate\"\s*:\s*\"([^\"]+)\{search_term_string\}\"")
SUCHLINK = re.compile(r"/(?:volltext)?(?:suche|search)(?:\.\w+)?/?$", re.I)
EIGENE_ZEILE = 1500  # so lang ist höchstens ein Treffer samt Auszug
LISTEN = {"ul", "ol", "dl", "table", "tbody", "main", "body", "html"}


class Treffer(NamedTuple):
    url: str
    titel: str
    text: str = ""  # was auf der Ergebnisseite dabeisteht


def frage(hole: Callable, doc, quelltext: str, seite: str, begriff: str) -> list[Treffer] | None:
    """Treffer der Suche; None, wenn es keine gibt, die sich fragen lässt. `hole` ist der gebremste
    Abruf der Webseite."""
    for weg in (_formular, _gufi, _ionas, _genannt, _suchseite):
        try:
            treffer = weg(hole, doc, quelltext, seite, begriff)
        except FEHLER:
            continue
        if treffer is not None:
            return treffer
    return None


def _formulare(doc, seite: str, begriff: str) -> Iterator[tuple[str, str, dict[str, str]]]:
    """(Methode, Ziel, Felder) der Formulare, die eine Suche sind. Anmeldung, Kontakt und
    Newsletter sind keine."""
    for form in doc.iter("form"):
        felder = [i for i in form.iter("input") if i.get("name")]
        arten = {(i.get("type") or "text").lower() for i in felder}
        if arten & {"password", "email", "file"} or form.find(".//textarea") is not None:
            continue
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
        yield (form.get("method") or "get").lower(), ziel, werte


def suchadresse(doc, seite: str, begriff: str) -> str | None:
    """Adresse der Suche einer Webseite, wenn sie ein GET-Formular mit einem Textfeld hat."""
    return next((ziel + ("&" if "?" in ziel else "?") + urllib.parse.urlencode(werte)
                 for art, ziel, werte in _formulare(doc, seite, begriff) if art == "get"), None)


def _formular(hole, doc, quelltext, seite, begriff) -> list[Treffer] | None:
    if adresse := suchadresse(doc, seite, begriff):
        return _ergebnisse(hole(adresse))
    for art, ziel, werte in _formulare(doc, seite, begriff):
        if art == "post" and _pfad(ziel)[0] == _pfad(seite)[0]:
            return _ergebnisse(hole(ziel, daten=werte))
    return None


def _gufi(hole, doc, quelltext, seite, begriff) -> list[Treffer] | None:
    m = GUFI.search(quelltext.replace("\\/", "/"))
    if not m or _pfad(m[1])[0] != _pfad(seite)[0]:
        return None
    r = hole(m[1], daten=json.dumps({"query": begriff, "limit": 20, "offset": 0}),
             kopf={"Content-Type": "application/json"})
    return _aus_json(r.json().get("results"))


def _ionas(hole, doc, quelltext, seite, begriff) -> list[Treffer] | None:
    if not (m := IONAS.search(quelltext)):
        return None
    ziel = urllib.parse.urljoin(seite, re.sub(r"\{\w+\}", "", m[1]))
    wunsch = {"type": "live", "query": begriff, "offset": 0, "limit": 20, "onlyCustomFields": None,
              "queryOptions": {}} | {x: [] for x in (
                  "facetQueries", "filterQueries", "queryFields", "weightedQueryFields",
                  "sortFields")}
    r = hole(f"{ziel}?query=" + urllib.parse.quote(base64.b64encode(json.dumps(wunsch).encode())))
    return _aus_json(r.json().get("items"))


def _genannt(hole, doc, quelltext, seite, begriff) -> list[Treffer] | None:
    text = quelltext.replace("\\/", "/")
    if "/:sa2-search/" in text:  # nennt eine Adresse, zeigt dort aber nur mit JavaScript etwas
        return None
    if m := VORLAGE.search(text):
        adresse = html.unescape(m[1]) + urllib.parse.quote(begriff)
    elif "/wp-content/" in text:
        adresse = urllib.parse.urljoin(seite, "/?s=") + urllib.parse.quote(begriff)
    else:
        return None
    return _ergebnisse(hole(urllib.parse.urljoin(seite, adresse)))


def _suchseite(hole, doc, quelltext, seite, begriff) -> list[Treffer] | None:
    for _, url in _links(doc):
        if _pfad(url)[0] == _pfad(seite)[0] and SUCHLINK.search(urllib.parse.urlsplit(url).path):
            r = hole(url)
            if (unten := _dokument(r)) is None:
                return None
            wege = (unten, r.content.decode("utf-8", "replace"), r.url, begriff)
            treffer = _formular(hole, *wege)
            return treffer if treffer is not None else _gufi(hole, *wege)
    return None


def _drumherum(a) -> str:
    """Der Text des Treffers, zu dem ein Link gehört: von innen nach außen bis zu dem Block, neben
    dem gleichartige mit eigenen Links stehen."""
    bester = _text(a)
    for el in a.iterancestors():
        if el.tag in LISTEN or len(ganz := _text(el)) > EIGENE_ZEILE:
            break
        bester = ganz
        if el.tag in ("li", "tr", "article") or any(
                x is not el and x.tag == el.tag and x.get("class") == el.get("class")
                and x.find(".//a[@href]") is not None for x in el.getparent()):
            break
    return bester


def _ergebnisse(r: abruf.Antwort) -> list[Treffer]:
    """Die Links einer Ergebnisseite, ohne Menüs."""
    if (doc := _dokument(r)) is None:
        return []
    for el in list(doc.iter("script", "style", "nav", "header", "footer", "noscript")):
        # Manche Webseiten setzen den Titel jedes Treffers in einen eigenen <header>
        if el.tag != "header" or next(el.iterancestors("article", "li"), None) is None:
            el.drop_tree()
    raus: dict[str, Treffer] = {}
    for a in doc.iter("a"):
        url = _ohne_zaehler((a.get("href") or "").split("#")[0])
        if url.startswith("http") and _pfad(url) != _pfad(r.url) and not TEILEN.search(url):
            raus.setdefault(url, Treffer(url, _text(a)[:250], _drumherum(a)))
    return list(raus.values())


def _flach(x, name: str = "") -> Iterator[tuple[str, str]]:
    """Alle Texte in einem JSON-Baum, mit dem Namen ihres Felds."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _flach(v, k)
    elif isinstance(x, list):
        for v in x:
            yield from _flach(v, name)
    elif isinstance(x, str):
        yield name.lower(), " ".join(html.unescape(re.sub(r"<[^>]+>", " ", x)).split())


def _aus_json(liste: list | None) -> list[Treffer]:
    raus = []
    for x in liste or []:
        felder = list(_flach(x))
        url = next((w for n, w in felder if re.search(r"url|link|href", n)
                    and w.startswith("http")), "")
        titel = next((w for n, w in felder if n in ("title", "titel", "name")), "")
        if url:
            raus.append(Treffer(url, titel[:250], " ".join(
                w for _, w in felder if not w.startswith("http"))[:3 * EIGENE_ZEILE]))
    return raus
