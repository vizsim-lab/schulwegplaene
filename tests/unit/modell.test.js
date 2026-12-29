import { test } from "node:test";
import assert from "node:assert/strict";
import {
  ALTER, ZEICHEN, alterKlasse, ansicht, csv, entpacke, imFilter, jeJahr, klassenJahre, kommuneZeile, kommunenPunkte, mitte,
  ortePunkte, planName, standKurz, standText, standardZustand, suche, zaehle,
} from "../../js/data/modell.js";
import { setzeSprache } from "../../js/sprache/texte.js";
import { INDEX, JETZT } from "./daten.js";

const daten = entpacke(INDEX);
const standard = standardZustand(daten);
const [ahorn, ausschnitt, kollwitz, west, aying, haar] = daten.plaene;

test("entpacken: Kommunen, Pläne und Orte kennen sich", () => {
  assert.equal(ahorn.kommune.name, "Nordstadt");
  assert.equal(daten.kommunen[0].plaene.length, 4);
  assert.deepEqual(kollwitz.orte.map((o) => o.name), ["Käthe-Kollwitz-Schule", "Grundschule Mitte"]); // ein Plan, zwei Schulen
  assert.deepEqual(daten.orte[0].plaene, [ahorn, ausschnitt]); // eine Schule, zwei Pläne
  assert.deepEqual(daten.jahre, [2011, 2026]);
  assert.throws(() => entpacke({ ...INDEX, version: 99 }), /Version 99/);
});

test("Altersklassen: Grenzen in Kalenderjahren, die drei Jahre gehören noch zu Blau", () => {
  assert.deepEqual([2026, 2025, 2024, 2023, 2022, 2020, 2019, 1999, null].map((j) => alterKlasse(j, 2026)),
    ["a0", "a1", "a3", "a3", "a6", "a6", "alt", "alt", "ohne"]);
  assert.equal(alterKlasse(2026, 2027), "a1"); // im neuen Jahr rückt alles auf
  assert.equal(alterKlasse(2027, 2026), "a0"); // Uhr des Geräts geht nach
  assert.deepEqual(ALTER.map((k) => klassenJahre(k.id, 2026)), ["2026", "2025", "2023 bis 2024", "2020 bis 2022", "2019 und älter"]);
});

test("mittlerer Plan: die Hälfte ist so alt oder älter", () => {
  assert.equal(mitte([2026, 2011, 2024]), 2024);
  assert.equal(mitte([2025, 2021]), 2021);
  assert.equal(mitte([]), null);
});

test("Ansicht: Klasse je Kommune und je Ort", () => {
  const a = ansicht(daten, standard, JETZT);
  assert.equal(a.plaene.length, 6);
  assert.deepEqual(a.kommunen.map((k) => k.klasse), ["a3", "a6", "digital", "offen"]);
  assert.deepEqual(a.kommunen.map((k) => [k.von, k.bis]), [[2011, 2026], [2021, 2025], [null, null], [null, null]]);
  assert.deepEqual(a.orte.map((o) => o.klasse), ["a0", "alt", "alt", "a1"]); // zwei Pläne: der jüngste zählt
});

test("Zeitraum und „ohne Datum“", () => {
  assert.ok(imFilter(west, standard));
  assert.ok(!imFilter(west, { ...standard, ohneDatum: false }));
  const a = ansicht(daten, { ...standard, jahre: [2024, 2025], ohneDatum: false }, JETZT);
  assert.deepEqual(a.plaene, [ausschnitt, aying]);
  assert.deepEqual(a.kommunen.map((k) => k.kommune.code), ["nordstadt", "suedkreis"]); // ohne Pläne: kein Datum, also weg
  assert.deepEqual(a.orte.map((o) => [o.ort.name, o.jahr]), [["Grundschule Ahorn", 2024], ["Grundschule Aying", 2025]]);
});

test("Zähler: Pläne je Alter, Kommunen je Zugang", () => {
  assert.deepEqual(zaehle(ansicht(daten, standard, JETZT), standard, JETZT), { a0: 1, a1: 1, a3: 1, a6: 1, alt: 1, ohne: 1, digital: 1, offen: 1 });
  const z = { ...standard, farbe: "zugang" };
  const a = ansicht(daten, z, JETZT);
  assert.deepEqual(zaehle(a, z, JETZT), { plaene_online: 2, karte: 1, auf_anfrage: 1 }); // Geodienst zählt zur Karte
  assert.ok(a.orte.every((o) => o.klasse === "plaene_online"));
});

test("Punkte: Farbe, Größe, und wer beim Hineinzoomen Platz macht", () => {
  const a = ansicht(daten, standard, JETZT);
  const k = kommunenPunkte(a).features.map((f) => f.properties);
  assert.deepEqual(k.map((p) => p.nah), [1, 1, 0, 0]);
  assert.ok(k[0].r > k[1].r && k[1].r > k[2].r);
  assert.ok(k[0].o < k[1].o && k[1].o < k[2].o); // kleine liegen oben
  assert.deepEqual(k.map((p) => p.g), [60000, 50000, 300000, 0]); // Namen: große Städte zuerst, Kreise zählen ein Viertel
  assert.equal(k[2].c, ZEICHEN.digital.fuellung);
  const o = ortePunkte(a).features;
  assert.deepEqual(o[0].geometry.coordinates, [10.01, 52.01]);
  assert.equal(o[1].properties.zeile, "2011");
});

test("Pläne je Jahr: lückenlos über den ganzen Zeitraum", () => {
  const j = jeJahr(daten);
  assert.equal(j.length, 16);
  assert.deepEqual(j[0], [2011, 1]);
  assert.deepEqual(j[1], [2012, 0]);
  assert.equal(j.reduce((n, [, x]) => n + x, 0), 5); // ohne den Plan ohne Datum
});

test("Suche: Umlaute, Wortteile, Schule mit Ort, Kommunen zuerst", () => {
  const namen = (q) => suche(daten, q).map((x) => x.name);
  assert.deepEqual(namen("kaethe"), ["Käthe-Kollwitz-Schule"]);
  assert.deepEqual(namen("Käthe Kollwitz"), ["Käthe-Kollwitz-Schule"]);
  assert.equal(namen("nordst")[0], "Nordstadt");
  assert.deepEqual(namen("mitte nordstadt"), ["Grundschule Mitte"]);
  assert.deepEqual(namen("ahorn"), ["Grundschule Ahorn", "Grundschule Ahorn (Ausschnitt)"]);
  assert.deepEqual(namen("x"), []);
  assert.deepEqual(namen("gibtesnicht"), []);
});

test("Beschriftungen", () => {
  assert.equal(planName(ausschnitt), "Grundschule Ahorn (Ausschnitt)");
  assert.equal(planName(kollwitz), "Käthe-Kollwitz-Schule, Grundschule Mitte");
  assert.deepEqual([ahorn, ausschnitt, kollwitz, west, aying, haar].map(standText),
    ["2026", "Juli 2024", "11.05.2011", "ohne Datum", "Schuljahr 2025/26", "2021"]);
  assert.deepEqual([ahorn, ausschnitt, kollwitz, west].map(standKurz), ["2026", "07/2024", "05/2011", "–"]);
  const a = ansicht(daten, standard, JETZT);
  assert.deepEqual(a.kommunen.map(kommuneZeile), ["4 Pläne, 2011 bis 2026", "2 Pläne, 2021 bis 2025", "digitale Karte", ""]);
  setzeSprache("en");
  assert.equal(standText(ausschnitt), "July 2024");
  assert.equal(standKurz(ausschnitt), "Jul 2024");
  setzeSprache("de");
});

test("CSV: eine Zeile je Schule, Semikolon, Lage nur wo bekannt", () => {
  const zeilen = csv([kollwitz, west]).replace("\ufeff", "").trim().split("\n");
  assert.equal(zeilen.length, 4);
  assert.equal(zeilen[0], "kommune;land;ags;schule;zusatz;stand;stand_aus;link;link_zum_plan;lon;lat");
  assert.equal(zeilen[2], "Nordstadt;NI;03101000;Grundschule Mitte;;2011-05-11;dateiname;https://nord.example/k.pdf;ja;10.03;52.03");
  assert.equal(zeilen[3], "Nordstadt;NI;03101000;Westschule;;;;https://nord.example/;nein;;");
});

test("Kommune ohne Farbe, wenn die meisten Pläne kein Datum haben", () => {
  const k = { ...daten.kommunen[0] };
  const nur = (n) => ({ ...daten, kommunen: [{ ...k, plaene: daten.plaene.filter((p) => p.kommune === daten.kommunen[0]).map((p, i) => (i < n ? { ...p, jahr: 2026 } : { ...p, jahr: null })) }] });
  const klasse = (n) => { const d = nur(n); d.plaene = d.kommunen[0].plaene; d.orte = []; return ansicht(d, standard, JETZT).kommunen[0].klasse; };
  assert.equal(klasse(1), "ohne"); // einer von vier
  assert.equal(klasse(2), "a0"); // die Hälfte
});
