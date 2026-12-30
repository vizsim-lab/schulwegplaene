// Gemeinsame Schritte der Browser-Tests. Getestet wird der Build; das Netz außer dem Testserver ist
// gesperrt – die Karte muss auch ohne Hintergrundkarte und Adresssuche laufen. Die Kartendaten sind
// die kleinen aus tests/unit/daten.js, damit neue Kommunen keinen Test brechen; die echten prüft
// tests/unit/vertrag.test.js. Die Uhr steht auf dem 29.12.2026: Altersklassen hängen am Jahr.
import { ABDECKUNG, FLAECHEN, INDEX } from "../unit/daten.js";

export async function sperreNetz(page, { daten = INDEX } = {}) {
  await page.clock.setFixedTime(new Date("2026-12-29T12:00:00"));
  await page.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, (route) => route.abort());
  if (!daten) return;
  for (const [datei, json] of Object.entries({ index: daten, abdeckung: ABDECKUNG, flaechen: FLAECHEN })) {
    await page.route(new RegExp(`/data/${datei}\\.json$`), (route) => route.fulfill({ json }));
  }
}

/** Seite öffnen und warten, bis die Karte bereit ist. `hash`: #-Teil, auch mit ?lang= davor;
 *  `daten: null` nimmt die echten Kartendaten. */
export async function oeffne(page, hash = "", optionen = {}) {
  const fehler = [];
  page.on("pageerror", (e) => fehler.push(e.message));
  await sperreNetz(page, optionen);
  await page.goto(`/index.html${hash}`);
  await page.waitForFunction(() => document.documentElement.dataset.bereit === "1");
  return fehler;
}

/** Bildschirmpunkt eines Orts oder einer Kommune (nach Name), nachdem die Karte dort steht. */
export async function punktVon(page, name, zoom) {
  return page.evaluate(async ({ name, zoom }) => {
    const { karte, daten } = window.__app;
    const x = [...daten.orte, ...daten.kommunen].find((o) => o.name === name);
    karte.jumpTo({ center: [x.lon, x.lat], zoom });
    await new Promise((ok) => { karte.once("idle", ok); karte.triggerRepaint(); });
    const p = karte.project([x.lon, x.lat]);
    return { x: p.x, y: p.y };
  }, { name, zoom });
}

/** Zähler einer Zeile der Legende. */
export const zaehler = (page, name) =>
  page.locator("#klassen-legende .legend-item", { hasText: name }).locator(".count-badge");
