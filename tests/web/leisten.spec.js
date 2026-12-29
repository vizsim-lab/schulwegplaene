// Seitenleisten: Steckbrief einer Kommune, Plan einer Schule, Links und Sprache.
import { expect, test } from "@playwright/test";
import { oeffne, punktVon } from "./helpers.js";

const kommune = (page) => page.locator("#kommune-detail");
const schule = (page) => page.locator("#schule-detail");

test("Klick auf eine Kommune: Umfang, Stand, alle Pläne, Link zur Quelle", async ({ page }) => {
  const fehler = await oeffne(page);
  const p = await punktVon(page, "Nordstadt", 7);
  await page.mouse.click(p.x, p.y);
  await expect(kommune(page).locator("h2")).toHaveText("Nordstadt");
  await expect(kommune(page).locator(".detail-fakten dd")).toHaveText(["4", "2011 bis 2026", "1 Plan"]);
  await expect(kommune(page).locator(".plan-zeile")).toHaveCount(4);
  await expect(kommune(page).locator(".plan-zeile").nth(1)).toContainText("hochgeladen 07/2024");
  await expect(kommune(page).locator("a.knopf")).toHaveAttribute("href", "https://nord.example/");
  await page.mouse.click(700, 850); // ins Leere: schließt
  await expect(kommune(page)).toBeHidden();
  expect(fehler).toEqual([]);
});

test("Umfang nennt, was fehlt", async ({ page }) => {
  await oeffne(page, "#k=suedkreis");
  await expect(kommune(page).locator(".pop-eyebrow")).toHaveText("Kreis · Bayern");
  await expect(kommune(page).locator(".detail-fakten")).toContainText("2 von mindestens 9 erfasst");
  await expect(kommune(page).locator(".detail-fakten")).toContainText("jährlich");
});

test("Kommune ohne einzelne Pläne: Hinweis statt leerer Liste", async ({ page }) => {
  await oeffne(page, "#k=fragdorf");
  await expect(kommune(page).locator(".kommune-zugang")).toHaveText("nur auf Anfrage");
  await expect(kommune(page).locator(".detail-text")).toHaveText("Hinweis");
  await expect(kommune(page).locator(".detail-fakten")).toHaveCount(0);
  await expect(kommune(page).locator(".plan-liste")).toHaveCount(0);
  await expect(kommune(page).locator(".knopf")).toHaveCount(0);
});

test("Filter: ausgeblendete Pläne bleiben in der Liste, blass und mit Hinweis", async ({ page }) => {
  await oeffne(page, "#k=nordstadt&j=2024-2026&o=0");
  await expect(kommune(page).locator(".plan-zeile.is-aus")).toHaveCount(2);
  await expect(kommune(page)).toContainText("Der Filter blendet 2 davon in der Karte aus.");
});

test("Von der Liste zur Schule und zurück", async ({ page }) => {
  await oeffne(page, "#k=nordstadt");
  await kommune(page).locator(".plan-zeile button").first().click();
  await expect(kommune(page)).toBeHidden();
  await expect(schule(page).locator("h2")).toHaveText("Grundschule Ahorn");
  await expect(schule(page).locator(".plan-karte")).toHaveCount(2);
  await expect(schule(page).locator(".plan-karte").nth(1)).toContainText("Ausschnitt");
  await expect(schule(page).locator(".plan-karte").nth(1)).toContainText("hochgeladen, der Plan kann älter sein");
  await expect(schule(page).locator("a.knopf").first()).toHaveAttribute("href", "https://nord.example/a.pdf");
  await expect(page).toHaveURL(/s=nordstadt:grundschule-ahorn$/);
  await schule(page).locator("[data-kommune]").click();
  await expect(kommune(page).locator("h2")).toHaveText("Nordstadt");
  await expect(schule(page)).toBeHidden();
});

test("Ein Plan für zwei Schulen nennt die andere", async ({ page }) => {
  await oeffne(page);
  const p = await punktVon(page, "Grundschule Mitte", 14);
  await page.mouse.click(p.x, p.y);
  await expect(schule(page).locator("h2")).toHaveText("Grundschule Mitte");
  await expect(schule(page)).toContainText("gilt auch für: Käthe-Kollwitz-Schule");
  await expect(schule(page)).toContainText("steht im Dateinamen");
});

test("Schule ohne Lage und ohne Datum: steht da, die Karte bleibt stehen", async ({ page }) => {
  await oeffne(page, "#m=6.00/51.00000/10.00000&s=nordstadt:westschule");
  await expect(schule(page).locator(".pop-hero")).toHaveText("ohne Datum");
  await expect(schule(page)).toContainText("noch nicht verortet");
  await expect(schule(page).locator("a.knopf")).toContainText("Zur Seite mit dem Plan");
  expect(await page.evaluate(() => window.__app.karte.getZoom())).toBe(6);
});

test("Zustand kommt nach dem Neuladen wieder", async ({ page }) => {
  await oeffne(page, "#f=zugang&j=2021-2025&s=suedkreis:grundschule-aying");
  await expect(schule(page).locator(".pop-hero")).toHaveText("Schuljahr 2025/26");
  await expect.poll(() => page.evaluate(() => location.hash)).toMatch(/^#f=zugang&j=2021-2025&m=[\d./]+&s=suedkreis:grundschule-aying$/);
  await page.reload();
  await page.waitForFunction(() => document.documentElement.dataset.bereit === "1");
  await expect(schule(page).locator("h2")).toHaveText("Grundschule Aying");
  await expect(page.locator("#jahre-wert")).toHaveText("2021–2025");
});

test("Englisch: Oberfläche und Titel, Namen und Hinweise bleiben deutsch", async ({ page }) => {
  await oeffne(page, "#k=nordstadt");
  await page.locator('[data-sprache="en"]').click();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(page).toHaveTitle(/^School route maps in Germany/);
  await expect(kommune(page).locator(".detail-fakten")).toContainText("2011 to 2026");
  await expect(kommune(page).locator("p[lang=de]")).toHaveText("Hinweis");
  await expect(page.locator("#klassen-legende")).toContainText("2019 and older");
  expect(await page.evaluate(() => location.search)).toBe("?lang=en");
});
