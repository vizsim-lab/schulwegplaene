// modell.js — Kartendaten, Altersklassen, Filter, Punkte, Zähler, Suche, CSV.
//
// REIN halten (kein DOM, kein window): tests/unit/modell.test.js prüft es browserlos. Das laufende
// Jahr kommt als `jetzt` herein.
//
// Ein Plan gilt für eine oder mehrere Schulen. Ein Ort ist der Punkt einer Schule in der Karte, mit
// allen Plänen, die es für sie gibt. Weit draußen steht je Kommune ein Punkt, nah dran je Ort einer.
import { datum, monatJahr, monatKurz, t } from "../sprache/texte.js";

export const VERSION = 2; // Vertrag mit pipeline/src/schulwegplaene/site.py

const RAND = "rgba(17, 24, 39, 0.55)";

/**
 * Alter in Kalenderjahren, `bis` einschließlich. Blau bis drei Jahre, je jünger, desto dunkler, darüber
 * Orange: Nach drei Jahren sollen Pläne in Baden-Württemberg erneuert sein (docs/KARTE.md). Beide
 * Reihen sind je für sich und gegeneinander auf Farbfehlsichtigkeit geprüft.
 */
export const ALTER = [
  { id: "a0", bis: 0, farbe: "#17549e" },
  { id: "a1", bis: 1, farbe: "#337fe0" },
  { id: "a3", bis: 3, farbe: "#7db4f7" },
  { id: "a6", bis: 6, farbe: "#f08f49" },
  { id: "alt", bis: Infinity, farbe: "#b3480a" },
];

/** Zugang je Kommune; Geodienste stehen mit den digitalen Karten zusammen. */
export const ZUGANG = [
  { id: "plaene_online", farbe: "#2a78d6" },
  { id: "einzeln", farbe: "#7db4f7" },
  { id: "karte", farbe: "#1baf7a" },
  { id: "auf_anfrage", farbe: "#eb6834" },
  { id: "pruefen", farbe: "#9ca3af" },
];

/** Zeichen je Klasse: Füllung, Rand, Randbreite. Ohne Datum hohl, digitale Karte als Ring –
 *  damit nicht nur die Farbe den Unterschied trägt. */
export const ZEICHEN = {
  ...Object.fromEntries([...ALTER, ...ZUGANG].map((k) => [k.id, { fuellung: k.farbe, rand: RAND, breite: 1 }])),
  ohne: { fuellung: "#ffffff", rand: "#6b7280", breite: 1.6 },
  digital: { fuellung: "#ffffff", rand: "#17549e", breite: 3.5 },
  offen: { fuellung: "#c3c8d0", rand: "#6b7280", breite: 1 },
  mit_plan: { fuellung: "#0f3b73", rand: "#ffffff", breite: 1.5 }, // über den Flächen der Abdeckung
};

export const zugangKlasse = (zugang) => (zugang === "geodaten" ? "karte" : zugang);

const tabelle = ({ felder, werte }) =>
  werte.map((w, index) => ({ ...Object.fromEntries(felder.map((f, i) => [f, w[i]])), index }));

/** index.json -> { stand, kommunen, plaene, orte, jahre }; alles kennt sich gegenseitig. */
export function entpacke(index) {
  if (index.version !== VERSION) throw new Error(`Kartendaten Version ${index.version}, erwartet ${VERSION}`);
  const kommunen = tabelle(index.kommunen).map((k) => ({ ...k, plaene: [], orte: [] }));
  const plaene = tabelle(index.plaene).map((p) => ({
    ...p, kommune: kommunen[p.kommune], jahr: p.stand ? Number(p.stand.slice(0, 4)) : null, orte: [],
  }));
  const orte = tabelle(index.orte).map((o) => ({
    ...o, kommune: kommunen[o.kommune], plaene: o.plaene.map((i) => plaene[i]),
  }));
  for (const p of plaene) p.kommune.plaene.push(p);
  for (const o of orte) {
    o.kommune.orte.push(o);
    for (const p of o.plaene) p.orte.push(o);
  }
  const jahre = plaene.map((p) => p.jahr).filter((j) => j != null);
  return { stand: index.stand, kommunen, plaene, orte, jahre: [Math.min(...jahre), Math.max(...jahre)] };
}

/** `farbe`: alter | zugang | abdeckung (js/data/abdeckung.js); `jahre`: Zeitraum; `ohneDatum`: auch zeigen, was kein Datum hat. */
export const standardZustand = (daten) => ({ farbe: "alter", jahre: [...daten.jahre], ohneDatum: true });

export const imFilter = (plan, { jahre, ohneDatum }) =>
  (plan.jahr == null ? ohneDatum : plan.jahr >= jahre[0] && plan.jahr <= jahre[1]);

/** Altersklasse eines Jahres: a0 … alt, „ohne“ ohne Datum. */
export const alterKlasse = (jahr, jetzt) =>
  (jahr == null ? "ohne" : ALTER.find((k) => jetzt - jahr <= k.bis).id);

/** Mittlerer Plan: Die Hälfte ist so alt oder älter (bei gerader Zahl der ältere der beiden). */
export function mitte(jahre) {
  const j = [...jahre].sort((a, b) => a - b);
  return j.length ? j[Math.floor((j.length - 1) / 2)] : null;
}

const datiert = (plaene) => plaene.map((p) => p.jahr).filter((j) => j != null);

/** Klasse einer Kommune nach dem Alter ihrer gezeigten Pläne; ohne einzelne Pläne „digital“ (es
 *  gibt eine digitale Karte) oder „offen“ (noch nicht erfasst). */
function kommuneAlter(k, plaene, jetzt) {
  const jahre = datiert(plaene);
  // Sind mehr als die Hälfte ohne Datum, sagt der mittlere datierte Plan nichts über die Kommune
  if (plaene.length) return alterKlasse(jahre.length * 2 < plaene.length ? null : mitte(jahre), jetzt);
  return zugangKlasse(k.zugang) === "karte" ? "digital" : "offen";
}

/**
 * Was die Karte zeigt: { plaene, kommunen: [{ kommune, plaene, von, bis, klasse }],
 * orte: [{ ort, plaene, jahr, klasse }] }. Kommunen ohne einzeln erfasste Pläne haben kein Datum und
 * folgen darum dem Häkchen „ohne Datum“. Bei der Abdeckung zählt jeder Plan, gleich wie alt: Dort
 * gibt es den Filter nicht.
 */
export function ansicht(daten, zustand, jetzt) {
  if (zustand.farbe === "abdeckung") {
    const a = ansicht(daten, standardZustand(daten), jetzt);
    for (const e of [...a.kommunen, ...a.orte]) e.klasse = "mit_plan";
    return a;
  }
  const nachZugang = zustand.farbe === "zugang";
  const plaene = daten.plaene.filter((p) => imFilter(p, zustand));
  const sichtbar = new Set(plaene);
  const kommunen = [];
  for (const kommune of daten.kommunen) {
    const meine = kommune.plaene.filter((p) => sichtbar.has(p));
    if (kommune.plaene.length ? !meine.length : !zustand.ohneDatum) continue;
    const jahre = datiert(meine);
    kommunen.push({
      kommune,
      plaene: meine,
      von: jahre.length ? Math.min(...jahre) : null,
      bis: jahre.length ? Math.max(...jahre) : null,
      klasse: nachZugang ? zugangKlasse(kommune.zugang) : kommuneAlter(kommune, meine, jetzt),
    });
  }
  const orte = [];
  for (const ort of daten.orte) {
    const meine = ort.plaene.filter((p) => sichtbar.has(p));
    if (!meine.length) continue;
    const jahre = datiert(meine);
    const jahr = jahre.length ? Math.max(...jahre) : null; // mehrere Pläne: der jüngste zählt
    orte.push({ ort, plaene: meine, jahr, klasse: nachZugang ? zugangKlasse(ort.kommune.zugang) : alterKlasse(jahr, jetzt) });
  }
  return { plaene, kommunen, orte };
}

/** Zähler der Legende: nach Alter Pläne je Klasse (digital, offen: Kommunen), nach Zugang Kommunen. */
export function zaehle({ plaene, kommunen }, zustand, jetzt) {
  const n = {};
  const plus = (k) => { n[k] = (n[k] ?? 0) + 1; };
  if (zustand.farbe === "zugang") {
    for (const k of kommunen) plus(k.klasse);
  } else {
    for (const p of plaene) plus(alterKlasse(p.jahr, jetzt));
    for (const k of kommunen) if (!k.plaene.length) plus(k.klasse);
  }
  return n;
}

/** Pläne je Jahr über den ganzen Zeitraum der Daten: [[2007, 1], [2008, 0], …]. */
export function jeJahr(daten) {
  const [von, bis] = daten.jahre;
  const n = new Map(Array.from({ length: bis - von + 1 }, (_, i) => [von + i, 0]));
  for (const p of daten.plaene) if (p.jahr != null) n.set(p.jahr, n.get(p.jahr) + 1);
  return [...n];
}

const punkt = (lon, lat, klasse, mehr) => {
  const z = ZEICHEN[klasse];
  return {
    type: "Feature",
    geometry: { type: "Point", coordinates: [lon, lat] },
    properties: { c: z.fuellung, sc: z.rand, sw: z.breite, ...mehr },
  };
};
const sammlung = (features) => ({ type: "FeatureCollection", features });

/** Halbmesser einer Kommune in Pixeln: wächst mit der Zahl ihrer Pläne. */
export const halbmesser = (n) => Math.round((5.5 + Math.sqrt(n)) * 10) / 10;

/** Wessen Name zuerst Platz bekommt: größere Städte. Kreise und Gemeindeverbände zählen ein Viertel,
 *  sonst verdrängen sie die Stadt, die jeder kennt. */
const gewicht = ({ einwohner, ags }) => Math.round((einwohner ?? 0) / (ags.length === 8 ? 1 : 4));

/** Punkte der Kommunen. `nah` = 1: Beim Hineinzoomen übernehmen die Orte, der Punkt verschwindet. */
export function kommunenPunkte(a) {
  const mitOrten = new Set(a.orte.map((o) => o.ort.kommune));
  return sammlung(a.kommunen.map((e) => punkt(e.kommune.lon, e.kommune.lat, e.klasse, {
    i: e.kommune.index,
    r: halbmesser(e.plaene.length),
    o: -e.plaene.length, // kleine Punkte über großen, sonst verschwindet München unter seinem Landkreis
    nah: mitOrten.has(e.kommune) ? 1 : 0,
    name: e.kommune.name,
    zeile: kommuneZeile(e),
    g: gewicht(e.kommune),
  })));
}

export const ortePunkte = (a) => sammlung(a.orte.map((e) => punkt(e.ort.lon, e.ort.lat, e.klasse, {
  i: e.ort.index, name: e.ort.name, zeile: e.jahr == null ? "" : String(e.jahr), o: e.jahr == null ? 0 : -e.jahr, // ältere oben
})));

/** Suche in Schulen und Kommunen: jedes Wort muss vorkommen, Treffer am Anfang zuerst. */
export function suche(daten, text, hoechstens = 6) {
  const worte = flach(text).split(" ").filter(Boolean);
  if (!worte.length || worte.join("").length < 2) return [];
  const treffer = [];
  const pruefe = (heu, name, eintrag, vorrang) => {
    if (!worte.every((w) => heu.includes(w))) return;
    treffer.push({ ...eintrag, rang: (flach(name).startsWith(worte[0]) ? 0 : 2) + vorrang });
  };
  for (const kommune of daten.kommunen) pruefe(flach(kommune.name), kommune.name, { kommune, plan: null, name: kommune.name }, 0);
  for (const plan of daten.plaene) {
    for (const schule of plan.schulen) {
      pruefe(flach(`${schule} ${plan.zusatz ?? ""} ${plan.kommune.name}`), schule, { kommune: plan.kommune, plan, name: mitZusatz(schule, plan.zusatz) }, 1);
    }
  }
  return treffer.sort((a, b) => a.rang - b.rang || a.name.localeCompare(b.name, "de")).slice(0, hoechstens);
}

/** „Straße“ und „strasse“, „Käthe“ und „Kaethe“ gleich behandeln; Satzzeichen trennen Wörter. */
function flach(text) {
  return String(text).toLowerCase().replaceAll("ä", "ae").replaceAll("ö", "oe").replaceAll("ü", "ue").replaceAll("ß", "ss")
    .normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, " ").trim();
}

function csvFeld(v) {
  if (v == null) return "";
  const s = String(v);
  return /[";\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

/** CSV (Semikolon, UTF-8 mit BOM) der gezeigten Pläne, eine Zeile je Schule. Spalten und Werte
 *  bleiben in jeder Sprache gleich, neue Spalten kommen ans Ende. */
export function csv(plaene) {
  const zeilen = [["kommune", "land", "ags", "schule", "zusatz", "stand", "stand_aus", "link", "link_zum_plan", "lon", "lat"]];
  for (const p of plaene) {
    for (const schule of p.schulen) {
      const ort = p.orte.find((o) => o.name.split(" · ").includes(schule));
      zeilen.push([p.kommune.name, p.kommune.land, p.kommune.ags, schule, p.zusatz, p.stand, p.stand_aus, p.link, p.direkt ? "ja" : "nein", ort?.lon, ort?.lat]);
    }
  }
  return `\ufeff${zeilen.map((z) => z.map(csvFeld).join(";")).join("\n")}\n`;
}

/** Nur von der Datei weiß man ein Datum (erzeugt oder hochgeladen): Der Plan kann älter sein. */
export const nurDatei = (p) => p.stand_aus === "datei" || p.stand_aus === "upload";

// ---- Beschriftungen (folgen der Sprache) ----

export const mitZusatz = (name, zusatz) => (zusatz ? `${name} (${zusatz})` : name);
export const planName = (p) => mitZusatz(p.schulen.join(", "), p.zusatz);

const spanne = (von, bis) => (von === bis ? String(von) : t("jahre.bis", { von, bis }));

/** Jahre einer Altersklasse im Jahr `jetzt`: „2026“, „2023 bis 2024“, „2019 und älter“. */
export function klassenJahre(id, jetzt) {
  const i = ALTER.findIndex((k) => k.id === id);
  const juengste = jetzt - (i ? ALTER[i - 1].bis + 1 : 0);
  return ALTER[i].bis === Infinity ? t("jahre.aelter", { jahr: juengste }) : spanne(jetzt - ALTER[i].bis, juengste);
}

/** Zeile unter dem Namen einer Kommune: „70 Pläne, 2026“, „7 Pläne, 2007 bis 2021“, „digitale Karte“. */
export function kommuneZeile(e) {
  const n = e.plaene.length;
  if (!n) return zugangKlasse(e.kommune.zugang) === "karte" ? t("kommune.zeile.karte") : "";
  const plaene = t(n === 1 ? "plaene.1" : "plaene.n", { n });
  return e.von == null ? plaene : `${plaene}, ${spanne(e.von, e.bis)}`;
}

/** Stand eines Plans ausgeschrieben: „2026“, „September 2025“, „11.05.2009“, „Schuljahr 2026/27“. */
export function standText(p) {
  if (!p.stand) return t("stand.ohne");
  if (p.stand_aus === "schuljahr") return t("stand.schuljahr", { von: p.jahr, bis: String(p.jahr + 1).slice(2) });
  return p.stand.length === 4 ? p.stand : p.stand.length === 7 ? monatJahr(p.stand) : datum(p.stand);
}

/** Kurz, für Listen: „2026“, „09/2025“. */
export const standKurz = (p) => (!p.stand ? "–" : p.stand.length === 4 ? p.stand : monatKurz(p.stand));
