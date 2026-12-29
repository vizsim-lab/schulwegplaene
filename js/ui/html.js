// html.js — was Legende, Seitenleisten und Kärtchen gemeinsam ins HTML schreiben.
const REPO = "https://github.com/vizsim-lab/schulwegplaene/issues/new?template=";
export const MELDEN = `${REPO}plan-melden.yml`;
export const ENTFERNEN = `${REPO}link-entfernen.yml`;
/** Lizenz der Sammlung */
export const ODBL = "https://opendatacommons.org/licenses/odbl/1-0/";
/** Quellennachweis, den das BKG für seine Verwaltungsgebiete verlangt */
export const BKG = "https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg_nuts.pdf";

const ZEICHEN = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
/** Fremder Text (Namen, Hinweise, Links aus den Daten) nur so ins HTML. */
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ZEICHEN[c]);

/** Punkt wie in der Karte (ZEICHEN in js/data/modell.js). */
export const punktHtml = ({ fuellung, rand, breite }, klasse = "") =>
  `<span class="punkt${klasse}" style="background:${fuellung};border:${breite}px solid ${rand}" aria-hidden="true"></span>`;
