// Handy und schmale Fenster: Legende als Sheet, nie zwei Panels übereinander, die Auswahl bleibt frei.
import { expect, test } from "@playwright/test";
import { oeffne, punktVon } from "./helpers.js";

test.describe("Handy", () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

  test("Legende startet als Streifen und klappt auf", async ({ page }) => {
    const fehler = await oeffne(page);
    const legende = page.locator("#legend");
    await expect(legende).toHaveClass(/collapsed/);
    await expect(page.locator("#fc-plaene")).toBeVisible();
    await expect(page.locator("#farbe-chips")).toBeHidden();
    await page.locator(".legend-heading").tap();
    await expect(legende).not.toHaveClass(/collapsed/);
    await expect(page.locator("#jahres-saeulen")).toBeVisible();
    // nichts ragt seitlich über das Fenster hinaus
    expect(await legende.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true);
    expect(fehler).toEqual([]);
  });

  test("Schule antippen, auch knapp daneben: Sheet statt Legende, der Punkt liegt darüber frei", async ({ page }) => {
    await oeffne(page);
    const p = await punktVon(page, "Käthe-Kollwitz-Schule", 13);
    await page.touchscreen.tap(p.x + 9, p.y + 9);
    const sheet = page.locator("#schule-detail");
    await expect(sheet.locator("h2")).toHaveText("Käthe-Kollwitz-Schule");
    await expect(page.locator("#legend")).toHaveClass(/collapsed/);
    await expect.poll(() => page.evaluate(() => {
      const { karte, schule } = window.__app;
      const y = karte.project([schule.ort.lon, schule.ort.lat]).y;
      return y > 0 && y < document.getElementById("schule-detail").getBoundingClientRect().top - 10;
    })).toBe(true);
    expect(await sheet.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true);
  });

  test("„Schulen in der Karte zeigen“ macht die Karte frei", async ({ page }) => {
    await oeffne(page, "#k=nordstadt");
    await page.locator("[data-zeigen]").tap();
    await expect(page.locator("#kommune-detail")).toBeHidden();
    await expect.poll(() => page.evaluate(() => window.__app.karte.getZoom())).toBeGreaterThan(10);
  });
});

test("Schmaler Laptop: Legende klappt für die Seitenleiste zu und danach wieder auf", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  await oeffne(page);
  const legende = page.locator("#legend");
  await expect(legende).not.toHaveClass(/collapsed/);
  await page.evaluate(() => { const a = window.__app; a.oeffneKommune(a.daten.kommunen[0]); });
  await expect(legende).toHaveClass(/collapsed/);
  await page.locator("#kommune-detail [data-schliessen]").click();
  await expect(legende).not.toHaveClass(/collapsed/);
});
