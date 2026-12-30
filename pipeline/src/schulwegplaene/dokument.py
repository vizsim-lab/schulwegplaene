"""HTML-Seiten lesen: Text und Links, wie sie die Suche braucht."""

from __future__ import annotations

import base64
import html
import json
import re
import urllib.parse

import lxml.html

from schulwegplaene import abruf

TEILEN = re.compile(r"//(?:www\.)?(?:facebook|twitter|x|linkedin|xing|pinterest|t|telegram|reddit|"
                    r"addtoany)\.\w+/|//(?:api|wa|web)\.?(?:whatsapp)?\.\w+/|readspeaker|translate|"
                    r"plus\.google|google\.\w+/bookmarks|/share/|[?&]referrer=", re.I)


def _pfad(url: str) -> tuple[str, str]:
    t = urllib.parse.urlsplit(url)
    return t.netloc.lower().removeprefix("www."), t.path.rstrip("/")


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
