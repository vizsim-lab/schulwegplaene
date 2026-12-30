// Die echten Kartendaten in public/data/: Aufbau wie in pipeline/src/schulwegplaene/site.py beschrieben.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { ZUGANG, ansicht, entpacke, standText, standardZustand, zugangKlasse } from "../../js/data/modell.js";
import { ANTEILE, STUFEN, entpackeAbdeckung, flaechen } from "../../js/data/abdeckung.js";
import { TEXTE } from "../../js/sprache/texte.js";

const lies = (datei) => JSON.parse(readFileSync(new URL(`../../public/data/${datei}`, import.meta.url), "utf8"));
const daten = entpacke(lies("index.json"));
const AUS = ["plan", "seite", "dateiname", "schuljahr", "meldung", "datei", "upload"];

test("Kommunen: eindeutig, in Deutschland, jeder Zugang hat Farbe und Namen", () => {
  assert.equal(new Set(daten.kommunen.map((k) => k.code)).size, daten.kommunen.length);
  for (const k of daten.kommunen) {
    assert.ok(k.lon > 5.8 && k.lon < 15.1 && k.lat > 47.2 && k.lat < 55.1, k.code);
    assert.ok(ZUGANG.some((z) => z.id === zugangKlasse(k.zugang)), k.zugang);
    assert.ok(`land.${k.land}` in TEXTE.de, k.land);
    assert.ok(k.einwohner == null || k.einwohner > 0, `${k.code}: ${k.einwohner} Einwohner`); // unbekannt heißt null
    assert.ok(k.hinweis && /^\d{4}-\d{2}-\d{2}$/.test(k.recherche), k.code);
  }
});

test("Pläne: Link, Schule, und nie ein Datum ohne Herkunft", () => {
  assert.equal(new Set(daten.plaene.map((p) => p.id)).size, daten.plaene.length);
  for (const p of daten.plaene) {
    assert.match(p.link, /^https?:\/\//, p.id); // manche Schulen haben nur http
    assert.ok(p.schulen.length && p.schulen.every(Boolean), p.id);
    assert.equal(p.stand == null, p.stand_aus == null, p.id);
    if (p.stand) assert.ok(AUS.includes(p.stand_aus) && `aus.${p.stand_aus}` in TEXTE.de, p.id);
    assert.ok(standText(p), p.id);
  }
});

test("Orte: liegen in der Nähe ihrer Kommune und haben Pläne", () => {
  for (const o of daten.orte) {
    const km = Math.hypot((o.lon - o.kommune.lon) * 70, (o.lat - o.kommune.lat) * 111);
    assert.ok(km < 45, `${o.kommune.code}: ${o.name} liegt ${Math.round(km)} km entfernt`);
    assert.ok(o.plaene.length && o.plaene.every((p) => p.kommune === o.kommune), o.name);
  }
});

test("Standardansicht zeigt alles", () => {
  const a = ansicht(daten, standardZustand(daten), new Date().getFullYear());
  assert.deepEqual([a.kommunen.length, a.plaene.length, a.orte.length], [daten.kommunen.length, daten.plaene.length, daten.orte.length]);
});

test("Abdeckung: jedes Gebiet hat eine Fläche, eine Klasse und Texte", () => {
  const topo = lies("flaechen.json");
  const { gemeinden, kreise, gebiete } = entpackeAbdeckung(lies("abdeckung.json"), daten);
  assert.ok(gemeinden.length > 10_000 && kreise.length === 400 + 1, `${gemeinden.length} Gemeinden, ${kreise.length} Kreise`);
  for (const [ebene, liste] of Object.entries({ gemeinden, kreise })) {
    const da = new Set(flaechen(topo, ebene, gebiete).features.map((f) => f.properties.ags));
    assert.deepEqual(liste.filter((g) => !da.has(g.ags)).map((g) => g.name), [], ebene);
  }
  for (const k of [...STUFEN.map((s) => `stufe.${s.id}`), ...ANTEILE.map((x) => `anteil.${x.id}`)]) assert.ok(k in TEXTE.de, k);
  for (const g of gebiete.values()) assert.ok(g.mit_plan <= g.grundschulen && `land.${g.land}` in TEXTE.de, g.name);
  // Wer Pläne in der Karte hat, ist auch in der Abdeckung blau
  for (const k of daten.kommunen) if (k.ags.length === 8 && k.plaene.length) assert.equal(gebiete.get(k.ags).klasse, "plan", k.name);
});
