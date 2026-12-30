"""Kommandozeile: `uv run schulwegplaene <Befehl>` (aus pipeline/), Überblick mit `--help`."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Annotated

import typer

from schulwegplaene import abruf
from schulwegplaene import site as site_
from schulwegplaene import verorten as verorten_
from schulwegplaene.config import LAENDER, Kommune, Pfade, kommunen, plaene

app = typer.Typer(add_completion=False, no_args_is_help=True)
NurPruefen = Annotated[bool, typer.Option(help="nur vergleichen, nichts schreiben")]


@app.command()
def site(nur_pruefen: NurPruefen = False) -> None:
    """Kartendaten nach public/data/ schreiben (`--nur-pruefen`: Exit-Code 1, wenn sie nicht zur
    Konfiguration passen)."""
    pfade = Pfade()
    index = site_.baue(pfade)
    n = {k: len(index[k]["werte"]) for k in ("kommunen", "plaene", "orte")}
    typer.echo(f"{n['kommunen']} Kommunen, {n['plaene']} Pläne, {n['orte']} Orte in der Karte")
    if nur_pruefen:
        if alt := site_.veraltet(pfade):
            typer.echo(f"{', '.join(alt)} passt nicht zur Konfiguration: "
                       "`uv run schulwegplaene site`")
            raise typer.Exit(1)
        return
    for pfad in site_.schreibe(pfade):
        typer.echo(f"{pfad.relative_to(pfade.repo)}: {pfad.stat().st_size / 1000:.0f} kB")


@app.command()
def stammdaten(nur_grenzen: Annotated[bool, typer.Option(
        help="die Schulen nicht neu holen, nur neu zuordnen")] = False) -> None:
    """Alle Gemeinden, Kreise und Schulen in Deutschland holen -> pipeline/osm/ und
    pipeline/suche/kommunen.csv. Lädt rund 4,5 GB, am besten in GitHub Actions."""
    from schulwegplaene import abruf
    from schulwegplaene import stammdaten as stamm

    stamm.hole(Pfade(), lambda t: print(t, flush=True), nur_grenzen)
    for zeile in abruf.bericht():
        typer.echo(zeile)


@app.command()
def flaechen() -> None:
    """Vereinfachte Grenzen der Gemeinden und Kreise vom BKG -> public/data/flaechen.json."""
    from schulwegplaene import flaechen as flaechen_

    ziel = flaechen_.hole(Pfade())
    typer.echo(f"{ziel.name}: {ziel.stat().st_size / 1000:.0f} kB")


@app.command()
def verorten(kommune: Annotated[list[str] | None, typer.Option(help="nur diese (Code)")] = None,
             ) -> None:
    """Schulen über OpenStreetMap verorten -> pipeline/lagen/."""
    from schulwegplaene import suche

    pfade = Pfade()
    je: dict[str, list] = defaultdict(list)
    for p in plaene(pfade):
        je[p.kommune].append(p)
    gemeinden = suche.lies_liste(pfade)
    for code, k in kommunen(pfade).items():
        if not je[code] or (kommune and code not in kommune):
            continue
        schulen = verorten_.schulen_in(pfade, k)
        e = verorten_.verorte(je[code], schulen, k.name, _mitten(k, gemeinden))
        verorten_.schreibe(pfade, code, e)
        typer.echo(f"{k.name}: {len(e.treffer) - len(e.offen)} von {len(e.treffer)} Schulen "
                   f"verortet ({len(schulen)} in OpenStreetMap)")
        for t in e.offen:
            typer.echo(f"  offen: {t.schule} {t.zusatz}".rstrip()
                       + (f" – {t.naechster}" if t.naechster else ""))
    for datei in pfade.lagen.glob("*.csv"):
        if not je[datei.stem]:
            datei.unlink()  # die Kommune hat keine Pläne mehr


def _mitten(k: Kommune, gemeinden: list) -> dict[str, tuple[float, float]] | None:
    """In Kreisen und Verbänden: Name -> Mitte der Gemeinden im Kreis, sonst None."""
    return None if len(k.ags) == 8 else {
        z.name: z.lage for z in gemeinden
        if len(z.ags) == 8 and z.ags[:5] == k.ags[:5] and z.lage}


@app.command()
def schulabgleich() -> None:
    """Offene Schulen über den amtlichen Namen suchen: Vorschläge für die Spalte osm."""
    from schulwegplaene import schulabgleich as abgleich
    from schulwegplaene import suche

    pfade = Pfade()
    amtlich = abgleich.lies(abgleich.hole())
    gemeinden = suche.lies_liste(pfade)
    je: dict[str, list] = defaultdict(list)
    for p in plaene(pfade):
        je[p.kommune].append(p)
    n = Counter()
    typer.echo("art;kommune;schule;zusatz;osm;name_osm;amtlich;guete")
    for code, k in kommunen(pfade).items():
        if not je[code]:
            continue
        for v in abgleich.vorschlaege(je[code], verorten_.schulen_in(pfade, k), amtlich, k.name,
                                      _mitten(k, gemeinden)):
            n[v.art] += 1
            typer.echo(";".join((v.art, code, v.schule, v.zusatz, v.osm, v.name_osm, v.amtlich,
                                 f"{v.guete:.2f}")))
    typer.echo(f"Schulabgleich: {len(amtlich)} Schulen, Vorschläge: {n['offen']} für offene, "
               f"{n['anders']} mit anderer Lage")


@app.command()
def schulen(land: Annotated[list[str], typer.Option(help="Kürzel wie BW, mehrfach möglich")],
            hoechstens: Annotated[int, typer.Option(help="nur so viele, zum Ausprobieren")] = 0,
            nochmal: Annotated[bool, typer.Option(
                help="nur Schulen, deren Webseite beim letzten Mal nicht antwortete")] = False,
            neu: Annotated[bool, typer.Option(
                help="nur Schulen, die noch nicht dran waren")] = False,
            weitere: Annotated[bool, typer.Option(
                help="nur Webseiten, die im Schulabgleich fehlen")] = False,
            alle: Annotated[bool, typer.Option(
                help="die aus dem Schulabgleich und die weiteren")] = False,
            spuren: Annotated[bool, typer.Option(
                help="nur Webseiten mit Spuren aus suche/spuren/, alle Länder")] = False,
            ) -> None:
    """Webseiten der Schulen dieser Länder durchsuchen -> pipeline/suche/schulen/."""
    from schulwegplaene import schulabgleich as abgleich
    from schulwegplaene import schulseiten, suche

    pfade = Pfade()
    kommunal = {suche._pfad(z.webseite)[0] for z in suche.lies_liste(pfade) if z.webseite}
    liste = schulseiten.schulen(abgleich.hole(), kommunal)
    if weitere or alle:
        protokoll = schulseiten.lies_protokoll(pfade)
        andere = list(schulseiten.weitere(
            schulseiten.hole_amtlich(), suche.lies_schulwebseiten(pfade), liste,
            verorten_.alle_schulen(pfade), kommunal,
            (osm for osm, z in protokoll.items() if z["ergebnis"] == "treffer")))
        liste = liste + andere if alle else andere
    if spuren:
        with (pfade.suche / "spuren" / "adressen.csv").open(encoding="utf-8", newline="") as f:
            liste = schulseiten.aus_spuren(csv.DictReader(f, delimiter=";"), liste)
    else:
        liste = [s for s in liste if s.land in land]
    if nochmal or neu:
        protokoll = schulseiten.lies_protokoll(pfade)
        dran = {"nicht_erreichbar"} if nochmal else {None}
        liste = [s for s in liste if protokoll.get(s.osm, {}).get("ergebnis") in dran]
    liste = liste[:hoechstens] if hoechstens else liste
    typer.echo(f"{len(liste)} Schulen mit eigener Webseite in {', '.join(land)}")
    funde = schulseiten.durchsuche_alle(
        liste, 60 if nochmal else 80, lambda t: print(t, flush=True),
        schulseiten.durchsuche_geduldig if nochmal else schulseiten.durchsuche)
    schulseiten.schreibe(pfade, funde, ergaenze=True)
    for grund, n in Counter(f.grund for f in funde if f.grund).most_common(25):
        typer.echo(f"  {n} {grund}")
    n = Counter(f.ergebnis for f in funde)
    typer.echo("Fertig: " + ", ".join(f"{v} {k}" for k, v in n.most_common()))


@app.command()
def schulen_ergaenzen(lauf: Annotated[Path, typer.Argument(
        help="Ordner `schulen` aus dem Lauf")]) -> None:
    """Was ein Lauf im öffentlichen Repo gefunden hat, zu pipeline/suche/schulen/ dazunehmen."""
    from schulwegplaene import schulseiten

    typer.echo(f"{schulseiten.aus_lauf(Pfade(), lauf)} Schulen aus dem anderen Lauf")


@app.command()
def gemeinden() -> None:
    """In welcher Gemeinde liegen die Schulen mit Fund? -> pipeline/suche/schulen/gemeinden.csv."""
    from schulwegplaene import schulseiten

    n, offen = schulseiten.gemeinden(Pfade())
    typer.echo(f"{n} Schulen einer Gemeinde zugeordnet, {offen} offen")


@app.command()
def uebernehmen(woher: Annotated[str, typer.Argument(help="schulen | kommunen | dateien")]) -> None:
    """Funde von suche/schulen/ oder suche/funde/ oder geprüfte Dateien aus suche/pruefung.json in
    config/ übernehmen. Den Bericht sieht jemand durch."""
    from schulwegplaene import einordnen, uebernahme

    if woher == "dateien":
        e = einordnen.ordne_ein(Pfade())
        gruppen = [("Neue Kommunen", e.neu), ("Ergänzt", e.ergaenzt),
                   ("Durch neuere Fassung ersetzt", e.ersetzt),
                   ("Weitere Blätter", e.blaetter), ("Ansehen", e.ansehen)]
        weg = Counter(e.verworfen.values())
    else:
        b = {"schulen": uebernahme.uebernimm,
             "kommunen": uebernahme.uebernimm_kommunen}[woher](Pfade())
        gruppen = [("Neue Kommunen", b.neu), ("Ergänzt", b.ergaenzt)]
        weg = {grund: len(namen) for grund, namen in b.ausgelassen.items()}
    for titel, zeilen in gruppen:
        typer.echo(f"\n## {titel}: {len(zeilen)}")
        for z in zeilen:
            typer.echo(z)
    typer.echo("\n## Ausgelassen")
    for grund, n in weg.items():
        typer.echo(f"{grund}: {n}")
    typer.echo(f"\n{(e if woher == 'dateien' else b).plaene} Pläne übernommen")


@app.command()
def suchen(ab: Annotated[int, typer.Option(help="ab so vielen Einwohnern")] = 20000,
           bis: Annotated[int, typer.Option(help="unter so vielen Einwohnern")] = 100_000_000,
           land: Annotated[list[str] | None, typer.Option(help="nur diese Länder (Kürzel)")] = None,
           neu: Annotated[bool, typer.Option(help="auch schon durchsuchte Kommunen")] = False,
           nochmal: Annotated[bool, typer.Option(
               help="auch die bisher ohne Treffer, wenn es dort Schulen gibt, dann gründlicher")
           ] = False,
           unfertig: Annotated[bool, typer.Option(
               help="nur die, deren Webseite nicht antwortete oder zu langsam war")] = False,
           ) -> None:
    """Webseiten der Kommunen nach Schulwegplänen durchsuchen -> pipeline/suche/."""
    from schulwegplaene import suche

    pfade = Pfade()
    liste, protokoll = suche.lies_liste(pfade), suche.lies_protokoll(pfade)
    offen = {"ohne_webseite"} | ({"nichts", "nicht_erreichbar"} if nochmal else set())
    kreis = suche.im_kreis(protokoll)
    schon = set() if neu else {ags for ags, z in protokoll.items()
                               if z["ergebnis"] not in offen and ags not in kreis}
    laender = {LAENDER[x] for x in land or []}
    ziele = [z for z in liste if ab <= z.einwohner < bis and z.ags not in schon
             and (not laender or z.ags[:2] in laender)]
    if nochmal:  # Kreis, Verband und Gemeinde jeder Schule, die OpenStreetMap kennt
        mit_schule = {x for s in verorten_.alle_schulen(pfade) for x in (
            s.ars[:5], s.ars[:9], verorten_.gemeindeschluessel(s.ars))}
        ziele = [z for z in ziele if z.ags in mit_schule]
    if unfertig:
        ziele = [z for z in liste if (p := protokoll.get(z.ags))
                 and (p["ergebnis"] == "nicht_erreichbar" or "abgebrochen" in p["notiz"]
                      or z.ags in kreis)]
    meine = {z.ags for z in ziele}
    ziele, mitgesucht = suche.je_webseite(
        ziele, (z for z in liste if z.ags not in meine
                and protokoll.get(z.ags, {}).get("ergebnis") not in (None, "mitgesucht")))
    typer.echo(f"{len(ziele)} Webseiten, {len(mitgesucht)} Kommunen auf der Webseite einer anderen")
    funde = mitgesucht + suche.durchsuche_alle(
        ziele, melde=typer.echo,
        wie=suche.durchsuche_geduldig if unfertig or nochmal else suche.durchsuche)
    suche.schreibe_funde(pfade, funde)
    typer.echo(f"Ergebnis: {dict(Counter(f.ergebnis for f in funde).most_common())}")


@app.command()
def namen(ordner: Annotated[Path | None, typer.Argument(
        help="Ordner mit funde/, schulen/ und protokoll.csv (sonst pipeline/suche/)")] = None,
          ) -> None:
    """Nennen Funde oder Protokoll noch Personen? Exit-Code 1, wenn ja. Vor dem Veröffentlichen."""
    from schulwegplaene import suche

    stellen = suche.nennt_personen(ordner or Pfade().suche)
    for stelle in stellen:
        typer.echo(f"nennt vielleicht eine Person: {stelle}")
    raise typer.Exit(int(bool(stellen)))


@app.command()
def funde_oeffentlich(
        quelle: Annotated[Path, typer.Argument(help="Ordner mit funde/ oder schulen/")],
        ziel: Annotated[Path, typer.Argument(help="Ordner für die Fassung zum Veröffentlichen")],
        ) -> None:
    """Funde so schreiben, wie sie veröffentlicht werden: Seiten und Links, keine Textauszüge."""
    from schulwegplaene import suche

    typer.echo(f"{suche.funde_oeffentlich(quelle, ziel)} Dateien")


@app.command()
def lesen(seiten: Annotated[list[str], typer.Argument(help="Adressen; offen: alle Planlisten, "
                                                           "die noch nicht einzeln erfasst sind")],
          folgen: Annotated[str, typer.Option(help="Links mit diesem Muster auch lesen")] = "",
          umfeld: Annotated[int, typer.Option(help="Zeichen Text um „Schulwegplan“")] = 90,
          ) -> None:
    """Bekannte Seiten mit Planlisten lesen -> pipeline/suche/seiten.json."""
    from schulwegplaene import suche

    pfade = Pfade()
    if seiten == ["offen"]:
        je = Counter(p.kommune for p in plaene(pfade))
        seiten = [k.liste for c, k in kommunen(pfade).items() if k.liste and (
            not je[c] or k.mindestens or (k.umfang or je[c]) > je[c])]
    suche.schreibe_seiten(pfade, suche.lies_seiten(seiten, folgen, typer.echo, umfeld))


@app.command()
def spuren(letzte: Annotated[int, typer.Option(help="so viele Läufe von Common Crawl")] = 3,
           lauf: Annotated[list[str] | None, typer.Option(
               help="nur diese Läufe, etwa CC-MAIN-2026-47")] = None) -> None:
    """Webadressen mit „Schulweg“ aus dem Verzeichnis von Common Crawl -> pipeline/suche/spuren/."""
    from schulwegplaene import schulabgleich as abgleich
    from schulwegplaene import schulseiten, suche
    from schulwegplaene import spuren as spuren_

    pfade = Pfade()
    # Teilen sich mehrere eine Webseite, steht sie für die größte Kommune
    kommunal = {suche._pfad(z.webseite)[0]: z.ags for z in reversed(suche.lies_liste(pfade))
                if z.webseite}
    schulisch = {suche._pfad(s.webseite)[0]: s.osm for s in schulseiten.schulen(
        abgleich.hole(), kommunal)}
    abruf.ausnahmen_setzen(["spuren"], pfade=pfade)
    je_lauf = {x: spuren_.lies(x, lambda t: print(t, flush=True))
               for x in lauf or spuren_.laeufe(letzte)}
    n, neue = spuren_.schreibe(pfade, je_lauf, kommunal, schulisch)
    typer.echo(f"{n} Adressen mit „Schulweg“, {neue} Schulseiten, die auf keiner Liste stehen")


@app.command()
def pruefen() -> None:
    """Plandateien aus suche/spuren/ und suche/schulen/ öffnen: Gibt es sie noch, sind sie doppelt,
    für welche Schule gelten sie? -> pipeline/suche/pruefung.json"""
    from schulwegplaene import vorpruefung

    pfade = Pfade()
    dateien = vorpruefung.laufe(pfade, lambda t: print(t, flush=True))
    vorpruefung.schreibe(pfade, dateien)
    n = Counter(d.ergebnis for d in dateien if not d.karte)
    typer.echo("Fertig: " + ", ".join(f"{v} {k}" for k, v in n.most_common()))


@app.command()
def daten(kommune: Annotated[list[str] | None, typer.Option(help="nur diese (Code)")] = None,
          alle: Annotated[bool, typer.Option(help="auch Pläne, die schon eins haben")] = False,
          ) -> None:
    """In Plänen ohne Datum (oder nur mit dem vom Hochladen) nachsehen -> suche/daten.json."""
    from schulwegplaene import daten as daten_

    pfade = Pfade()
    meine = [p for p in plaene(pfade) if p.direkt and (alle or p.stand_aus in daten_.OFFEN)
             and (not kommune or p.kommune in kommune)]
    typer.echo(f"{len(meine)} Pläne")
    blicke = daten_.lies_alle(meine, melde=typer.echo)
    pfade.suche.mkdir(parents=True, exist_ok=True)
    (pfade.suche / "daten.json").write_text(
        json.dumps(blicke, ensure_ascii=False, indent=1) + "\n", "utf-8")


@app.command()
def daten_eintragen() -> None:
    """Datum der PDF-Dateien aus pipeline/suche/daten.json in die Planlisten übernehmen, wo es kein
    besseres gibt. Vorher eintragen, was im Text der Pläne steht (`stand_aus: plan`)."""
    from schulwegplaene import daten as daten_

    pfade = Pfade()
    blicke = json.loads((pfade.suche / "daten.json").read_text("utf-8"))
    typer.echo(f"{daten_.trage_ein(pfade, blicke)} Pläne mit dem Datum ihrer Datei")


@app.command()
def links(kommune: Annotated[list[str] | None, typer.Option(help="nur diese (Code)")] = None,
          ) -> None:
    """Gehen die Links der Karte noch? Nennt alle, die nicht gut sind."""
    from schulwegplaene import links as links_

    pfade = Pfade()
    dran = links_.sammle(
        (k for c, k in kommunen(pfade).items() if not kommune or c in kommune),
        (p for p in plaene(pfade) if not kommune or p.kommune in kommune))
    typer.echo(f"{len(dran)} Links")
    geprueft = links_.pruefe(dran)
    for x in sorted((x for x in geprueft if x.ergebnis != "gut"),
                    key=lambda x: (x.ergebnis == "offen", x.ergebnis, x.kommune)):
        typer.echo(x)
    n = Counter(x.ergebnis for x in geprueft)
    typer.echo("Fertig: " + ", ".join(f"{v} {k}" for k, v in n.most_common()))


@app.command()
def offen() -> None:
    """Was noch fehlt: Kommunen ohne einzelne Pläne, Pläne ohne Datum, Schulen ohne Lage."""
    pfade = Pfade()
    alle, lage = plaene(pfade), verorten_.lagen(pfade)
    for code, k in kommunen(pfade).items():
        meine = [p for p in alle if p.kommune == code]
        ohne_datum = sum(p.stand is None for p in meine)
        schulen = {(code, s, p.zusatz) for p in meine for s in p.schulen}
        ohne_lage = len(schulen - set(lage))
        if not meine:
            teile = [f"nicht einzeln erfasst ({k.zugang})"]
        else:
            umfang = f"mindestens {k.umfang}" if k.mindestens else k.umfang
            teile = [f"{len(meine)} Pläne"
                     + (f" (laut Kommune {umfang})" if k.umfang not in (None, len(meine)) else "")]
            teile += [f"{n} {was}" for n, was in ((ohne_datum, "ohne Datum"),
                                                  (ohne_lage, "ohne Lage")) if n]
        typer.echo(f"{k.land} {k.name}: " + ", ".join(teile))


@app.command()
def durchsehen(
        gegen: Annotated[str, typer.Option(help="Stand in Git, mit dem verglichen wird")] = "HEAD",
        umfang: Annotated[bool, typer.Option(help="`umfang` an die Listen anpassen")] = False,
        ) -> None:
    """Nach dem Übernehmen: neue Pläne, gleiche Namen, falscher `umfang`."""
    from schulwegplaene import durchsicht
    from schulwegplaene.uebernahme import setze

    pfade, neu = Pfade(), 0
    for code, neue_kommune, z in durchsicht.neue_zeilen(pfade, gegen):
        neu += 1
        typer.echo(" | ".join((code + ("*" if neue_kommune else ""), z["schule"], z["zusatz"],
                               z["stand"], z.get("osm") or "", durchsicht.kurz(z["datei"]))))
    typer.echo(f"{neu} neue Pläne, * = neue Kommune")
    if gleiche := durchsicht.gleiche_namen(pfade):
        for code, schule, links in gleiche:
            typer.echo(f"Gleicher Name: {code}, {schule or 'ohne Schule'}: "
                       + " / ".join(map(durchsicht.kurz, links)))
        raise typer.Exit(1)
    falsch = durchsicht.falscher_umfang(kommunen(pfade), plaene(pfade))
    for code, (soll, ist) in falsch.items():
        typer.echo(f"Umfang: {code} {soll}, in der Liste {ist}")
        if umfang:
            setze(pfade, code, umfang=ist)


@app.command()
def zahlen() -> None:
    """Die Zahlen in README.md und docs/QUELLEN.md nachziehen."""
    from schulwegplaene import durchsicht

    durchsicht.schreibe_zahlen(Pfade())
