// laden.js — Kartendaten holen: data/index.json für die Pläne (Aufbau:
// pipeline/src/schulwegplaene/site.py), dazu Zahlen und Flächen der Abdeckung, wenn sie jemand sehen will.
async function lade(datei) {
  const r = await fetch(`./data/${datei}`);
  if (!r.ok) throw new Error(`${datei}: HTTP ${r.status}`);
  return r.json();
}

export const ladeIndex = () => lade("index.json");

/** [abdeckung.json, flaechen.json]: zusammen rund ein Megabyte, darum erst auf Wunsch. */
export const ladeAbdeckung = () => Promise.all([lade("abdeckung.json"), lade("flaechen.json")]);
