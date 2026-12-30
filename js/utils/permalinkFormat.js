// permalinkFormat.js — Zustand der Karte <-> URL-Hash. REIN (kein DOM, kein window), browserlos
// getestet (tests/unit/permalink.test.js); die Bindung an die Adresszeile steht in main.js.
//
// Kürzel sind ein Vertrag mit geteilten Links: nie umdeuten, nur ergänzen. Was dem Standard
// entspricht, steht nicht im Link.
//   f   Farbe            zugang | abdeckung (fehlt: Alter der Pläne)
//   j   Zeitraum         2010-2024
//   o   ohne Datum       0 = ausblenden
//   m   Kartenausschnitt zoom/lat/lon
//   k   Kommune          ihr Code (Steckbrief offen)
//   s   Schule           die id eines Plans aus index.json (hat Vorrang vor k)
//   g   Gebiet           Schlüssel eines Kreises (5 Ziffern) oder einer Gemeinde (8), nur mit f=abdeckung
const ID = /^[a-z][a-z0-9_]*:[a-z0-9-]+$/;

export function kodiere(zustand, standard, karte = null, { kommune = null, plan = null, gebiet = null } = {}) {
  const p = new URLSearchParams();
  if (zustand.farbe !== standard.farbe) p.set("f", zustand.farbe);
  if (zustand.jahre.join() !== standard.jahre.join()) p.set("j", zustand.jahre.join("-"));
  if (zustand.ohneDatum !== standard.ohneDatum) p.set("o", zustand.ohneDatum ? "1" : "0");
  if (karte) p.set("m", `${karte.zoom.toFixed(2)}/${karte.lat.toFixed(5)}/${karte.lon.toFixed(5)}`);
  if (plan) p.set("s", plan);
  else if (kommune) p.set("k", kommune);
  else if (gebiet && zustand.farbe === "abdeckung") p.set("g", gebiet);
  return p.toString().replaceAll("%2F", "/").replaceAll("%3A", ":");
}

/** Hash -> { zustand (vollständig, Standard ergänzt), karte, kommune, plan, gebiet }; Ungültiges wird ignoriert. */
export function dekodiere(hash, standard) {
  const p = new URLSearchParams(String(hash ?? "").replace(/^#/, ""));
  const zustand = { ...standard, jahre: [...standard.jahre] };
  if (["alter", "zugang", "abdeckung"].includes(p.get("f"))) zustand.farbe = p.get("f");
  const j = /^(\d{4})-(\d{4})$/.exec(p.get("j") ?? "");
  if (j) {
    const von = Math.max(standard.jahre[0], Number(j[1]));
    const bis = Math.min(standard.jahre[1], Number(j[2]));
    if (von <= bis) zustand.jahre = [von, bis];
  }
  if (["0", "1"].includes(p.get("o"))) zustand.ohneDatum = p.get("o") === "1";
  let karte = null;
  const m = /^(\d+(?:\.\d+)?)\/(-?\d+(?:\.\d+)?)\/(-?\d+(?:\.\d+)?)$/.exec(p.get("m") ?? "");
  if (m) {
    const [zoom, lat, lon] = m.slice(1).map(Number);
    if (zoom <= 22 && Math.abs(lat) <= 85 && Math.abs(lon) <= 180) karte = { zoom, lat, lon };
  }
  const plan = ID.test(p.get("s") ?? "") ? p.get("s") : null;
  const kommune = !plan && /^[a-z][a-z0-9_]*$/.test(p.get("k") ?? "") ? p.get("k") : null;
  const gebiet = !plan && !kommune && zustand.farbe === "abdeckung" && /^\d{5}(?:\d{3})?$/.test(p.get("g") ?? "") ? p.get("g") : null;
  return { zustand, karte, kommune, plan, gebiet };
}
