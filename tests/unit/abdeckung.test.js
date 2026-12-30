import { test } from "node:test";
import assert from "node:assert/strict";
import {
  ANTEILE, STUFEN, anteil, anteilKlasse, ebeneFuer, entpackeAbdeckung, flaechen, summe, umriss, zaehleGebiete,
} from "../../js/data/abdeckung.js";
import { ansicht, entpacke, standardZustand } from "../../js/data/modell.js";
import { prozent } from "../../js/sprache/texte.js";
import { ABDECKUNG, FLAECHEN, INDEX, JETZT } from "./daten.js";

const daten = entpacke(INDEX);
const a = entpackeAbdeckung(ABDECKUNG, daten);

test("Gemeinden kennen Kreis, Land und Eintrag, auch wenn der Plan vom Landkreis kommt", () => {
  const aying = a.gebiete.get("09184001");
  assert.deepEqual([aying.klasse, aying.land, aying.kreis.name, aying.kommune.code], ["plan", "BY", "Südkreis", "suedkreis"]);
  assert.equal(a.gebiete.get("09184002").kommune, null);
  assert.throws(() => entpackeAbdeckung({ ...ABDECKUNG, version: 99 }, daten), /Version 99/);
});

test("Kreise nach Anteil: keine, bis 10, 25, 50 Prozent und mehr", () => {
  const k = (mit_plan, grundschulen) => anteilKlasse({ mit_plan, grundschulen });
  assert.deepEqual([k(0, 9), k(0, 0), k(1, 10), k(1, 4), k(1, 3), k(5, 9), k(9, 9)], ["k0", "k0", "k10", "k25", "k50", "k100", "k100"]);
  assert.deepEqual(zaehleGebiete(a), { kreise: { k100: 1, k25: 1 }, gemeinden: { plan: 2, nichts: 1, unklar: 1 } });
  assert.deepEqual(summe(a), { mit_plan: 4, grundschulen: 8 });
  assert.equal(new Set([...STUFEN, ...ANTEILE].map((x) => x.id)).size, STUFEN.length + ANTEILE.length);
});

test("Prozent: ein bisschen ist nie nichts, fast alle nie alle", () => {
  assert.deepEqual([0, 0.2, 39.4, 99.8, 100].map((v) => prozent(v, "en")), ["0%", "1%", "39%", "99%", "100%"]);
  assert.equal(anteil({ mit_plan: 1, grundschulen: 4 }), 25);
});

test("Weit draußen Kreise, nah dran Gemeinden", () => {
  assert.deepEqual([5, 6.99, 7, 12].map(ebeneFuer), ["kreise", "kreise", "gemeinden", "gemeinden"]);
});

test("TopoJSON: Nachbarn teilen sich eine Linie, jeder Ring schließt sich", () => {
  const gemeinden = flaechen(structuredClone(FLAECHEN), "gemeinden", a.gebiete);
  for (const f of gemeinden.features) {
    for (const [ring] of f.geometry.coordinates) assert.deepEqual(ring[0], ring.at(-1), f.properties.ags);
  }
  const leerdorf = gemeinden.features.find((f) => f.properties.ags === "09184002");
  assert.deepEqual([leerdorf.properties.klasse, leerdorf.properties.c], ["nichts", STUFEN[1].farbe]);
  assert.equal(leerdorf.geometry.coordinates[0][0].length, 5);
  const [suedwest, nordost] = umriss(flaechen(structuredClone(FLAECHEN), "kreise", a.gebiete).features[1].geometry);
  assert.deepEqual([...suedwest, ...nordost].map((x) => Math.round(x * 10) / 10), [10.8, 47.8, 11.4, 48.2]);
  // ein gemeindefreier Wald hat keine Zahlen
  assert.equal(flaechen(structuredClone(FLAECHEN), "gemeinden", new Map()).features[0].properties.klasse, "leer");
});

test("Die Abdeckung zählt jeden Plan, der Zeitraum gilt dort nicht", () => {
  const zustand = { ...standardZustand(daten), farbe: "abdeckung", jahre: [2026, 2026], ohneDatum: false };
  const x = ansicht(daten, zustand, JETZT);
  assert.equal(x.plaene.length, daten.plaene.length);
  assert.ok(x.orte.every((o) => o.klasse === "mit_plan"));
});
