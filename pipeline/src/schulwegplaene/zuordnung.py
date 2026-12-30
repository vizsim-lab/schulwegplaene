"""In welcher Gemeinde liegt eine Schule, von der nur die Webseite bekannt ist, und welche ist es?

`weitere` und `spuren` bringen Schulen, die in OpenStreetMap keine Webseite haben (`web/<Host>`).
Postleitzahl und Ort stehen im Impressum, der Name steckt in Titel oder Host. Zugeordnet wird nur,
was eindeutig ist: Den Rest trägt jemand in config/webseiten.csv ein.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from difflib import SequenceMatcher

from schulwegplaene.verorten import Kandidat, _flach, aehnlichkeit, gemeindeschluessel

GENUG = 0.75  # so ähnlich müssen sich die Namen sein
TRENNT = re.compile(r"\s[-–|:·»›/]\s|\s*\|\s*|: ")
SCHULWORT = re.compile(r"schule|schulzentr|gymnasi|kolleg|gesamtsch|campus|"
                       r"\b(?:GS|RS|GMS|SBBZ)\b", re.I)
GRUSS = re.compile(r"^(?:herzlich )?willkommen (?:auf der (?:webseite|homepage) |an |bei |in )?"
                   r"(?:der |des |zur? )?|^(?:startseite|homepage)(?: der)? ", re.I)
# „Freiburg im Breisgau“ heißt im Impressum oft nur „Freiburg“
BEINAME = re.compile(r"\s(?:am|an der|an den|im|in|bei|ob der|vor der|auf der|a\.|i\.|\().*", re.I)

BAUKASTEN = ("22761 Hamburg", "70173 Stuttgart")  # Sitz der Anbieter von Baukasten-Webseiten


class Orte:
    """Findet Gemeinden über ihren Namen, wenn es nur eine so gibt."""

    def __init__(self, gemeinden: Iterable[tuple[str, str]], schulen: Iterable[Kandidat]):
        """`gemeinden`: (Schlüssel, Name). Ortsteile kommen aus den Adressen der Schulen."""
        self.je: dict[str, set[str]] = defaultdict(set)
        ortsteile: dict[str, set[str]] = defaultdict(set)
        for ags, name in gemeinden:
            if len(ags) == 8:
                for n in {name, BEINAME.sub("", name)}:
                    self.je[_flach(n)].add(ags)
        for s in schulen:
            if s.ort:
                ortsteile[_flach(s.ort)].add(gemeindeschluessel(s.ars))
        # Im Titel zählt ein Name nur, wenn auch kein Ortsteil anderswo so heißt
        self.auch = {ort: wo | self.je.get(ort, set()) for ort, wo in ortsteile.items()}
        for ort, wo in ortsteile.items():
            self.je.setdefault(ort, wo)

    def im_impressum(self, ort: str) -> set[str]:
        """„72135 Dettenhausen Telefon“ -> die Gemeinden, die so heißen: der längste Name zählt."""
        if ort.startswith(BAUKASTEN):
            return set()
        worte = _flach(re.sub(r"^\d{5}\s+", "", ort)).split()
        anfang = [" ".join(worte[:n]) for n in range(len(worte), 0, -1)]
        for name in anfang + [n.split("-")[0] for n in anfang]:
            if len(name) > 3 and name in self.je:
                return self.je[name]
        return set()

    def im_text(self, text: str) -> set[str]:
        """Gemeinden, deren Name im Titel oder im Host steht. Kurze Namen sind oft nur Wörter."""
        worte = re.sub(r"[^\w-]+", " ", _flach(text)).split()
        for n in (4, 3, 2, 1):
            for i in range(len(worte) - n + 1):
                name = " ".join(worte[i:i + n])
                if len(name) > 5 and name in self.je:
                    return self.auch.get(name, self.je[name])
        return set()


def gemeinde(fund: dict, orte: Orte) -> str:
    """Schlüssel der Gemeinde oder leer. Impressum und Titel müssen zusammenpassen: Im Impressum
    steht manchmal nur die Agentur, die die Webseite gebaut hat."""
    host = fund["osm"].removeprefix("web/")
    unten = orte.im_impressum(fund.get("ort", ""))
    oben = orte.im_text(fund["name"]) or orte.im_text(
        host.rsplit(".", 1)[0].replace("-", " "))
    beide = unten & oben
    for wahl in (beide, unten if not oben else set(), oben if not unten else set()):
        if len(wahl) == 1:
            return next(iter(wahl))
    return ""


def titelteile(fund: dict) -> list[str]:
    """„Home | Mörikeschule Backnang“ -> [„Mörikeschule Backnang“]: nur, was eine Schule nennt."""
    return [t for t in (GRUSS.sub("", t).strip() for t in TRENNT.split(fund["name"]))
            if SCHULWORT.search(t)]


def schule(fund: dict, schulen: Iterable[Kandidat], ort: str) -> Kandidat | None:
    """Die Schule aus OpenStreetMap, nach der die Webseite heißt. Gibt es dort eine Grund- und eine
    Hauptschule gleichen Namens, zählt der ganze Name."""
    host = re.sub(r"[-.]", " ", fund["osm"].removeprefix("web/").rsplit(".", 1)[0])
    teile = [*titelteile(fund), host]

    def wert(name: str) -> tuple[float, float]:
        return max((round(aehnlichkeit(t, name, ort), 2),
                    SequenceMatcher(None, _flach(t), _flach(name)).ratio()) for t in teile)

    beste = max(((*max(map(wert, s.namen)), s.osm, s) for s in schulen if s.namen),
                key=lambda x: x[:3], default=(0.0, 0.0, "", None))
    return beste[3] if beste[0] >= GENUG else None


def ist_schule(fund: dict) -> bool:
    """Common Crawl kennt auch Zeitungen, Vereine und Behörden, die über Schulwege schreiben: Bei
    einer Schule sagt es der Titel oder der Host („brunnenschule-…“, „gs-…“)."""
    host = fund["osm"].removeprefix("web/")
    return host == fund["osm"] or bool(titelteile(fund) or SCHULWORT.search(
        re.sub(r"[-.]", " ", host)) or re.match(r"(?:[gkg]?gs|gms|rs)[-.]", host))


def benenne(funde: Iterable[dict], gemeinden: dict[str, tuple[str, str]],
            schulen: Iterable[Kandidat]) -> list[dict]:
    """Funde von Webseiten, die OpenStreetMap nicht kennt, bekommen Kennung und Namen der Schule.
    Ist keine sicher, bleibt der Name aus dem Titel und die Lage leer."""
    je: dict[str, list[Kandidat]] = defaultdict(list)
    for s in schulen:
        je[gemeindeschluessel(s.ars)].append(s)
    raus = []
    for f in funde:
        if f["osm"].startswith("web/") and f["osm"] in gemeinden:
            ags, ort = gemeinden[f["osm"]]
            s = schule(f, je[ags], ort)
            if s:
                f = f | {"osm": s.osm, "name": s.namen[0]}
            else:
                f = f | {"name": next(iter(titelteile(f)), "")}
        raus.append(f)
    return raus
