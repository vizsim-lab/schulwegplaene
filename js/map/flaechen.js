// flaechen.js — Ebenen der Ansicht „Abdeckung“: weit draußen Kreise, nah dran Gemeinden, darüber die
// Umrisse der Kreise und der Rand des gewählten Gebiets. Farben und Klassen rechnet
// js/data/abdeckung.js. Die Flächen liegen unter Grenzen und Ortsnamen der Hintergrundkarte.
import { STUFEN, ZOOM_GEMEINDEN, ebeneFuer } from "../data/abdeckung.js";

const LEER = { type: "FeatureCollection", features: [] };
const MUSTER = "schraffur";
const EBENEN = ["kreise-flaeche", "gemeinden-flaeche", "gemeinden-schraffur", "gemeinden-linie", "kreise-linie", "gebiet-auswahl"];
const DECKKRAFT = 0.78;
const QUELLE = "© BKG (2026) dl-de/by-2-0";
/** Ortsnamen der Hintergrundkarte sind hellgrau und gingen auf den Flächen unter. */
const SCHRIFT = { "text-color": "#1f2937", "text-halo-color": "rgba(255, 255, 255, 0.85)", "text-halo-width": 1.4 };

/** Schräge Striche als Bild, nahtlos aneinanderlegbar: 8 × 8 Pixel, für scharfe Displays doppelt. */
function schraffur(farbe) {
  const n = 16;
  const rgb = [1, 3, 5].map((i) => parseInt(farbe.slice(i, i + 2), 16));
  const data = new Uint8Array(n * n * 4);
  for (let y = 0; y < n; y += 1) {
    for (let x = 0; x < n; x += 1) if ((x + y) % n < 5) data.set([...rgb, 255], (y * n + x) * 4);
  }
  return { width: n, height: n, data };
}

/** Vor dieser Ebene einfügen: Grenzen und Ortsnamen bleiben über den Flächen, die Punkte auch. */
function darunter(map) {
  const ebenen = map.getStyle().layers ?? [];
  return ebenen.find((l) => /^boundary/.test(l.id) || l.type === "symbol" || l.id === "auswahl-ring")?.id;
}

/** Ebenen anlegen; `kreise` und `gemeinden` sind GeoJSON aus flaechen() (js/data/abdeckung.js). */
export function fuegeFlaechenHinzu(map, { kreise, gemeinden }) {
  map.addImage(MUSTER, schraffur(STUFEN.find((s) => s.schraffur).schraffur), { pixelRatio: 2 });
  map.addSource("kreise", { type: "geojson", data: kreise, attribution: QUELLE });
  map.addSource("gemeinden", { type: "geojson", data: gemeinden, attribution: QUELLE });
  map.addSource("gebiet", { type: "geojson", data: LEER });
  const davor = darunter(map);
  const flaeche = (source, mehr) => map.addLayer({
    id: `${source}-flaeche`, type: "fill", source, ...mehr,
    paint: { "fill-color": ["get", "c"], "fill-opacity": ["match", ["get", "klasse"], ["ohne_schule", "leer"], 0.5, DECKKRAFT], "fill-antialias": false },
  }, davor);
  flaeche("kreise", { maxzoom: ZOOM_GEMEINDEN });
  flaeche("gemeinden", { minzoom: ZOOM_GEMEINDEN });
  map.addLayer({
    id: "gemeinden-schraffur", type: "fill", source: "gemeinden", minzoom: ZOOM_GEMEINDEN,
    filter: ["==", ["get", "klasse"], "unklar"],
    paint: { "fill-pattern": MUSTER, "fill-opacity": 0.8 },
  }, davor);
  map.addLayer({
    id: "gemeinden-linie", type: "line", source: "gemeinden", minzoom: ZOOM_GEMEINDEN,
    paint: { "line-color": "#ffffff", "line-width": ["interpolate", ["linear"], ["zoom"], 7, 0.4, 11, 1.4] },
  }, davor);
  map.addLayer({
    id: "kreise-linie", type: "line", source: "kreise",
    paint: {
      "line-color": ["step", ["zoom"], "#ffffff", ZOOM_GEMEINDEN, "#6b7280"],
      "line-width": ["interpolate", ["linear"], ["zoom"], 5, 0.5, 7, 0.9, 11, 1.8],
    },
  }, davor);
  map.addLayer({
    id: "gebiet-auswahl", type: "line", source: "gebiet", layout: { "line-join": "round" },
    paint: { "line-color": "#111827", "line-width": 2.5 },
  }, davor);
}

const vorher = new Map(); // Schrift der Ortsnamen, bevor die Flächen kamen: Ebene -> { Eigenschaft: Wert }

export function zeigeFlaechen(map, an) {
  if (!map.getLayer(EBENEN[0])) return; // noch nicht geladen
  for (const id of EBENEN) map.setLayoutProperty(id, "visibility", an ? "visible" : "none");
  for (const { id } of map.getStyle().layers.filter((l) => /^place_/.test(l.id))) {
    if (!vorher.has(id)) vorher.set(id, Object.fromEntries(Object.keys(SCHRIFT).map((k) => [k, map.getPaintProperty(id, k)])));
    for (const [k, wert] of Object.entries(an ? SCHRIFT : vorher.get(id))) map.setPaintProperty(id, k, wert);
  }
}

/** Rand um das gewählte Gebiet; ohne Fläche keiner. */
export const waehleFlaeche = (map, feature) => map.getSource("gebiet")?.setData(feature ?? LEER);

/** Schlüssel des Gebiets unter einem Bildschirmpunkt oder null. */
export function flaecheBei(map, { x, y }) {
  const id = `${ebeneFuer(map.getZoom())}-flaeche`;
  if (!map.getLayer(id)) return null;
  return map.queryRenderedFeatures([x, y], { layers: [id] })[0]?.properties.ags ?? null;
}
