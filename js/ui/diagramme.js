// diagramme.js — Säulen je Jahr als HTML-Text. REIN (kein DOM), browserlos getestet.
//
// Die Säulen stehen genau über den Reglern des Zeitraums: Der Griff eines Reglers ist 16 px breit, sein
// Weg reicht also von 8 px bis zur Breite minus 8 px. Darum rechnet CSS die Lage aus dem Anteil `--x`
// (style.css, .saeule) – so passt es bei jeder Breite der Legende.
import { ZEICHEN, alterKlasse } from "../data/modell.js";
import { t } from "../sprache/texte.js";

export const HOEHE = 38; // px für die höchste Säule

/** `werte`: jeJahr() aus modell.js; Jahre außerhalb der Auswahl sind blass. */
export function jahresSaeulen(werte, [von, bis], jetzt) {
  const max = Math.max(...werte.map(([, n]) => n), 1);
  const breite = Math.max(werte.length - 1, 1);
  return werte.map(([jahr, n], i) => {
    if (!n) return "";
    const h = Math.max(2, Math.round((n / max) * HOEHE)); // auch ein einzelner Plan bleibt sichtbar
    const an = jahr >= von && jahr <= bis;
    return `<span class="saeule${an ? "" : " is-aus"}" style="--x:${(i / breite).toFixed(4)};height:${h}px;background:${ZEICHEN[alterKlasse(jahr, jetzt)].fuellung}" title="${t(n === 1 ? "saeule.1" : "saeule.n", { jahr, n })}"></span>`;
  }).join("");
}
