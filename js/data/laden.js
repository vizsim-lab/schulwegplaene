// laden.js — Kartendaten holen: data/index.json, eine Datei für alles (Aufbau:
// pipeline/src/schulwegplaene/site.py).
export async function ladeIndex() {
  const r = await fetch("./data/index.json");
  if (!r.ok) throw new Error(`index.json: HTTP ${r.status}`);
  return r.json();
}
