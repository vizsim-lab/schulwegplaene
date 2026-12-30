// Ansicht „Abdeckung“: Flächen, Legende je Ebene, Seitenleiste eines Gebiets, Links.
import { expect, test } from "@playwright/test";
import { oeffne, zaehler } from "./helpers.js";

const gebiet = (page) => page.locator("#gebiet-detail");
const kommune = (page) => page.locator("#kommune-detail");

/** Karte dorthin stellen und auf die Stelle klicken. */
async function klickeAuf(page, lon, lat, zoom) {
  const p = await page.evaluate(async ({ lon, lat, zoom }) => {
    const { karte } = window.__app;
    karte.jumpTo({ center: [lon, lat], zoom });
    await new Promise((ok) => { karte.once("idle", ok); karte.triggerRepaint(); });
    const { x, y } = karte.project([lon, lat]);
    return { x, y };
  }, { lon, lat, zoom });
  await page.mouse.click(p.x, p.y);
}

test("Kreise weit draußen, Gemeinden nah dran, ohne Filter nach Jahren", async ({ page }) => {
  const fehler = await oeffne(page);
  await page.locator('[data-farbe="abdeckung"]').click();
  await expect(zaehler(page, "10 bis 25 %")).toHaveText("1");
  await expect(page.locator("#klassen-legende")).toContainText("50 % der Grundschulen: 4 von 8");
  await expect(page.locator(".filter-jahre")).toBeHidden();
  await expect(page).toHaveURL(/#f=abdeckung&/);
  await page.evaluate(() => window.__app.karte.jumpTo({ center: [11, 48], zoom: 8 }));
  await expect(zaehler(page, "durchsucht, nichts gefunden")).toHaveText("1");
  await expect(zaehler(page, "nicht lesbar")).toHaveText("1");
  await page.locator('[data-farbe="alter"]').click();
  await expect(page.locator(".filter-jahre")).toBeVisible();
  const flaechen = await page.evaluate(() => window.__app.karte.getLayoutProperty("gemeinden-flaeche", "visibility"));
  expect(flaechen).toBe("none");
  expect(fehler).toEqual([]);
});

test("Kreis: Anteil, Gemeinden zeigen; Gemeinde ohne Fund: Tag der Suche und Webseite", async ({ page }) => {
  await oeffne(page, "#f=abdeckung");
  await expect(zaehler(page, "10 bis 25 %")).toHaveText("1");
  await klickeAuf(page, 11.1, 48.1, 6);
  await expect(gebiet(page).locator("h2")).toHaveText("Südkreis");
  await expect(gebiet(page)).toContainText("Pläne für 25 % der Grundschulen");
  await expect(gebiet(page).locator(".detail-fakten dd")).toHaveText(["1 von 4", "1 von 3"]);
  await gebiet(page).locator("[data-gemeinden]").click();
  await expect(page.locator("#klassen-legende")).toContainText("durchsucht, nichts gefunden");
  await klickeAuf(page, 11.1, 48, 8);
  await expect(gebiet(page).locator("h2")).toHaveText("Leerdorf");
  await expect(gebiet(page).locator(".detail-fakten")).toContainText("28.12.2026");
  await expect(gebiet(page).locator("a.knopf")).toHaveAttribute("href", "https://leerdorf.example/");
  await expect(page).toHaveURL(/&g=09184002$/);
});

test("Plan beim Landkreis: Hinweis, und der Knopf führt zu dessen Plänen", async ({ page }) => {
  await oeffne(page, "#f=abdeckung&g=09184001");
  await expect(gebiet(page).locator("h2")).toHaveText("Aying");
  await expect(gebiet(page)).toContainText("sondern hier: Südkreis");
  await gebiet(page).locator("[data-kommune]").click();
  await expect(gebiet(page)).toBeHidden();
  await expect(kommune(page).locator("h2")).toHaveText("Südkreis");
});

test("Andere Ansicht schließt das Gebiet, Englisch übersetzt es", async ({ page }) => {
  await oeffne(page, "?lang=en#f=abdeckung&g=09184002");
  await expect(gebiet(page)).toContainText("searched, nothing found");
  await page.locator('[data-farbe="zugang"]').click();
  await expect(gebiet(page)).toBeHidden();
});

test("Flächen nicht erreichbar: Hinweis statt leerer Legende, die Karte läuft weiter", async ({ page }) => {
  await oeffne(page);
  await page.route(/\/data\/flaechen\.json$/, (route) => route.abort());
  await page.locator('[data-farbe="abdeckung"]').click();
  await expect(page.locator("#klassen-legende")).toContainText("konnten nicht geladen werden");
  await page.locator('[data-farbe="alter"]').click();
  await expect(zaehler(page, "digitale Karte")).toHaveText("1");
});
