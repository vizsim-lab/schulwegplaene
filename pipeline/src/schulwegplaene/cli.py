"""Kommandozeile: `uv run schulwegplaene site | verorten | schulabgleich | suchen | offen` (aus
pipeline/)."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Annotated

import typer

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
        if not site_.aktuell(index, pfade.karte):
            typer.echo("public/data/ passt nicht zur Konfiguration: `uv run schulwegplaene site`")
            raise typer.Exit(1)
        return
    pfad = site_.schreibe(index, pfade.karte)
    typer.echo(f"{pfad.relative_to(pfade.repo)}: {pfad.stat().st_size / 1000:.0f} kB")


@app.command()
def verorten(kommune: Annotated[list[str] | None, typer.Option(help="nur diese (Code)")] = None,
             neu: Annotated[bool, typer.Option(help="OpenStreetMap neu abfragen")] = False,
             ohne_netz: Annotated[bool, typer.Option(
                 help="nur mit den Schullisten, die schon in pipeline/osm/ liegen")] = False,
             ) -> None:
    """Schulen über OpenStreetMap verorten -> pipeline/lagen/ (Exit-Code 1: Abruf gescheitert)."""
    from schulwegplaene import abruf, suche

    pfade = Pfade()
    je = Counter(p.kommune for p in plaene(pfade))
    gemeinden = suche.lies_liste(pfade)
    # Mit --kommune auch ohne Planliste: Die Schulliste hilft beim Suchen der Pläne
    dran = [k for c, k in kommunen(pfade).items() if (c in kommune if kommune else je[c])]
    da = {k.code for k in dran if (pfade.osm / f"{k.code}.csv").is_file()}
    if ohne_netz:
        dran = [k for k in dran if k.code in da]
    fehlt = [k for k in dran if neu or k.code not in da] if not ohne_netz else []
    for i in range(0, len(fehlt), verorten_.JE_ABFRAGE):
        gruppe = fehlt[i:i + verorten_.JE_ABFRAGE]
        try:
            schulen = verorten_.hole_osm(gruppe)
        except RuntimeError as e:
            typer.echo(f"FEHLER {e}")
            continue
        for k in gruppe:
            if k.code in schulen:
                verorten_.schreibe_osm(pfade.osm / f"{k.code}.csv", schulen[k.code])
        typer.echo(f"OpenStreetMap: {len(schulen)} von {len(gruppe)} Kommunen, "
                   f"{sum(map(len, schulen.values()))} Schulen")
    gescheitert = False
    for k in dran:
        code, datei = k.code, pfade.osm / f"{k.code}.csv"
        if not datei.is_file():
            typer.echo(f"FEHLER {k.name}: keine Schulen aus OpenStreetMap")
            gescheitert = True
            continue
        kandidaten = verorten_.lies_kandidaten(datei)
        meine = [p for p in plaene(pfade) if p.kommune == code]
        e = verorten_.verorte(meine, kandidaten, k.name, _mitten(k, gemeinden))
        if meine:
            verorten_.schreibe(pfade, code, e)
        typer.echo(f"{k.name}: {len(e.treffer) - len(e.offen)} von {len(e.treffer)} Schulen "
                   f"verortet ({len(kandidaten)} in OpenStreetMap)")
        for t in e.offen:
            typer.echo(f"  offen: {t.schule} {t.zusatz}".rstrip()
                       + (f" – {t.naechster}" if t.naechster else ""))
    for zeile in abruf.bericht():
        typer.echo(zeile)
    raise typer.Exit(int(gescheitert))


def _mitten(k: Kommune, gemeinden: list) -> dict[str, tuple[float, float]] | None:
    """In Kreisen und Verbänden: Name -> Mitte der Gemeinden im Kreis, sonst None."""
    return None if len(k.ags) == 8 else {
        z.name: (z.lon, z.lat) for z in gemeinden if len(z.ags) == 8 and z.ags[:5] == k.ags[:5]}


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
        datei = pfade.osm / f"{code}.csv"
        if not je[code] or not datei.is_file():
            continue
        for v in abgleich.vorschlaege(je[code], verorten_.lies_kandidaten(datei), amtlich, k.name,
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
            ) -> None:
    """Webseiten der Schulen dieser Länder durchsuchen -> pipeline/suche/schulen/."""
    from schulwegplaene import schulabgleich as abgleich
    from schulwegplaene import schulseiten, suche

    pfade = Pfade()
    kommunal = {suche._pfad(z.webseite)[0] for z in suche.lies_liste(pfade) if z.webseite}
    liste = [s for s in schulseiten.schulen(abgleich.hole(), kommunal) if s.land in land]
    if nochmal:
        protokoll = schulseiten.lies_protokoll(pfade)
        liste = [s for s in liste
                 if protokoll.get(s.osm, {}).get("ergebnis") == "nicht_erreichbar"]
    liste = liste[:hoechstens] if hoechstens else liste
    typer.echo(f"{len(liste)} Schulen mit eigener Webseite in {', '.join(land)}")
    funde = schulseiten.durchsuche_alle(
        liste, 60 if nochmal else 80, lambda t: print(t, flush=True),
        schulseiten.durchsuche_geduldig if nochmal else schulseiten.durchsuche)
    schulseiten.schreibe(pfade, funde, ergaenze=nochmal)
    for grund, n in Counter(f.grund for f in funde if f.grund).most_common(25):
        typer.echo(f"  {n} {grund}")
    n = Counter(f.ergebnis for f in funde)
    typer.echo("Fertig: " + ", ".join(f"{v} {k}" for k, v in n.most_common()))


@app.command()
def gemeinden() -> None:
    """In welcher Gemeinde liegen die Schulen mit Fund? -> pipeline/suche/schulen/gemeinden.csv."""
    from schulwegplaene import schulseiten

    n, offen = schulseiten.gemeinden(Pfade())
    typer.echo(f"{n} Schulen einer Gemeinde zugeordnet, {offen} offen")


@app.command()
def uebernehmen(woher: Annotated[str, typer.Argument(help="schulen | kommunen")]) -> None:
    """Funde von suche/schulen/ oder suche/funde/ in config/ übernehmen. Den Bericht sieht jemand
    durch."""
    from schulwegplaene import uebernahme

    b = {"schulen": uebernahme.uebernimm, "kommunen": uebernahme.uebernimm_kommunen}[woher](Pfade())
    for titel, zeilen in (("Neue Kommunen", b.neu), ("Ergänzt", b.ergaenzt)):
        typer.echo(f"\n## {titel}: {len(zeilen)}")
        for z in zeilen:
            typer.echo(z)
    typer.echo("\n## Ausgelassen")
    for grund, namen in b.ausgelassen.items():
        typer.echo(f"{grund}: {len(namen)}")
    typer.echo(f"\n{b.plaene} Pläne übernommen")


@app.command()
def kommunenliste(ab: Annotated[int, typer.Option(help="Gemeinden ab so vielen Einwohnern")] = 1,
                  ) -> None:
    """Gemeinden, Kreise und Gemeindeverbände mit Webseite aus Wikidata ->
    pipeline/suche/kommunen.csv."""
    from schulwegplaene import suche

    ziele = suche.kommunenliste(ab)
    suche.schreibe_liste(Pfade(), ziele)
    n = Counter(len(z.ags) for z in ziele)
    typer.echo(f"{n[8]} Gemeinden, {n[5]} Kreise, {n[9]} Gemeindeverbände, "
               f"{sum(not z.webseite for z in ziele)} ohne Webseite")


@app.command()
def suchen(ab: Annotated[int, typer.Option(help="ab so vielen Einwohnern")] = 20000,
           bis: Annotated[int, typer.Option(help="unter so vielen Einwohnern")] = 100_000_000,
           land: Annotated[list[str] | None, typer.Option(help="nur diese Länder (Kürzel)")] = None,
           neu: Annotated[bool, typer.Option(help="auch schon durchsuchte Kommunen")] = False,
           nochmal: Annotated[bool, typer.Option(
               help="auch die bisher ohne Treffer, dann gründlicher")] = False,
           unfertig: Annotated[bool, typer.Option(
               help="nur die, deren Webseite nicht antwortete oder zu langsam war")] = False,
           ) -> None:
    """Webseiten der Kommunen nach Schulwegplänen durchsuchen -> pipeline/suche/."""
    from schulwegplaene import suche

    pfade = Pfade()
    liste, protokoll = suche.lies_liste(pfade), suche.lies_protokoll(pfade)
    schon = set() if neu else {
        ags for ags, z in protokoll.items()
        if not (nochmal and z["ergebnis"] in ("nichts", "nicht_erreichbar"))}
    laender = {LAENDER[x] for x in land or []}
    ziele = [z for z in liste if ab <= z.einwohner < bis and z.ags not in schon
             and (not laender or z.ags[:2] in laender)]
    if unfertig:
        ziele = [z for z in liste if (p := protokoll.get(z.ags))
                 and (p["ergebnis"] == "nicht_erreichbar" or "abgebrochen" in p["notiz"])]
    meine = {z.ags for z in ziele}
    ziele, mitgesucht = suche.je_webseite(
        ziele, (z for z in liste if z.ags in protokoll and z.ags not in meine))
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
