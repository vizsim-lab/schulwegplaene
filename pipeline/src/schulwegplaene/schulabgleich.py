"""Schulen über ihren amtlichen Namen suchen: Vorschläge aus dem Schulabgleich.

Der Schulabgleich (https://schulabgleich.osm-verkehrswende.org) ordnet jede Nacht die Schuldaten der
Länder (JedeSchule) den Schulen in OpenStreetMap zu. Wo OSM nur „Grundschule“ sagt, steht dort der
volle Name samt Adresse. `vorschlaege` gibt ihn den Schulen einer Kommune mit und gleicht noch
einmal ab.

Heraus kommt je offener Schule eine Kennung in OpenStreetMap. Jemand sieht sie an und trägt sie in
die Spalte `osm` der Planliste ein. Die amtlichen Angaben bleiben im Bericht, denn die gemischte
Datei hat laut Projekt keine klare Lizenz. Die Lage in der Karte kommt weiter aus OpenStreetMap.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from dataclasses import dataclass, replace

from schulwegplaene import abruf
from schulwegplaene.config import Plan
from schulwegplaene.verorten import SICHER, Kandidat, adressen, aehnlichkeit, verorte

URL = "https://schulabgleich.osm-verkehrswende.org/datasets/schools_matches.csv"


@dataclass(frozen=True)
class Amtlich:
    """Was die Länder über eine Schule sagen, die OpenStreetMap auch kennt."""

    name: str
    strasse: str = ""  # vergleichbar gemacht wie in verorten.adressen
    nummer: str = ""
    ort: str = ""


@dataclass(frozen=True)
class Vorschlag:
    art: str  # offen: hatte keine Lage | anders: hat eine, der amtliche Name passt aber woandershin
    schule: str
    zusatz: str
    osm: str
    name_osm: str
    amtlich: str
    guete: float


def hole() -> str:
    r = abruf.hole(URL, timeout=300)
    r.encoding = "utf-8-sig"  # die Datei beginnt mit einer Byte-Marke
    return r.text


def lies(text: str) -> dict[str, Amtlich]:
    """Kennung in OSM -> amtliche Angaben. Ohne Zuordnungen, die der Schulabgleich selbst für falsch
    hält (Abstand über einem Kilometer)."""
    raus = {}
    for z in csv.DictReader(io.StringIO(text)):
        if z["category"] != "matched" or z["distance_check"] == "error" or not z["official_name"]:
            continue
        (strasse, nummer), *_ = adressen(z["official_address"]) or [("", "")]
        raus[f"{z['osm_type']}/{z['osm_id']}"] = Amtlich(
            " ".join(z["official_name"].split()), strasse, nummer, z["official_city"].strip())
    return raus


def mit_amtlichen(kandidaten: Iterable[Kandidat], amtlich: dict[str, Amtlich]) -> list[Kandidat]:
    raus = []
    for k in kandidaten:
        if a := amtlich.get(k.osm):
            k = replace(k, namen=tuple(dict.fromkeys((*k.namen, a.name))),
                        strasse=k.strasse or a.strasse, nummer=k.nummer or a.nummer,
                        ort=k.ort or a.ort)
        raus.append(k)
    return raus


def vorschlaege(plaene: list[Plan], kandidaten: list[Kandidat], amtlich: dict[str, Amtlich],
                ort: str = "", mitten: dict[str, tuple[float, float]] | None = None,
                ) -> list[Vorschlag]:
    """Offene Schulen, die über den amtlichen Namen eine Lage bekommen, und verortete, deren
    amtlicher Name nicht passt, während ein anderer genau passt."""
    vorher = verorte(plaene, kandidaten, ort, mitten).treffer
    nachher = verorte(plaene, mit_amtlichen(kandidaten, amtlich), ort, mitten).treffer
    raus = []
    for a, n in zip(vorher, nachher, strict=True):
        if not n.kandidat or a.aus == "fest" or (a.kandidat and a.kandidat.osm == n.kandidat.osm):
            continue
        name = amtlich[n.kandidat.osm].name if n.kandidat.osm in amtlich else ""
        if a.kandidat:
            hier = amtlich.get(a.kandidat.osm)
            if not hier or aehnlichkeit(n.schule, hier.name, ort) >= SICHER:
                continue
        raus.append(Vorschlag("anders" if a.kandidat else "offen", n.schule, n.zusatz,
                              n.kandidat.osm, n.kandidat.namen[0], name, n.guete))
    return raus
