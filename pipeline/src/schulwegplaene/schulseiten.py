"""Webseiten der Schulen nach Schulwegplänen durchsuchen -> pipeline/suche/schulen/.

Viele Pläne stehen nur bei der Schule. Welche Schulen es gibt und wo ihre Webseite liegt, sagt der
Schulabgleich (`schulabgleich`). Je Schule höchstens `HOECHSTENS` Abrufe mit einer Sekunde Abstand:

1. die Startseite: Links, die einen Schulwegplan nennen
2. die Suche der Webseite, wenn sie eine einfache hat, sonst ihre Sitemap
3. nichts gefunden: bis zu `STOEBERN` Seiten für Eltern, Downloads oder Einschulung
4. bis zu `SEITEN` gefundene Seiten lesen

Ergebnis je Land: `<LAND>.json` mit den Funden und `protokoll.csv` mit einer Zeile je Schule, auch
ohne Treffer. Adressen aus den amtlichen Daten stehen nicht darin, nur die gefundenen Seiten.

Webseiten der Kommunen bleiben aus, dort hat `suche` schon nachgesehen. Geholt wird nur, was
robots.txt erlaubt, auch den Kennungen von Claude.
"""

from __future__ import annotations

import csv
import io
import json
import re
import urllib.parse
from collections import Counter, defaultdict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from datetime import date

import lxml.etree

from schulwegplaene import abruf, personen
from schulwegplaene.config import Pfade
from schulwegplaene.suche import (
    DATEI,
    PLAN,
    SCHULWEG,
    SUCHWORT,
    Besuch,
    Ende,
    Seite,
    _dokument,
    _entpackt,
    _json,
    _links,
    _pfad,
    brauchbar,
    lies_liste,
    lies_seite,
    ohne_namen,
    ohne_suchwort,
    suchadresse,
    varianten,
)
from schulwegplaene.verorten import alle_schulen, gemeindeschluessel

HOECHSTENS = 9
SITEMAPS = 3
STOEBERN = 2
SEITEN = 3
FEHLER = (abruf.Gesperrt, abruf.Netzfehler, OSError, EOFError, ValueError, lxml.etree.LxmlError)
# keine Schulen, zu denen Kinder laufen
ANDERE = re.compile(r"musik|volkshoch|\bvhs\b|berufs|beruflich|fahrschul|abend|hochschul|kolleg|"
                    r"akademie|pflege|tanz|sprachschul|fachschul|fachober", re.I)
# „Schulweg 3“ ist oft die Adresse der Schule
ADRESSE = re.compile(r"schulweg(?:[\s+_-]|%20)*(?:nr\.?\s*)?\d", re.I)
ENDUNG = re.compile(r"\.(?:pdf|jpe?g|png|docx?|zip)(?:$|[?#])", re.I)
ELTERN = [re.compile(m, re.I) for m in (
    r"schulweg|sicher zur schule|verkehr", r"download|formular|dokument",
    r"schulanf|einschul|erste klasse|abc-sch", r"eltern|service|infos?\b|organisation")]
PROTOKOLL = ("osm", "land", "ergebnis", "gesucht", "grund")


@dataclass(frozen=True)
class Schule:
    osm: str
    name: str  # wie in OpenStreetMap
    lon: float
    lat: float
    land: str
    webseite: str


@dataclass
class Fund:
    osm: str
    name: str
    lon: float
    lat: float
    land: str
    ergebnis: str = "nichts"  # treffer | nichts | gesperrt | nicht_erreichbar
    gesucht: str = ""
    seiten: list[Seite] = field(default_factory=list)
    grund: str = ""  # warum die Webseite nicht zu lesen war


def schulen(text: str, ohne: Iterable[str] = ()) -> list[Schule]:
    """Schulen mit Webseite aus der Datei des Schulabgleichs, ohne die auf den Hosts in `ohne`."""
    ohne, raus = set(ohne), {}
    for z in csv.DictReader(io.StringIO(text)):
        adresse = (z["osm_website"] or z["official_website"]).split(";")[0].strip()
        if not z["osm_id"] or not adresse or ANDERE.search(f"{z['osm_name']} {z['official_name']}"):
            continue
        if not re.match(r"https?://", adresse, re.I):
            adresse = "https://" + adresse.lstrip("/")
        host = _pfad(adresse)[0]
        if "." not in host or host in ohne or re.search(r"facebook|instagram|google", host):
            continue
        raus.setdefault(f"{z['osm_type']}/{z['osm_id']}", Schule(
            f"{z['osm_type']}/{z['osm_id']}", z["osm_name"], float(z["osm_centroid_lon"]),
            float(z["osm_centroid_lat"]), z["bundesland"], adresse))
    return list(raus.values())


def rang(url: str, text: str = "") -> int | None:
    """0: nennt einen Schulwegplan, 1: nennt den Schulweg, None: nichts davon."""
    beides = f"{ohne_suchwort(url)} {text}"
    if PLAN.search(beides):
        return 0
    return 1 if SCHULWEG.search(beides) and not ADRESSE.search(beides) else None


def _neue(doc, seite: str) -> dict[str, str]:
    return {u: t for t, u in _links(doc) if _pfad(u) != _pfad(seite) and rang(u, t) is not None
            and not re.search(r"[?&]s=|/search/|/feed/|/tag/|/author/", u)}


def _sitemap(b: Besuch, webseite: str) -> dict[str, str]:
    _, robots = abruf.robots_txt(webseite)
    offen = [urllib.parse.urljoin(webseite, u)
             for u in re.findall(r"^\s*sitemap:\s*(\S+)", robots, re.I | re.M)]
    offen = offen or [urllib.parse.urljoin(webseite, "/sitemap.xml")]
    raus: dict[str, str] = {}
    for _ in range(SITEMAPS):
        if not offen:
            break
        try:
            text = _entpackt(b.hole(offen.pop(0)))
        except FEHLER:
            continue
        orte = [o.strip().replace("&amp;", "&")
                for o in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?([^<\]]+)", text)]
        if "<sitemapindex" in text[:3000]:
            offen = sorted(orte, key=lambda u: bool(re.search(
                r"image|news|event|author|user|tag|categor|taxonom", u, re.I))) + offen
        else:
            raus |= {o: "" for o in orte if rang(o) is not None}
    return raus


def _stoebere(b: Besuch, doc, start: str) -> dict[str, str]:
    """Seiten für Eltern, Downloads, Einschulung: Dort steht der Plan oft nur als Datei."""
    offen: dict[tuple[str, str], tuple[int, str]] = {}
    for text, url in _links(doc):
        if _pfad(url)[0] != _pfad(start)[0] or _pfad(url) == _pfad(start) or ENDUNG.search(url):
            continue
        beides = f"{urllib.parse.unquote(url)} {text}"
        if (i := next((i for i, m in enumerate(ELTERN) if m.search(beides)), None)) is not None:
            offen.setdefault(_pfad(url), (i, url))
    raus: dict[str, str] = {}
    for _, url in sorted(offen.values())[:STOEBERN]:
        try:
            r = b.hole(url)
            if (unten := _dokument(r)) is not None:
                raus |= _neue(unten, r.url)
        except FEHLER:
            continue
        if any(rang(u, t) == 0 for u, t in raus.items()):
            break
    return raus


def _eingebettet(doc) -> dict[str, str]:
    """Pläne, die eine Seite nur zeigt: Bilder, die so heißen, und eingebettete PDFs."""
    raus = {}
    for el in doc.iter("img", "iframe", "embed", "object"):
        url = (el.get("data-src") or el.get("src") or el.get("data") or "").split("#")[0]
        text = " ".join(f"{el.get('alt') or ''} {el.get('title') or ''}".split())
        if url.startswith("http") and (rang(url, text) == 0
                                       or (el.tag != "img" and re.search(r"\.pdf", url, re.I))):
            raus.setdefault(url, text or "(eingebettet)")
    return raus


def _nur_plaene(s: Seite, doc) -> Seite:
    """Links, die einen Plan nennen; auf einer Seite über Schulwegpläne jede Datei. Der Text der
    Zeile zählt nur bei Dateien, in Menüs steht dort die ganze Liste."""
    planseite = PLAN.search(f"{urllib.parse.unquote(s.url)} {s.titel}")
    s.links = [x for x in s.links if rang(x["url"], x["text"]) == 0 or (DATEI.search(x["url"])
               and (planseite or PLAN.search(x.get("zeile", ""))))]
    da = {x["url"] for x in s.links}
    s.links += [{"text": personen.ohne(x), "url": u} for u, x in _eingebettet(doc).items()
                if u not in da and not personen.nennt(f"{urllib.parse.unquote_plus(u)} {x}")]
    return s


def _grund(e: Exception) -> str:
    """Kurz, was schiefging: „404“, „Zeitüberschreitung“, „robots.txt: Status 503“."""
    text = str(e)
    if m := re.search(r"nicht erreichbar \((.*?)\)", text):
        return f"robots.txt: {m[1]}"[:60]
    if m := re.search(r"\b([45]\d\d) (?:Client|Server) Error", text):
        return m[1]
    for muster, kurz in ((r"getaddrinfo|Name or service|resolve", "Adresse gibt es nicht"),
                         (r"timed? ?out", "Zeitüberschreitung"), (r"SSL|certificate", "Zertifikat"),
                         (r"robots\.txt sperrt", "robots.txt sperrt")):
        if re.search(muster, text, re.I):
            return kurz
    return type(e).__name__


def durchsuche_geduldig(s: Schule, pause: float = 1.0) -> Fund:
    """Zweiter Versuch: Antwortet eine Adresse nicht, die nächste Schreibweise."""
    f = Fund(s.osm, s.name, s.lon, s.lat, s.land, "nicht_erreichbar", date.today().isoformat())
    for url in varianten(s.webseite):
        if fehler := abruf.klopfe(url):
            f.grund = f.grund or _grund(OSError(fehler))
            continue
        f = durchsuche(replace(s, webseite=url), pause)
        if f.ergebnis != "nicht_erreichbar":
            break
    return f


def durchsuche(s: Schule, pause: float = 1.0) -> Fund:
    f = Fund(s.osm, s.name, s.lon, s.lat, s.land, gesucht=date.today().isoformat())
    b = Besuch(pause, HOECHSTENS)
    gefunden: dict[str, str] = {}

    def genug() -> bool:
        return any(rang(u, t) == 0 for u, t in gefunden.items())

    try:
        r = b.hole(s.webseite, timeout=20)
        if (doc := _dokument(r)) is None:
            return f
        gefunden |= _neue(doc, r.url)
        wordpress = b"wp-content" in r.content
        if not genug():
            suche = (urllib.parse.urljoin(r.url, f"/?s={SUCHWORT}") if wordpress
                     else suchadresse(doc, r.url, SUCHWORT))
            if suche:
                try:
                    if (treffer := _dokument(b.hole(suche))) is not None:
                        gefunden |= _neue(treffer, suche)
                except FEHLER:
                    pass
        if not genug() and not wordpress:
            gefunden |= _sitemap(b, r.url)
        if not genug():
            gefunden |= _stoebere(b, doc, r.url)
    except Ende:
        pass
    except abruf.Gesperrt as e:
        f.ergebnis = "nicht_erreichbar" if "nicht erreichbar" in str(e) else "gesperrt"
        f.grund = _grund(e)
        return f
    except FEHLER as e:
        f.ergebnis, f.grund = "nicht_erreichbar", _grund(e)
        return f

    der_reihe_nach = sorted(gefunden, key=lambda u: (rang(u, gefunden[u]), len(u)))
    dateien = [u for u in der_reihe_nach if DATEI.search(u) and rang(u, gefunden[u]) == 0]
    if dateien:
        f.seiten.append(Seite("", "(Dateien)", [
            {"text": personen.ohne(gefunden[u]), "url": u} for u in dateien[:20]
            if not personen.nennt(f"{urllib.parse.unquote_plus(u)} {gefunden[u]}")]))
    for url in [u for u in der_reihe_nach if not DATEI.search(u)][:SEITEN]:
        try:
            r = b.hole(url)
            seite = lies_seite(url, r)
            if (doc := _dokument(r)) is not None:
                seite = _nur_plaene(seite, doc)
        except Ende:
            break
        except FEHLER:
            continue
        if seite.links or seite.text or rang(seite.url, seite.titel) == 0:
            f.seiten.append(seite)
    f.seiten = [s for s in f.seiten if brauchbar(s)]
    if f.seiten:
        f.ergebnis = "treffer"
    return f


def durchsuche_alle(liste: list[Schule], gleichzeitig: int = 80, melde=print,
                    wie=durchsuche) -> list[Fund]:
    """Viele Webseiten zugleich, Schulen auf demselben Host nacheinander."""
    abruf.auch_fuer(abruf.KENNUNGEN_CLAUDE)
    je: dict[str, list[Schule]] = defaultdict(list)
    for s in liste:
        je[_pfad(s.webseite)[0]].append(s)
    fertig = Counter()

    def einer(meine: list[Schule]) -> list[Fund]:
        raus = []
        for s in meine:
            try:
                f = wie(s)
            except Exception as e:  # noqa: BLE001 – eine kaputte Webseite hält die anderen nicht auf
                f = Fund(s.osm, s.name, s.lon, s.lat, s.land, "nicht_erreichbar",
                         date.today().isoformat(), grund=_grund(e))
            raus.append(f)
            fertig[f.ergebnis] += 1
            if sum(fertig.values()) % 250 == 0:
                melde(f"{sum(fertig.values())} von {len(liste)}: {dict(fertig)}")
        return raus

    with ThreadPoolExecutor(gleichzeitig) as pool:
        return [f for fs in pool.map(einer, je.values()) for f in fs]


def lies_protokoll(pfade: Pfade) -> dict[str, dict]:
    pfad = pfade.suche / "schulen" / "protokoll.csv"
    if not pfad.is_file():
        return {}
    with pfad.open(encoding="utf-8", newline="") as ein:
        return {z["osm"]: z for z in csv.DictReader(ein, delimiter=";")}


def schreibe(pfade: Pfade, funde: list[Fund], ergaenze: bool = False) -> None:
    """Funde je Land ablegen, Protokoll fortschreiben. Mit `ergaenze` bleiben die Funde der Schulen
    stehen, die in diesem Lauf nicht dran waren, soweit sie noch durch die Filter kommen."""
    ordner = pfade.suche / "schulen"
    ordner.mkdir(parents=True, exist_ok=True)
    dran = {f.osm for f in funde}
    protokoll = lies_protokoll(pfade)
    protokoll |= {f.osm: {k: getattr(f, k) for k in PROTOKOLL} for f in funde}
    for land in {f.land for f in funde}:
        datei = ordner / f"{land}.json"
        alt = json.loads(datei.read_text("utf-8")) if ergaenze and datei.is_file() else []
        neu = [asdict(f) for f in funde if f.land == land and f.ergebnis == "treffer"]
        alle = [f for f in alt if f["osm"] not in dran] + neu
        datei.write_text(_json(sorted(alle, key=lambda f: f["osm"])), "utf-8")
    for datei in ordner.glob("*.json"):  # auch die der anderen Länder vom letzten Lauf
        alle, leer = json.loads(datei.read_text("utf-8")), []
        for f in alle:
            seiten = [Seite(**s) for s in ohne_namen(f["seiten"])]
            f["seiten"] = [asdict(s) for s in seiten if brauchbar(s)]
            if not f["seiten"]:
                leer.append(f["osm"])
        datei.write_text(_json([f for f in alle if f["seiten"]]), "utf-8")
        protokoll |= {osm: protokoll[osm] | {"ergebnis": "nichts"} for osm in leer
                      if osm in protokoll}
    with (ordner / "protokoll.csv").open("w", encoding="utf-8", newline="") as aus:
        w = csv.DictWriter(aus, PROTOKOLL, delimiter=";", lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(protokoll.values(), key=lambda z: (z["land"], z["osm"])))


def lies_funde(pfade: Pfade) -> list[dict]:
    return [f for p in sorted((pfade.suche / "schulen").glob("*.json"))
            for f in json.loads(p.read_text("utf-8"))]


def lies_gemeinden(pfade: Pfade) -> dict[str, tuple[str, str]]:
    """Kennung der Schule in OSM -> (amtlicher Gemeindeschlüssel, Name der Gemeinde)."""
    pfad = pfade.suche / "schulen" / "gemeinden.csv"
    if not pfad.is_file():
        return {}
    with pfad.open(encoding="utf-8", newline="") as f:
        return {z["osm"]: (z["ags"], z["gemeinde"]) for z in csv.DictReader(f, delimiter=";")}


def gemeinden(pfade: Pfade) -> tuple[int, int]:
    """In welcher Gemeinde liegen die Schulen mit Fund? (zugeordnet, offen)"""
    da, funde = lies_gemeinden(pfade), lies_funde(pfade)
    namen = {z.ags: z.name for z in lies_liste(pfade)}
    ags = {s.osm: gemeindeschluessel(s.ars) for s in alle_schulen(pfade)}
    da |= {f["osm"]: (a, namen.get(a, "")) for f in funde if (a := ags.get(f["osm"]))}
    pfad = pfade.suche / "schulen" / "gemeinden.csv"
    with pfad.open("w", encoding="utf-8", newline="") as aus:
        w = csv.writer(aus, delimiter=";", lineterminator="\n")
        w.writerow(("osm", "ags", "gemeinde"))
        w.writerows((osm, *da[osm]) for osm in sorted(da))
    return len(da), sum(f["osm"] not in da for f in funde)
