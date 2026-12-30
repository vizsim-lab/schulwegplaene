// Start, Farbe, Filter, Suche, Kärtchen, Export.
import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { oeffne, punktVon, sperreNetz, zaehler } from "./helpers.js";

test("Start mit den echten Kartendaten: ohne Fehler, Deutschland im freien Teil der Karte", async ({ page }) => {
  const fehler = await oeffne(page, "", { daten: null });
  const stand = await page.evaluate(() => {
    const { karte, daten, platz } = window.__app;
    const f = platz.frei();
    return {
      kommunen: daten.kommunen.length,
      plaene: daten.plaene.length,
      frei: daten.kommunen.every((k) => {
        const p = karte.project([k.lon, k.lat]);
        return p.x > f.links && p.x < f.rechts && p.y > f.oben && p.y < f.unten;
      }),
    };
  });
  expect(stand.kommunen).toBeGreaterThan(50);
  expect(stand.frei).toBe(true);
  await expect(page.locator("#fc-kommunen")).toHaveText(stand.kommunen.toLocaleString("de-DE"));
  expect(Number((await page.locator("#fc-plaene").textContent()).replace(".", ""))).toBe(stand.plaene);
  expect(fehler).toEqual([]);
});

test("Alter: Pläne je Klasse, Kommunen ohne einzelne Pläne getrennt", async ({ page }) => {
  await oeffne(page);
  for (const [name, n] of [["2026", 1], ["2025", 1], ["2023 bis 2024", 1], ["2020 bis 2022", 1], ["2019 und älter", 1],
    ["ohne Datum", 1], ["digitale Karte", 1], ["noch nicht erfasst oder nicht im Netz", 1]]) {
    await expect(zaehler(page, name)).toHaveText(String(n));
  }
  await expect(page.locator("#datei-hinweis")).toHaveText(/^Bei einem Plan ist nur bekannt, von wann die Datei ist/);
});

test("Zugang: Legende zählt Kommunen, der Link merkt es sich", async ({ page }) => {
  await oeffne(page);
  await page.locator('[data-farbe="zugang"]').click();
  await expect(page.locator('[data-farbe="zugang"]')).toHaveAttribute("aria-checked", "true");
  await expect(zaehler(page, "Pläne je Schule im Netz")).toHaveText("2");
  await expect(zaehler(page, "digitale Karte oder Geodienst")).toHaveText("1");
  await expect(page).toHaveURL(/#f=zugang&/);
});

test("Zeitraum und „ohne Datum“ blenden aus, „Alle zeigen“ holt alles zurück", async ({ page }) => {
  await oeffne(page);
  await expect(page.locator("#filter-zurueck")).toBeHidden();
  await page.locator("#jahr-von").fill("2024");
  await expect(page.locator("#jahre-wert")).toHaveText("2024–2026");
  await expect(page.locator("#fc-plaene")).toHaveText("4"); // 2026, 2024, 2025 und der ohne Datum
  await expect(page.locator(".saeule.is-aus")).toHaveCount(2);
  await page.locator("#ohne-datum").uncheck();
  await expect(page.locator("#fc-plaene")).toHaveText("3");
  await expect(page.locator("#fc-kommunen")).toHaveText("2");
  await page.locator("#filter-zurueck").click();
  await expect(page.locator("#fc-plaene")).toHaveText("6");
  await expect(page.locator("#ohne-datum")).toBeChecked();
});

test("Säulen stehen über den Reglern: erste und letzte unter ihrem Griff", async ({ page }) => {
  await oeffne(page);
  const mitte = (b) => b.x + b.width / 2;
  const regler = await page.locator("#jahr-von").boundingBox();
  const saeulen = page.locator(".saeule");
  expect(Math.abs(mitte(await saeulen.first().boundingBox()) - (regler.x + 8))).toBeLessThan(1.5);
  expect(Math.abs(mitte(await saeulen.last().boundingBox()) - (regler.x + regler.width - 8))).toBeLessThan(1.5);
});

test("Weit draußen Kommunen, nah dran Schulen; Kommunen ohne verortete Schulen bleiben", async ({ page }) => {
  await oeffne(page);
  const sichtbar = (ebene) => page.evaluate((id) => window.__app.karte.queryRenderedFeatures({ layers: [id] }).length, ebene);
  await punktVon(page, "Nordstadt", 7);
  expect(await sichtbar("kommunen")).toBeGreaterThan(0);
  expect(await sichtbar("orte")).toBe(0);
  await punktVon(page, "Nordstadt", 12);
  expect(await sichtbar("kommunen")).toBe(0);
  expect(await sichtbar("orte")).toBe(3);
  await punktVon(page, "Fragdorf", 12);
  expect(await sichtbar("kommunen-ohne")).toBe(1);
});

test("Suche: eigene Treffer auch ohne Netz, Auswahl öffnet die Schule", async ({ page }) => {
  await oeffne(page);
  await page.locator("#search").fill("kaethe");
  const treffer = page.locator(".geocoder-result-item");
  await expect(treffer).toHaveCount(1);
  await expect(treffer).toContainText("Nordstadt, Schulwegplan 11.05.2011");
  await page.keyboard.press("Enter");
  await expect(page.locator("#schule-detail h2")).toHaveText("Käthe-Kollwitz-Schule");
  await page.locator("#search").fill("südkr");
  await page.locator(".geocoder-result-item").first().click();
  await expect(page.locator("#kommune-detail h2")).toHaveText("Südkreis");
  await expect(page.locator("#schule-detail")).toBeHidden();
});

test("Kärtchen unter der Maus: Kommune und Schule", async ({ page }) => {
  await oeffne(page);
  const zeige = async (name, zoom) => {
    const p = await punktVon(page, name, zoom);
    await page.mouse.move(p.x + 1, p.y + 1);
    await page.mouse.move(p.x, p.y);
  };
  const karte = page.locator(".maplibregl-popup");
  await zeige("Nordstadt", 7);
  await expect(karte).toContainText("4 Pläne, 2011 bis 2026");
  await expect(karte).toContainText("Pläne je Schule im Netz");
  await zeige("Grundschule Ahorn", 14);
  await expect(karte.locator(".hk-zeile")).toHaveCount(2); // der Plan und sein Ausschnitt
  await expect(karte).toContainText("Juli 2024");
});

test("CSV: die gezeigten Pläne", async ({ page }) => {
  await oeffne(page, "#j=2024-2026&o=0");
  const [datei] = await Promise.all([page.waitForEvent("download"), page.locator("#export-csv").click()]);
  expect(datei.suggestedFilename()).toBe("schulwegplaene_2026-12-29.csv");
  const zeilen = readFileSync(await datei.path(), "utf8").trim().split("\n");
  expect(zeilen).toHaveLength(4);
  expect(zeilen[1]).toContain("Nordstadt;NI;03101000;Grundschule Ahorn;;2026;seite");
});

test("Kartendaten fehlen: die Seite sagt es", async ({ page }) => {
  await sperreNetz(page, { daten: null });
  await page.route(/\/data\/index\.json$/, (r) => r.fulfill({ status: 404, body: "" }));
  await page.goto("/index.html");
  await expect(page.locator("#fehler")).toContainText("index.json: HTTP 404");
});
