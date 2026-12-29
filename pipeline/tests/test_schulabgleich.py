"""Vorschläge aus dem Schulabgleich: amtliche Namen helfen, wo OpenStreetMap zu wenig sagt."""

from schulwegplaene import schulabgleich as s
from schulwegplaene.config import Plan
from schulwegplaene.verorten import Kandidat

CSV = """category,distance_check,osm_type,osm_id,official_name,official_address,official_city
matched,ok,way,1,"Städt. Gemeinschaftsgrundschule Bielstein",Schulstraße 4,Wiehl
matched,error,way,2,"Grundschule Falsch",Weg 1,Wiehl
matched,ok,way,3,"Realschule  Wiehl",Hauptstr. 7a,Wiehl
official_only,,,,"Schule ohne Eintrag",Weg 2,Wiehl
"""


def plan(schule, adresse="", osm=()):
    return Plan("x", (schule,), "", adresse, None, None, "https://example.org/a.pdf", True, osm)


def test_lies():
    amtlich = s.lies(CSV)
    assert set(amtlich) == {"way/1", "way/3"}
    assert amtlich["way/3"] == s.Amtlich("Realschule Wiehl", "hauptstrasse", "7a", "Wiehl")


def test_vorschlag_fuer_offene_schulen():
    kandidaten = [Kandidat("way/1", ("Grundschule",), 7.5, 50.9),
                  Kandidat("way/3", ("Realschule",), 7.6, 50.9)]
    v = s.vorschlaege([plan("Grundschule Bielstein"), plan("Grundschule Oberwiehl"),
                       plan("Schule am Markt", "Hauptstraße 7a")], kandidaten, s.lies(CSV), "Wiehl")
    assert [(x.art, x.schule, x.osm, x.amtlich) for x in v] == [
        ("offen", "Grundschule Bielstein", "way/1", "Städt. Gemeinschaftsgrundschule Bielstein"),
        ("offen", "Schule am Markt", "way/3", "Realschule Wiehl")]


def test_festes_bleibt():
    kandidaten = [Kandidat("way/1", ("Grundschule",), 7.5, 50.9)]
    assert s.vorschlaege([plan("Grundschule Bielstein", osm=("way/1",))], kandidaten,
                         s.lies(CSV)) == []
