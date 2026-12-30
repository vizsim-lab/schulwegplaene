// abdeckung.js — Ansicht „Abdeckung“: Wo gibt es Pläne, wo haben wir gesucht und nichts gefunden?
//
// REIN halten (kein DOM, kein window): tests/unit/abdeckung.test.js prüft es browserlos. Zahlen aus
// data/abdeckung.json (Aufbau: pipeline/src/schulwegplaene/abdeckung.py), Flächen aus
// data/flaechen.json (TopoJSON, pipeline/src/schulwegplaene/flaechen.py). Weit draußen stehen Kreise,
// nah dran Gemeinden.

export const VERSION = 1; // Vertrag mit pipeline/src/schulwegplaene/abdeckung.py

/** Ab hier Gemeinden statt Kreise. */
export const ZOOM_GEMEINDEN = 7;

const NICHTS = "#e9cb82"; // Sand: durchsucht, nichts gefunden – für Kreise und Gemeinden gleich

/** Stufen der Gemeinden in der Reihenfolge der Legende. `schraffur`: nicht nur die Farbe trennt. */
export const STUFEN = [
  { id: "plan", farbe: "#3f7cd8" },
  { id: "nichts", farbe: NICHTS },
  { id: "unklar", farbe: "#d5d8de", schraffur: "#8b919c" },
  { id: "ohne_schule", farbe: "#f3f4f6" },
];

/** Kreise nach dem Anteil der Grundschulen, für die wir einen Plan gefunden haben (`bis` in Prozent).
 *  Eine Farbe, je mehr, desto dunkler; die hellste ist gegen den Sandton auf Farbfehlsichtigkeit geprüft. */
export const ANTEILE = [
  { id: "k0", bis: 0, farbe: NICHTS },
  { id: "k10", bis: 10, farbe: "#b3cff3" },
  { id: "k25", bis: 25, farbe: "#7dadea" },
  { id: "k50", bis: 50, farbe: "#3f7cd8" },
  { id: "k100", bis: 100, farbe: "#17549e" },
];

const tabelle = ({ felder, werte }) => werte.map((w) => Object.fromEntries(felder.map((f, i) => [f, w[i]])));

/** Anteil in Prozent; ohne Grundschule 0. */
export const anteil = ({ mit_plan, grundschulen }) => (grundschulen ? (mit_plan / grundschulen) * 100 : 0);
export const anteilKlasse = (kreis) => ANTEILE.find((k) => anteil(kreis) <= k.bis).id;

export const ebeneFuer = (zoom) => (zoom < ZOOM_GEMEINDEN ? "kreise" : "gemeinden");

/**
 * abdeckung.json -> { gebiete: Map Schlüssel -> Gemeinde oder Kreis, kreise, gemeinden }. Jedes Gebiet
 * kennt `klasse` (STUFEN oder ANTEILE), `land` und seinen Eintrag in der Karte (`kommune` oder null).
 */
export function entpackeAbdeckung(roh, daten) {
  if (roh.version !== VERSION) throw new Error(`Abdeckung Version ${roh.version}, erwartet ${VERSION}`);
  const je = new Map(daten.kommunen.map((k) => [k.code, k]));
  const kreise = tabelle(roh.kreise).map((k) => ({
    ...k, art: "kreis", klasse: anteilKlasse(k), kommune: je.get(k.kommune) ?? null,
  }));
  const gebiete = new Map(kreise.map((k) => [k.ags, k]));
  const gemeinden = tabelle(roh.gemeinden).map((g) => {
    const kreis = gebiete.get(g.ags.slice(0, 5));
    return { ...g, art: "gemeinde", klasse: roh.stufen[g.stufe], land: kreis.land, kreis, kommune: je.get(g.kommune) ?? null };
  });
  for (const g of gemeinden) gebiete.set(g.ags, g);
  return { kreise, gemeinden, gebiete };
}

/** Wie viele Kreise und Gemeinden in welcher Klasse: { kreise: { k0: 193, … }, gemeinden: { plan: … } }. */
export function zaehleGebiete({ kreise, gemeinden }) {
  const n = (liste) => liste.reduce((summe, { klasse }) => ({ ...summe, [klasse]: (summe[klasse] ?? 0) + 1 }), {});
  return { kreise: n(kreise), gemeinden: n(gemeinden) };
}

/** Grundschulen in Deutschland: { mit_plan, grundschulen }. */
export const summe = ({ kreise }) => kreise.reduce(
  (s, k) => ({ mit_plan: s.mit_plan + k.mit_plan, grundschulen: s.grundschulen + k.grundschulen }),
  { mit_plan: 0, grundschulen: 0 },
);

const FARBEN = Object.fromEntries([...STUFEN, ...ANTEILE].map((k) => [k.id, k.farbe]));

/** Eine Ebene des TopoJSON als GeoJSON, jede Fläche mit Schlüssel, Klasse und Farbe. Gebiete ohne
 *  Zahlen (gemeindefreie Wälder) bekommen `leer`. */
export function flaechen(topo, ebene, gebiete) {
  const { scale: [sx, sy], translate: [tx, ty] } = topo.transform;
  topo.linien ??= topo.arcs.map((arc) => {
    let [x, y] = [0, 0];
    return arc.map(([dx, dy]) => [(x += dx) * sx + tx, (y += dy) * sy + ty]);
  });
  const ring = (nummern) => nummern.flatMap((n, i) => {
    const linie = n >= 0 ? topo.linien[n] : [...topo.linien[~n]].reverse();
    return i ? linie.slice(1) : linie; // der erste Punkt ist der letzte der Linie davor
  });
  return {
    type: "FeatureCollection",
    features: topo.objects[ebene].geometries.map(({ id, arcs }) => {
      const klasse = gebiete.get(id)?.klasse ?? "leer";
      return {
        type: "Feature",
        geometry: { type: "MultiPolygon", coordinates: arcs.map((p) => p.map(ring)) },
        properties: { ags: id, klasse, c: FARBEN[klasse] ?? "#ffffff" },
      };
    }),
  };
}

/** Umriss einer Fläche als [[West, Süd], [Ost, Nord]]. */
export function umriss({ coordinates }) {
  const punkte = coordinates.flat(2);
  const [x, y] = [0, 1].map((i) => punkte.map((p) => p[i]));
  const grenze = (f, werte) => werte.reduce((a, b) => f(a, b));
  return [[grenze(Math.min, x), grenze(Math.min, y)], [grenze(Math.max, x), grenze(Math.max, y)]];
}
