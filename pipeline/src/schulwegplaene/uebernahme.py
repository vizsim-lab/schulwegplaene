"""Funde in die Sammlung übernehmen: von den Webseiten der Schulen und der Kommunen.

Aus suche/schulen/<LAND>.json (`uebernimm`) und suche/funde/<ags>.json (`uebernimm_kommunen`) werden
Zeilen in config/plaene/ und, wo die Gemeinde noch fehlt, ein Eintrag in config/kommunen/. Ergänzt
wird nur: Was in der Sammlung schon steht, bleibt, wie es ist. Es gilt der stärkste Hinweis:

1. eine Datei, die Schulwegplan heißt
2. eine Datei, deren Link oder Zeile einen Schulwegplan nennt
3. ein PDF auf einer Seite, die Schulwegplan heißt
4. diese Seite selbst

Was die Seite nur erwähnt, wird nicht übernommen. Verlinken mehrere Schulen dieselbe Datei, ist das
ein Plan für alle. Der Bericht nennt jede Übernahme, jemand sieht ihn durch.
"""

from __future__ import annotations

import csv
import json
import re
import textwrap
import urllib.parse
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from schulwegplaene import personen
from schulwegplaene.config import LAENDER, TRENNER, Kommune, Pfade, kommunen, plaene, slug
from schulwegplaene.dokument import _pfad
from schulwegplaene.planliste import lies_link, schreibe, stand_aus_namen
from schulwegplaene.schulseiten import ENDUNG, lies_funde, lies_gemeinden
from schulwegplaene.suche import DATEI, PLAN, lies_liste
from schulwegplaene.verorten import (
    _flach,
    aehnlichkeit,
    alle_schulen,
    gemeindeschluessel,
    woerter,
)
from schulwegplaene.zuordnung import benenne, ist_schule

KEIN_PLAN = re.compile(
    r"elternbrief|infobrief|(?<!mit.)anschreiben|(?<!an)schreiben|\bbrief|hinweis|begleittext|"
    r"erl(?:ä|ae)uter|erkl(?:ä|ae)r|legende|umfrage|frageb|leitfaden|regeln|r(?:ü|ue)ckmeld|"
    r"textteil|auswertung|"
    r"barrierefrei|datenschutz|liniennetz|fahrplan|stadtbus|busplan|stundenplan|anfahrt|"
    r"speise|mensa|anmeld|antrag|logo|icon|banner|infoblatt|checkliste|training|trainer|formular|"
    r"einverst|ferien|termin|schulordnung|hausordnung|helfer|lotsen|handreichung|protokoll|"
    r"einladung|konzept(?!ion)|flyer.?elterntaxi|gefahrenmeld|broschu?ü?re.?bg|versicherung|"
    r"schulwegtipps|verd(?:ä|ae)chtig|der.sichere.schulweg|srm-(?:flyer|stadtplan)|getpreview|"
    r"__prev__|kinderanspr|organigramm|f(?:ö|oe)rderkurs|agenda|schnee|flugblatt|treffzeiten|"
    r"medien.?sicher|hygiene|corona|pausen|berufsweg|laufbus|(?:abschluss|[_-])bericht|"
    r"stellenaus|(?:ü|ue)bergabe|elternratgeber|alt-?bau|\bpm[-_]\d|"
    r"screenshot-|gefahrenpunkt|befragung|einschulungsflyer|arabisch|englisch|russisch|"
    r"t(?:ü|ue)rkisch|ukrainisch|polnisch|rum(?:ä|ae)nisch", re.I)
# Ratgeber und Werkzeuge für alle, keine Pläne einer Schule
ALLGEMEIN = re.compile(r"adac|verkehrswacht|ukbw|unfallkasse|dguv|schulwegtrainer|schulwegplaner|"
                       r"gib-acht|polizei|landtag|bast\.|youtu|km-bw|kultus|baden-wuerttemberg\.de|"
                       r"schulwege\.de|gefahrenstellen|bmdv|deutsche-verkehrswacht|vcd\.org|"
                       r"zu-fuss-zur-schule|google\.|facebook|instagram|wikipedia", re.I)
KEINE_SCHULE = re.compile(r"halle|kunstschul|kita|kindergart|kinderhaus|\bhort|ackerklasse|mensa|"
                          r"\baula|förderverein|baustelle|campus|schulhof|school_lab|junior-club|"
                          r"^(?:alt|neu|an|rund)bau$|^(?:haupt|neben)?gebäude\b", re.I)
# Adressen, die nach Stunden ablaufen, und verkleinerte Vorschaubilder: dann gilt die Seite
LAEUFT_AB = re.compile(r"[?&](?:key-pair-id|signature|expires|x-amz-\w+|token|jwt)=|"
                       r"secured(?:l|ownload)|%22stream%22|\"stream\"", re.I)
VORSCHAU = re.compile(r"-\d{2,4}x\d{2,4}\.\w+$|/_processed_/|/v1/fill/|/cache/|[?&]resize=", re.I)
RAD = re.compile(r"rad(?:-|_|\s)?(?:schul|weg|fahr|route)|fahrrad|schul-?rad|\brad\b", re.I)


DATEIWORT = re.compile(r"schulw|schulrad|radschul|gehschul|"
                       r"^(?:schulen?|grundschule|gs|ggs|swp|rad|geh|weg|wege|zu|fu(?:ß|ss)|plan|pl[aä]ne|plaene|flyer|karte|final|neu|stand|web|"
                       r"print|druck\w*|version|aktuell\w*|gesamt|online|low|res|komprimiert|von|der|die|"
                       r"das|und|des|den|stadt|gemeinde|kopie|seiten?|teil|alle|sj|schuljahr|mit|für|"
                       r"fuer|ab|januar|februar|m(?:ä|ae)rz|april|mai|juni|juli|august|september|"
                       r"oktober|november|dezember)$", re.I)
# Was in Links steht, aber nichts über den Plan sagt
BEIWERK = re.compile(
    r"\b(?:hier|here|klicken?|bitte|download\w*|herunterladen|datei\w*|pdf|jpe?g|png|öffne\w*|ansehen|"
    r"anzeigen|weiterlesen|bild|originalgröße|fenster|neue[mnrs]?|als|im|in|einem|für|fuer|zum|zur|"
    r"unser|neu|aktuell\w*|gesamter?|die|der|des|den|das|adobe|acrobat|page|final|kopie|web|scaled|"
    r"ima?ge?|index|resource|stand|seite|gs|\w*schul-?_?(?:rad)?wege?-?_?(?:pl[aä]ne?|plaene|planung)?"
    r"\w*|[0-9a-f]{6,}|\d+)\b", re.I)


@dataclass(frozen=True)
class Fundplan:
    url: str
    text: str
    staerke: int  # 4 Datei heißt so … 1 nur die Seite


@dataclass
class Bericht:
    neu: list[str] = field(default_factory=list)
    ergaenzt: list[str] = field(default_factory=list)
    ausgelassen: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    plaene: int = 0


def _dateiname(url: str) -> str:
    t = urllib.parse.urlsplit(url)
    return urllib.parse.unquote_plus(t.path.rstrip("/").rsplit("/", 1)[-1])


# Treffer einer Suche und die Leistungsbeschreibung im Bürgerservice heißen nur nach dem Plan
KEINE_PLANSEITE = re.compile(
    r"wp-login|[?&][\w-]*(?:s|q|query|text|highlighter|string|suche)=|/such|/search|suchergebnis|"
    r"search results|schulwegprogramm|/leistung|dienstleistung|\btreffen\b", re.I)
WEG = re.compile(r"schul-?_?(?:rad-?)?wege?|(?:geh|fu(?:ß|ss)|rad)-?wege?|empfehlung", re.I)


def _planseite(seite: dict) -> bool:
    kopf = f"{urllib.parse.unquote_plus(seite['url'])} {seite['titel']}"
    return bool(PLAN.search(urllib.parse.unquote_plus(urllib.parse.urlsplit(seite["url"]).path))
                or (PLAN.search(kopf) and not KEINE_PLANSEITE.search(kopf))
                ) and not re.search(r"wp-login|schulwegprogramm|\btreffen\b", kopf, re.I)


def _ist_datei(url: str) -> bool:
    """Eine Datei, auch ohne Endung – aber nicht Seiten wie „/downloads/“, „/download/eltern/“."""
    t = urllib.parse.urlsplit(url)
    letztes = urllib.parse.unquote(t.path).rstrip("/").rsplit("/", 1)[-1]
    return bool(ENDUNG.search(url) or (DATEI.search(url) and (
        t.query or re.search(r"\d", letztes) or PLAN.search(letztes))))


def _link(url: str) -> str:
    return url.replace(" ", "%20")


def _ist_pdf(url: str) -> bool:
    return bool(re.search(r"\.pdf(?:$|[?#&])", url, re.I))


def gleich(url: str) -> str:
    """Dieselbe Adresse, ob mit http, https, www. oder ohne, „ä“ oder „%C3%A4“."""
    return urllib.parse.unquote(re.sub(r"^https?://(?:www\.)?", "", url))


# Die Suche einer Webseite nennt das Suchwort auch dann, wenn sie nichts findet
SUCHE = re.compile(r"\s*\|.*(?:suchergebnis|search result).*", re.I | re.S)


def plaene_der_schule(fund: dict, hoechstens: int = 40) -> list[Fundplan]:
    """Die Links mit dem stärksten Hinweis."""
    raus: dict[str, Fundplan] = {}
    vage: list[tuple[str, str, int, str]] = []  # nur der Text daneben nennt einen Plan

    def merke(url: str, text: str, staerke: int, seite: str = "") -> None:
        if (LAEUFT_AB.search(url) or VORSCHAU.search(url) or text == "(eingebettet)"
                or personen.nennt(urllib.parse.unquote_plus(url))):
            if not seite.startswith("http"):
                return
            url, text = seite, ""  # Der Link taugt nichts, aber hier steht der Plan
        alt = raus.get(gleich(url))
        if not alt or staerke > alt.staerke or (staerke == alt.staerke and not alt.text):
            raus[gleich(url)] = Fundplan(url, text, staerke)

    for s in fund["seiten"]:
        planseite = _planseite(s)
        for x in s["links"]:
            url, text, zeile = x["url"], SUCHE.sub("", x["text"]), x.get("zeile", "")
            name = _dateiname(url)
            if (not url.startswith("http") or ALLGEMEIN.search(_pfad(url)[0])
                    or KEIN_PLAN.search(name)):
                continue
            heisst_so = bool(PLAN.search(name))
            if KEIN_PLAN.search(text) and not heisst_so:
                continue
            datei = _ist_datei(url)
            if datei and heisst_so:
                merke(url, text, 4, s["url"])
            elif datei and PLAN.search(text):
                merke(url, text, 3, s["url"])
            elif datei and planseite and _ist_pdf(url):
                merke(url, text, 2, s["url"])
            elif datei and PLAN.search(zeile):
                vage.append((url, text, 2, s["url"]))
        if planseite and s["url"].startswith("http") and not ALLGEMEIN.search(_pfad(s["url"])[0]):
            merke(s["url"], "", 1)
    for v in vage:  # viele solche Dateien sind eher eine Bildergalerie als ein Plan
        if len(vage) <= 2 or WEG.search(f"{_dateiname(v[0])} {v[1]}"):
            merke(*v)
    if not raus:
        return []
    beste = max(p.staerke for p in raus.values())
    gute = [p for p in raus.values() if p.staerke >= min(beste, 3)]
    if beste == 2 and (wege := [p for p in gute if WEG.search(f"{_dateiname(p.url)} {p.text}")]):
        gute = wege
    # ein PDF schlägt das Bild daneben, das oft nur die Vorschau ist
    if pdf := [p for p in gute if _ist_pdf(p.url)]:
        gute = pdf
    return gute[:1] if beste == 1 else gute[:hoechstens]


def name_der_schule(fund: dict, gemeinde: str) -> str:
    """Name aus OpenStreetMap; sagt er zu wenig („Grundschule“), mit der Gemeinde dahinter."""
    name = " ".join(fund["name"].replace("|", "/").replace(";", ",").split())
    if not name:
        return f"Schule in {gemeinde}"
    return name if woerter(name) else f"{name} {gemeinde}"


def _worte(name: str) -> set[str]:
    """Was ein Dateiname außer „Schulwegplan“, Jahr und Format sagt."""
    name = re.sub(r"\.\w+$", "", name)
    name = re.sub(r"([a-zäöüß])([A-ZÄÖÜ])", r"\1 \2", re.sub(r"[\W_]+|\d+", " ", name))
    return {_flach(w) for w in name.split() if len(w) > 2 and not DATEIWORT.search(w)}


def _schon_da(p: Fundplan, vorhanden: list[dict], ort: str) -> bool:
    """Schulen stellen oft den Plan der Kommune noch einmal ins Netz: dieselbe Datei oder eine,
    deren Name nur Orte und Schulen nennt, für die es schon einen gibt."""
    name = _dateiname(p.url)
    if name.lower() in {_dateiname(z["datei"]).lower() for z in vorhanden if z["datei"]}:
        return DATEI.search(name) is not None and len(_worte(name)) > 0
    namen = [f"{z['schule']} {z['zusatz']} {z['adresse']}" for z in vorhanden] + [ort]
    worte = _worte(name)
    return bool(vorhanden and worte) and worte <= {w for n in namen for w in _worte(f"{n}.x")}


def _schulen(funde: list[dict], ort: str) -> dict[str, str]:
    """Kennung -> Name. Teile derselben Schule („Nordschule“, „Nordschule, Neubau“) nur einmal."""
    raus: dict[str, str] = {}
    for osm, name in sorted(((f["osm"], name_der_schule(f, ort)) for f in funde),
                            key=lambda x: len(x[1])):
        if not any(name.startswith(n) for n in raus.values()):
            raus[osm] = name
    return {f["osm"]: raus[f["osm"]] for f in funde if f["osm"] in raus}


def _anderer_name(p: Fundplan, ort: str, schulen: dict[str, str], zahl: int, kommunal: set[str],
                  ) -> str:
    """Listet eine Schule die Pläne aller Schulen auf, zählt der Name am Link, nicht ihrer."""
    if zahl < 3:
        return ""
    name = name_aus_link(p, ort)
    if _pfad(p.url)[0] in kommunal:
        return name
    if name == "Alle Schulen" or len(name) > 50 or not SCHULNAME.search(name):
        return ""  # eigene Pläne je Ortsteil
    return name if max(aehnlichkeit(name, s, ort) for s in schulen.values()) < 0.6 else ""


# Größe und Tag des Hochladens, oft an den Namen geklebt: „PlanPDF-Dokument8,90 MB01.07.2025“
DATEIINFO = re.compile(r"[-(\s]*(?:PDF)?[-\s]*(?:Dokument|Datei)?[\s,|]*\d+(?:[.,]\d+)?\s?[KM]B"
                       r"[\s,|]*(\d\d\.\d\d\.20\d\d)\)?", re.I)


def stand(p: Fundplan, heute: date) -> tuple[str, str]:
    """(Stand, Herkunft): Dateiname, Linktext, sonst Monat oder Tag des Hochladens."""
    tag, aus = stand_aus_namen(_dateiname(p.url))
    if not tag:
        _, tag, aus = lies_link(DATEIINFO.sub(" ", p.text), "")
        aus = "seite" if aus == "dateiname" else aus
    if not tag and (m := re.search(r"/(20[0-3]\d)[/-](0[1-9]|1[0-2])/", p.url)):
        tag, aus = f"{m[1]}-{m[2]}", "upload"
    if not tag and (m := re.search(r"(?<!\d)(\d\d)\.(\d\d)\.(20\d\d)", p.text)):
        tag, aus = f"{m[3]}-{m[2]}-{m[1]}", "upload"
    return (tag, aus) if tag and tag <= heute.isoformat() else ("", "")


def _zusatz(p: Fundplan, einziger: bool, vergeben: set[str], schule: str = "") -> str:
    beides = f"{_dateiname(p.url)} {p.text}"
    art = "Radschulwegplan" if RAD.search(beides) else ""
    if einziger:
        return art
    art = art or ("zu Fuß" if re.search(r"\bfu(?:ß|ss)|gehweg|gehschul", beides, re.I) else "")
    if art and art not in vergeben:
        return art
    for text in (p.text, re.sub(r"\.\w+$", "", _dateiname(p.url))):
        text = BEIWERK.sub(" ", lies_link(text, "")[0])
        text = " ".join(re.sub(r"[|;_•]|\(\s*\)|\s-+(?=\s|$)|\s-+(?=\w)", " ", text).split())
        gesehen: set[str] = set()  # „Büchenberg buechenberg“, „Schönau Schönau“
        text = " ".join(w for w in text.split() if len(w) < 4 or not (
            _flach(w) in gesehen or gesehen.add(_flach(w)))).strip(" ,.:-–()")[:50]
        if len(re.sub(r"[^A-Za-zÄÖÜäöüß]", "", text)) > 3 and text not in vergeben | {schule} and (
                aehnlichkeit(text, schule) < 0.8):
            return text
    if "" not in vergeben and not art:
        return ""
    return next(f"Plan {n}" for n in range(2, 99) if f"Plan {n}" not in vergeben)


def _eintrag(code: str, ags: str, name: str, lage: tuple[float, float], heute: date, hinweis: str,
             zugang: str = "einzeln", umfang: int = 0, liste: str = "") -> str:
    return (f'- code: {code}\n  ags: "{ags}"\n  name: {name}\n'
            f"  lage: [{lage[0]:.4f}, {lage[1]:.4f}]\n  zugang: {zugang}\n"
            + (f"  umfang: {umfang}\n" if umfang else "")
            + f"  recherche: {heute.isoformat()}\n  robots: erlaubt\n"
            + (f"  liste: {liste}\n" if liste else "") + _hinweis(hinweis))


def _code_und_name(ags: str, ort: str, codes: set[str], namen: set[str], liste: dict,
                   ) -> tuple[str, str]:
    """Eindeutiger Code und Name. Gibt es den Ort schon, kommt der Kreis dazu. In der Lausitz steht
    in OpenStreetMap auch der sorbische Name: „Hoyerswerda - Wojerecy“."""
    ort = ort.split(" - ")[0]
    code, kreis = slug(ort).replace("-", "_"), liste.get(ags[:5])
    if code in codes or not code[:1].isalpha():
        code += "_" + slug(re.sub(r"(?:Land)?[Kk]reis\s*", "", kreis.name) if kreis
                           else ags[:5]).replace("-", "_")
    if ort in namen and kreis:
        ort = f"{ort} ({kreis.name.replace('Landkreis', 'Kreis')})"
    return code, ort


def _hinweis(text: str) -> str:
    return "  hinweis: >-\n" + textwrap.fill(text, 100, initial_indent="    ",
                                              subsequent_indent="    ") + "\n"


def setze(pfade: Pfade, code: str, **felder: object) -> None:
    """Felder eines Eintrags setzen: vorhandene ersetzen, neue vor `recherche` einfügen."""
    for pfad in (pfade.config / "kommunen").glob("*.yaml"):
        alt = pfad.read_text("utf-8")
        m = re.search(rf"^- code: {re.escape(code)}\n(?:(?!- code: ).*\n?)*", alt, re.M)
        if not m:
            continue
        block = m[0]
        for feld, wert in felder.items():
            neu = _hinweis(str(wert)) if feld == "hinweis" else f"  {feld}: {wert}\n"
            bisher = r"  hinweis: >-\n(?:    .*\n?)*" if feld == "hinweis" else rf"  {feld}: .*\n"
            block, da = re.subn(bisher, lambda _, n=neu: n, block, count=1)
            if not da:
                block = block.replace("  recherche:", f"{neu}  recherche:", 1)
        pfad.write_text(alt[:m.start()] + block + alt[m.end():], "utf-8")
        return


def _schreibe_eintraege(pfade: Pfade, texte: dict[str, str]) -> None:
    for land, text in texte.items():
        pfad = pfade.config / "kommunen" / f"{land}.yaml"
        kopf = (pfad.read_text("utf-8").rstrip("\n") + "\n" if pfad.is_file() else
                f"# {land} – je Kommune oder Kreis ein Eintrag (Felder: ../README.md).\n")
        pfad.write_text(kopf + text, "utf-8")


def lies_verworfen(pfade: Pfade) -> set[str]:
    """Links, die beim Durchsehen herausgefallen sind (config/verworfen.csv): kein Plan, tot,
    doppelt. Sonst kämen sie beim nächsten Übernehmen wieder."""
    pfad = pfade.config / "verworfen.csv"
    if not pfad.is_file():
        return set()
    with pfad.open(encoding="utf-8", newline="") as f:
        return {gleich(z["link"]) for z in csv.DictReader(f, delimiter=";")}


def _mitte(pfade: Pfade, ags: str, funde: list[dict]) -> tuple[float, float]:
    """Die Mitte der Schulen mit Fund; kennt OpenStreetMap davon keine, die aller Schulen dort."""
    punkte = [(f["lon"], f["lat"]) for f in funde if f["lon"]] or [
        (s.lon, s.lat) for s in alle_schulen(pfade) if gemeindeschluessel(s.ars) == ags]
    return tuple(sum(p[i] for p in punkte) / len(punkte) for i in (0, 1))


def uebernimm(pfade: Pfade, heute: date | None = None) -> Bericht:
    heute = heute or date.today()
    b = Bericht()
    gemeinde = lies_gemeinden(pfade)
    liste = {z.ags: z for z in lies_liste(pfade)}
    kommunal = {_pfad(z.webseite)[0] for z in liste.values() if z.webseite}
    alle = kommunen(pfade)
    je_ags = {k.ags: k for k in alle.values()}
    codes, namen = set(alle), {k.name for k in alle.values()}
    links = {gleich(p.link) for p in plaene(pfade)} | lies_verworfen(pfade)
    hat_plan: set[str] = set()
    for ordner in (pfade.lagen, pfade.config / "plaene"):
        for pfad in ordner.glob("*.csv"):
            with pfad.open(encoding="utf-8", newline="") as f:
                hat_plan |= {o.strip() for z in csv.DictReader(f, delimiter=";")
                             for o in (z.get("osm") or "").split("|")}

    je: dict[str, dict[str, list[tuple[dict, Fundplan]]]] = defaultdict(lambda: defaultdict(list))
    funde = lies_funde(pfade)
    benannt = benenne(funde, gemeinde, alle_schulen(pfade))
    gemeinde |= {neu["osm"]: gemeinde[f["osm"]] for f, neu in zip(funde, benannt, strict=True)
                 if f["osm"] in gemeinde}
    fremde = {f["osm"] for f in funde if not ist_schule(f)}
    for f in benannt:
        if f["osm"] in hat_plan:
            b.ausgelassen["Schule hat schon einen Plan"].append(f["name"])
        elif f["osm"] not in gemeinde:
            b.ausgelassen["Gemeinde unbekannt"].append(f["name"])
        elif KEINE_SCHULE.search(f["name"]) or f["osm"] in fremde:
            b.ausgelassen["Objekt ist keine Schule"].append(f["name"])
        elif not (gefunden := plaene_der_schule(f)):
            b.ausgelassen["nur erwähnt"].append(f["name"])
        else:
            for p in gefunden:
                if gleich(p.url) in links:
                    b.ausgelassen["Plan steht schon da oder ist verworfen"].append(f["name"])
                else:
                    je[gemeinde[f["osm"]][0]][gleich(p.url)].append((f, p))

    texte: dict[str, str] = {}
    for ags, je_url in sorted(je.items()):
        if k := je_ags.get(ags):
            code, ort = k.code, k.name
        else:
            ort = gemeinde[next(iter(je_url.values()))[0][0]["osm"]][1]
            code, ort = _code_und_name(ags, ort, codes, namen, liste)
        pfad = pfade.config / "plaene" / f"{code}.csv"
        bisher = []
        if pfad.is_file():
            with pfad.open(encoding="utf-8", newline="") as ein:
                bisher = list(csv.DictReader(ein, delimiter=";"))
        zeilen = []
        zahl = defaultdict(int)
        for treffer in je_url.values():
            for f, _ in treffer:
                zahl[f["osm"]] += 1
        vergeben: dict[str, set[str]] = defaultdict(set)
        for adresse, treffer in je_url.items():
            if adresse in links:
                continue
            links.add(adresse)
            p = max((p for _, p in treffer), key=lambda p: len(p.text))
            if _schon_da(p, bisher, ort):
                b.ausgelassen["Plan der Kommune, noch einmal bei der Schule"].append(
                    f"{ort}: {_dateiname(p.url)}")
                continue
            schulen = _schulen([f for f, _ in treffer], ort.split(" (")[0])
            schule = TRENNER.join(schulen.values())
            if fremd := _anderer_name(p, ort.split(" (")[0], schulen,
                                      min(zahl[f["osm"]] for f, _ in treffer), kommunal):
                schule, schulen = fremd, {}
            zusatz = _zusatz(p, (not schulen or all(zahl[o] == 1 for o in schulen))
                             and not vergeben[schule], vergeben[schule], schule)
            vergeben[schule].add(zusatz)
            tag, aus = stand(p, heute)
            zeilen.append({"schule": schule, "zusatz": zusatz, "adresse": "", "stand": tag,
                           "stand_aus": aus, "datei": _link(p.url),
                           "osm": TRENNER.join(x for x in schulen if not x.startswith("web/"))})
        if not zeilen:
            continue
        da = {slug(f"{z['schule'].split('|')[0]} {z['zusatz']}") for z in bisher}
        zeilen = [z for z in zeilen
                  if slug(f"{z['schule'].split('|')[0]} {z['zusatz']}") not in da]
        if not zeilen:
            continue
        schreibe(pfad, bisher + zeilen)
        if ags in je_ags and bisher and je_ags[ags].umfang == len(bisher):
            # die Zahl der bekannten Pläne: Kommen welche der Schulen dazu, wächst sie mit
            setze(pfade, code, umfang=len(bisher) + len(zeilen))
        b.plaene += len(zeilen)
        kurz = _kurz(zeilen)
        if ags in je_ags:
            b.ergaenzt.append(f"{ort}: {kurz}")
            continue
        punkte = [f for t in je_url.values() for f, _ in t]
        lage = (liste[ags].lage if ags in liste else None) or _mitte(pfade, ags, punkte)
        von_der_stadt = all(_pfad(z["datei"])[0] in kommunal for z in zeilen)
        mehrere = len({f["osm"] for f in punkte}) > 1
        hinweis = (("Die Schulen verlinken" if mehrere else "Die Schule verlinkt")
                   + " einen Plan der Kommune." if von_der_stadt else
                   "Gefunden auf " + ("den Webseiten der Schulen." if mehrere else
                                      "der Webseite der Schule."))
        land = next(k for k, nummer in LAENDER.items() if nummer == ags[:2])
        texte[land] = texte.get(land, "") + "\n" + _eintrag(code, ags, ort, lage, heute, hinweis)
        codes.add(code)
        namen.add(ort)
        b.neu.append(f"{ort} [{code}]: {kurz}")
    _schreibe_eintraege(pfade, texte)
    return b


# ---- Webseiten der Kommunen ----

SCHULNAME = re.compile(r"^(?!.*(?:schulweg|schulrad|standort|plan)).*(?:schule|gymnasium)\b", re.I)
SCHULART = re.compile(r"schul|gymnasi|campus|zentrum|kolleg|\bgs\b|\bggs\b|\bkgs\b", re.I)


VORNEWEG = re.compile(
    r"^\W*(?:(?:anlage|faltblatt|flyer|stadtteil|teilort|ortsteil|stadtplan|plan|karte|"
    r"schulwege?-?pl[aä]ne?|schulwege|der|die|das|für|zur|zum|von)\b[\s:_–-]*)+", re.I)


def name_aus_link(p: Fundplan, ort: str) -> str:
    """Schule oder Ortsteil, für den ein Plan gilt; nennt der Link nichts, gilt er für alle."""
    kandidaten = (lies_link(DATEIINFO.sub(" ", p.text), p.url)[0],
                  lies_link(re.sub(r"\.\w+$", "", _dateiname(p.url)).replace("-", " "), "")[0])
    for k in kandidaten:
        k = re.sub(r"\b(?:final|neu|web|stand|aktuell|kl|a[34]|din|v?\d+)\b|[|;()]", " ", k,
                   flags=re.I)
        k = VORNEWEG.sub("", k)
        k = " ".join(re.sub(r"\bschulwege?-?pl[aä]ne?\b.*$", "", k, flags=re.I).split())
        k = k.strip(" ,.-_–")
        if len(re.sub(r"[^A-Za-zÄÖÜäöüß]", "", k)) < 4 or re.search(
                r"\bhier\b|bild|öffnen|anzeigen|klick|datei|herunter|pdf", k, re.I):
            continue
        if SCHULART.search(k):
            return k[:80]
        if slug(k) == slug(ort) or slug(ort) in slug(k):
            return "Alle Schulen"
        return f"Schulwege in {k[:60]}"
    return "Alle Schulen"


def _zeilen(gefunden: list[Fundplan], ort: str, heute: date) -> list[dict]:
    zeilen, vergeben = [], defaultdict(set)
    for p in gefunden:
        schule = name_aus_link(p, ort)
        zusatz = _zusatz(p, not vergeben[schule], vergeben[schule], schule)
        vergeben[schule].add(zusatz)
        tag, aus = stand(p, heute)
        zeilen.append({"schule": schule, "zusatz": zusatz, "adresse": "", "stand": tag,
                       "stand_aus": aus, "datei": _link(p.url), "osm": ""})
    return zeilen


def _planliste(f: dict) -> str:
    """Die Seite der Kommune mit den Plänen: Sie heißt so, oder alle Dateien stehen auf ihr."""
    eigene = _pfad(f["webseite"])[0]
    seite = next((s["url"] for s in f["seiten"] if s["url"].startswith("https://")
                  and _planseite(s) and _pfad(s["url"])[0] == eigene), "")
    if not seite:
        auf = {x.get("auf", "") for s in f["seiten"] for x in s["links"] if PLAN.search(
            f"{urllib.parse.unquote_plus(x['url'])} {x['text']}")}
        seite = auf.pop() if len(auf) == 1 else ""
    return seite.split("?QUERYSTRING")[0]


def uebernimm_kommunen(pfade: Pfade, heute: date | None = None) -> Bericht:
    """Pläne auf den Webseiten der Kommunen: für Kommunen, die noch fehlen, und für solche, von
    denen bisher nur Pläne einzelner Schulen da sind. Ein Entwurf: Namen von Schulen und Ortsteilen
    kommen aus Linktext und Dateinamen."""
    heute = heute or date.today()
    b = Bericht()
    liste = {z.ags: z for z in lies_liste(pfade)}
    alle = kommunen(pfade)
    je_ags = {k.ags: k for k in alle.values()}
    codes, namen = set(alle), {k.name for k in alle.values()}
    links = {gleich(p.link) for p in plaene(pfade)} | lies_verworfen(pfade)
    land_zu = {nr: land for land, nr in LAENDER.items()}
    texte: dict[str, str] = {}
    for pfad in sorted((pfade.suche / "funde").glob("*.json")):
        f = json.loads(pfad.read_text("utf-8"))
        ags = f["ags"]
        k = je_ags.get(ags)
        if ags not in liste or (k and k.zugang != "einzeln"):
            continue
        gefunden = [p for p in plaene_der_schule(f, 40) if gleich(p.url) not in links]
        if not gefunden:
            b.ausgelassen["nichts, was ein Plan ist"].append(f["name"])
            continue
        if k:
            _ergaenze(pfade, b, k, f, gefunden, heute)
            continue
        if not liste[ags].lage:
            b.ausgelassen["ohne Lage, von Hand eintragen"].append(f["name"])
            continue
        code, ort = _code_und_name(ags, f["name"], codes, namen, liste)
        links |= {gleich(p.url) for p in gefunden}
        zeilen = _zeilen(gefunden, f["name"], heute)
        if len(zeilen) == 1 and not SCHULNAME.search(zeilen[0]["schule"]):
            zeilen[0]["schule"] = "Alle Schulen"  # nicht „Schulwege in Empfehlung“
        land = land_zu[ags[:2]]
        schreibe(pfade.config / "plaene" / f"{code}.csv", zeilen)
        n = len(zeilen)
        hinweis = ("Ein Plan für die ganze Gemeinde." if n == 1
                   and zeilen[0]["schule"] == "Alle Schulen" else
                   "Bisher nur ein Plan gefunden." if n == 1 else
                   f"{n} Pläne auf der Webseite der Gemeinde.")
        texte[land] = texte.get(land, "") + "\n" + _eintrag(
            code, ags, ort, liste[ags].lage, heute, hinweis, "plaene_online", n,
            _planliste(f))
        codes.add(code)
        namen.add(ort)
        b.plaene += n
        b.neu.append(f"{ort} [{code}]: {_kurz(zeilen)}")
    _schreibe_eintraege(pfade, texte)
    return b


def _kurz(zeilen: list[dict]) -> str:
    return "; ".join(f"{z['schule']}{' (' + z['zusatz'] + ')' if z['zusatz'] else ''} "
                     f"{z['stand'] or '–'} {_dateiname(z['datei'])[:60]}" for z in zeilen)


def _ergaenze(pfade: Pfade, b: Bericht, k: Kommune, f: dict, gefunden: list[Fundplan],
              heute: date) -> None:
    """Pläne der Kommune zu denen, die schon von Webseiten der Schulen da sind."""
    pfad = pfade.config / "plaene" / f"{k.code}.csv"
    with pfad.open(encoding="utf-8", newline="") as ein:
        bisher = list(csv.DictReader(ein, delimiter=";"))
    neu = []
    for p in gefunden:
        name = name_aus_link(p, f["name"])
        # Eine Schule, ein Plan, beide vom selben Jahr: Den hat die Gemeinde auch auf ihrer Seite
        jahre = {(stand(p, heute)[0] or bisher[0]["stand"])[:4], bisher[0]["stand"][:4]}
        derselbe = len(gefunden) == len(bisher) == len(jahre) == 1
        if derselbe or p.staerke < 3 or _schon_da(p, bisher, f["name"]) or any(
                aehnlichkeit(name, z["schule"], f["name"]) >= 0.8 for z in bisher):
            b.ausgelassen["Schule hat schon einen Plan"].append(
                f"{k.name}: {name} {_dateiname(p.url)[:60]}")
        else:
            neu.append(p)
    if not neu:
        return
    zeilen = _zeilen(neu, f["name"], heute)
    schreibe(pfad, bisher + zeilen)
    felder = {"zugang": "plaene_online", "umfang": len(bisher) + len(zeilen)}
    if seite := _planliste(f):
        felder["liste"] = seite
    setze(pfade, k.code, **felder, hinweis="Von der Webseite der Gemeinde und denen der Schulen.")
    b.plaene += len(zeilen)
    b.ergaenzt.append(f"{k.name} [{k.code}]: {_kurz(zeilen)}")
