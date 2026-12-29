import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { TEXTE, datum, monatJahr, monatKurz, t, zahl } from "../../js/sprache/texte.js";

const platzhalter = (s) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
const lies = (pfad) => readFileSync(new URL(`../../${pfad}`, import.meta.url), "utf8");

test("beide Sprachen: gleiche Schlüssel, gleiche Platzhalter, kein leerer Text", () => {
  assert.deepEqual(Object.keys(TEXTE.en).sort(), Object.keys(TEXTE.de).sort());
  for (const [k, v] of Object.entries(TEXTE.de)) {
    assert.deepEqual(platzhalter(TEXTE.en[k]), platzhalter(v), k);
    assert.ok(v && TEXTE.en[k], k);
  }
});

test("index.html: jeder Schlüssel ist da, und der deutsche Text steht schon im HTML", () => {
  const html = lies("index.html");
  const roh = (s) => s.replaceAll("&amp;", "&");
  let n = 0;
  for (const [, k, text] of html.matchAll(/data-i18n="([^"]+)"[^>]*>([^<]*)</g)) { assert.equal(roh(text), TEXTE.de[k], k); n += 1; }
  for (const [tag] of html.matchAll(/<\w+[^>]*data-i18n-attr="[^"]+"[^>]*>/g)) {
    for (const paar of tag.match(/data-i18n-attr="([^"]+)"/)[1].split(";")) {
      const [attr, k] = paar.split(":");
      assert.equal(roh(tag.match(new RegExp(`\\s${attr}="([^"]*)"`))?.[1] ?? ""), TEXTE.de[k], `${attr}:${k}`);
      n += 1;
    }
  }
  assert.ok(n > 30, `nur ${n} Texte gefunden`);
  assert.equal(html.match(/<title>([^<]*)</)[1], TEXTE.de["dokument.titel"]);
  assert.equal(html.match(/name="description" content="([^"]*)"/)[1], TEXTE.de["dokument.beschreibung"]);
});

test("jeder Schlüssel wird benutzt", () => {
  const code = ["main.js", "index.html", ...["data", "map", "sprache", "ui", "utils"].flatMap((o) =>
    readdirSync(new URL(`../../js/${o}/`, import.meta.url)).filter((f) => f !== "texte.js").map((f) => `js/${o}/${f}`))].map(lies).join("\n");
  // zusammengesetzte Schlüssel: t(`aus.${…}`), t(k ? `kommune.erfasst${…}` : …)
  const vorsilben = [...code.matchAll(/`([a-z_]+\.[a-z_.]*)\$\{/g)].map((m) => m[1]);
  const unbenutzt = Object.keys(TEXTE.de).filter((k) => !code.includes(k) && !vorsilben.some((v) => k.startsWith(v)));
  assert.deepEqual(unbenutzt, []);
});

test("Zahlen und Daten je Sprache", () => {
  assert.deepEqual([zahl(1234, "de"), zahl(1234, "en")], ["1.234", "1,234"]);
  assert.deepEqual([datum("2026-12-01", "de"), datum("2026-12-01", "en")], ["01.12.2026", "1 December 2026"]);
  assert.deepEqual([monatJahr("2025-09", "de"), monatJahr("2025-09", "en")], ["September 2025", "September 2025"]);
  assert.deepEqual([monatKurz("2025-05", "de"), monatKurz("2025-05", "en")], ["05/2025", "May 2025"]);
  assert.equal(t("plaene.n", { n: 3 }, "de"), "3 Pläne");
  assert.equal(t("gibt.es.nicht"), "gibt.es.nicht");
});
