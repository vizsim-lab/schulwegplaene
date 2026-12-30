import { test } from "node:test";
import assert from "node:assert/strict";
import { entpacke, standardZustand } from "../../js/data/modell.js";
import { dekodiere, kodiere } from "../../js/utils/permalinkFormat.js";
import { INDEX } from "./daten.js";

const standard = standardZustand(entpacke(INDEX));
const karte = { zoom: 9.5, lat: 52.1, lon: 10.4 };

test("Standard: nur der Ausschnitt steht im Link", () => {
  assert.equal(kodiere(standard, standard, karte), "m=9.50/52.10000/10.40000");
  assert.deepEqual(dekodiere("", standard), { zustand: { ...standard }, karte: null, kommune: null, plan: null, gebiet: null });
});

test("alles hin und zurück", () => {
  const zustand = { farbe: "zugang", jahre: [2014, 2024], ohneDatum: false };
  const link = kodiere(zustand, standard, karte, { kommune: "nordstadt" });
  assert.equal(link, "f=zugang&j=2014-2024&o=0&m=9.50/52.10000/10.40000&k=nordstadt");
  assert.deepEqual(dekodiere(`#${link}`, standard), { zustand, karte, kommune: "nordstadt", plan: null, gebiet: null });
});

test("eine Schule hat Vorrang vor ihrer Kommune", () => {
  const link = kodiere(standard, standard, null, { kommune: "nordstadt", plan: "nordstadt:grundschule-ahorn" });
  assert.equal(link, "s=nordstadt:grundschule-ahorn");
  assert.equal(dekodiere(link, standard).plan, "nordstadt:grundschule-ahorn");
  assert.equal(dekodiere(`${link}&k=suedkreis`, standard).kommune, null);
});

test("Ungültiges wird ignoriert", () => {
  const x = dekodiere("#f=toString&j=2030-2040&o=2&m=40/1/2&k=<b>&s=ohne-doppelpunkt", standard);
  assert.deepEqual(x, { zustand: { ...standard }, karte: null, kommune: null, plan: null, gebiet: null });
  assert.deepEqual(dekodiere("j=1990-2014", standard).zustand.jahre, [2011, 2014]); // auf die Daten begrenzt
});

test("Gebiete stehen nur in der Abdeckung im Link", () => {
  const abdeckung = { ...standard, farbe: "abdeckung" };
  assert.equal(kodiere(abdeckung, standard, null, { gebiet: "09184" }), "f=abdeckung&g=09184");
  assert.equal(kodiere(standard, standard, null, { gebiet: "09184" }), "");
  assert.equal(dekodiere("f=abdeckung&g=09184001", standard).gebiet, "09184001");
  for (const link of ["g=09184", "f=abdeckung&g=0918", "f=abdeckung&g=09184&k=nordstadt"]) assert.equal(dekodiere(link, standard).gebiet, null, link);
});
