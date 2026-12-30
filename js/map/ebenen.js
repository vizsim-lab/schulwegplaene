// ebenen.js — Quellen und Ebenen der Karte: Kommunen (weit draußen), Schulen (nah dran), die Auswahl,
// und das Kärtchen unter der Maus. Farbe, Rand, Größe und Reihenfolge jedes Punkts rechnet
// js/data/modell.js; der Stil liest sie nur aus.
import { Popup } from "../lib/maplibre.js";
import { ZEICHEN, alterKlasse, planName, standText } from "../data/modell.js";
import { t } from "../sprache/texte.js";
import { esc, punktHtml } from "../ui/html.js";

const LEER = { type: "FeatureCollection", features: [] };
/** Hier übernehmen die Schulen: Kommunen mit verorteten Schulen verblassen, die übrigen bleiben. */
const WECHSEL = [9, 10];

/** Größe und Rand einer Kommune: weit draußen (Handy) kleiner, sonst liegen im Südwesten Hunderte
 *  Punkte übereinander. */
const mitZoom = (feld, stufen, mehr = 0) => ["interpolate", ["linear"], ["zoom"],
  ...stufen.flatMap(([zoom, anteil]) => [zoom, ["+", ["*", anteil, ["get", feld]], mehr]])];
const halbmesser = (mehr) => mitZoom("r", [[4.5, 0.45], [6, 0.68], [8, 1]], mehr);

const kreis = {
  "circle-color": ["get", "c"],
  "circle-stroke-color": ["get", "sc"],
  "circle-stroke-width": mitZoom("sw", [[4.5, 0.6], [6, 0.8], [8, 1]]),
};
const text = (feld, ab, groesse) => ({
  "text-field": ["step", ["zoom"], ["get", "name"], ab,
    ["case", ["==", ["get", "zeile"], ""], ["get", "name"],
      ["format", ["get", "name"], {}, "\n", {}, ["get", "zeile"], { "font-scale": 0.88, "text-color": "#4b5563" }]]],
  "text-font": ["Noto Sans Regular"],
  "text-size": groesse,
  "text-anchor": "top",
  "text-optional": true,
  "text-max-width": 11,
  ...feld,
});
const schrift = { "text-color": "#1f2937", "text-halo-color": "#ffffff", "text-halo-width": 1.4 };

export function fuegeEbenenHinzu(map) {
  for (const id of ["kommunen", "orte", "auswahl"]) map.addSource(id, { type: "geojson", data: LEER });
  const blende = (von, bis) => ["interpolate", ["linear"], ["zoom"], WECHSEL[0], von, WECHSEL[1], bis];

  map.addLayer({
    id: "auswahl-ring",
    type: "circle",
    source: "auswahl",
    paint: {
      "circle-color": "rgba(17, 24, 39, 0.14)",
      "circle-radius": halbmesser(5),
      "circle-stroke-color": "#111827",
      "circle-stroke-width": 2.5,
    },
  });
  // Kommunen mit verorteten Schulen: machen ab WECHSEL den Schulen Platz
  map.addLayer({
    id: "kommunen",
    type: "circle",
    source: "kommunen",
    maxzoom: WECHSEL[1],
    filter: ["==", ["get", "nah"], 1],
    layout: { "circle-sort-key": ["get", "o"] },
    paint: { ...kreis, "circle-radius": halbmesser(), "circle-opacity": blende(1, 0), "circle-stroke-opacity": blende(1, 0) },
  });
  map.addLayer({
    id: "kommunen-ohne",
    type: "circle",
    source: "kommunen",
    filter: ["==", ["get", "nah"], 0],
    layout: { "circle-sort-key": ["get", "o"] },
    paint: { ...kreis, "circle-radius": halbmesser() },
  });
  map.addLayer({
    id: "orte",
    type: "circle",
    source: "orte",
    minzoom: WECHSEL[0],
    layout: { "circle-sort-key": ["get", "o"] },
    paint: {
      ...kreis,
      "circle-radius": ["interpolate", ["linear"], ["zoom"], 9, 4, 12, 7, 15, 10],
      "circle-opacity": blende(0, 1),
      "circle-stroke-opacity": blende(0, 1),
    },
  });
  const kommunenText = (filter, id, mehr) => map.addLayer({
    id,
    type: "symbol",
    source: "kommunen",
    minzoom: 5.4,
    ...mehr,
    filter,
    layout: text({
      "text-offset": ["interpolate", ["linear"], ["get", "r"], 5, ["literal", [0, 0.75]], 14, ["literal", [0, 1.45]]],
      "symbol-sort-key": ["-", 0, ["get", "g"]],
    }, 6.6, 11.5),
    paint: schrift,
  });
  // Weit draußen eine Ebene für alle, sonst gälte der Vorrang der großen Städte nur je Ebene
  kommunenText(["has", "name"], "kommunen-text", { maxzoom: WECHSEL[1] });
  kommunenText(["==", ["get", "nah"], 0], "kommunen-ohne-text", { minzoom: WECHSEL[1] });
  map.addLayer({
    id: "orte-text",
    type: "symbol",
    source: "orte",
    minzoom: 12,
    layout: text({ "text-offset": [0, 0.85] }, 12, 11),
    paint: schrift,
  });
}

/** `kommunen` = null: keine, etwa wenn Flächen an ihrer Stelle stehen. */
export function setzePunkte(map, kommunen, orte) {
  map.getSource("kommunen")?.setData(kommunen ?? LEER);
  map.getSource("orte")?.setData(orte);
}

/** Ring um die gewählte Kommune oder Schule; `r`: Halbmesser ihres Punkts. */
export function setzeAuswahl(map, punkt, r = 7) {
  map.getSource("auswahl")?.setData(punkt
    ? { type: "Feature", geometry: { type: "Point", coordinates: [punkt.lon, punkt.lat] }, properties: { r } }
    : LEER);
}

/** Was unter einem Bildschirmpunkt liegt: { ort } oder { kommune } oder null. Finger treffen
 *  ungenauer als eine Maus, darum mit etwas Luft (`rand` in Pixeln). */
export function treffer(map, { x, y }, daten, rand = 2) {
  const kasten = [[x - rand, y - rand], [x + rand, y + rand]];
  const ebenen = ["orte", "kommunen", "kommunen-ohne"].filter((id) => map.getLayer(id));
  const nah = map.queryRenderedFeatures(kasten, { layers: ebenen }).map((f) => {
    const eintrag = f.layer.id === "orte" ? { ort: daten.orte[f.properties.i] } : { kommune: daten.kommunen[f.properties.i] };
    const p = map.project(f.geometry.coordinates);
    return { eintrag, d: Math.hypot(p.x - x, p.y - y) };
  });
  return nah.sort((a, b) => a.d - b.d)[0]?.eintrag ?? null;
}

const zeile = (z, name, wert) => `<div class="hk-zeile">${punktHtml(z)}<span lang="de">${esc(name)}</span><strong>${esc(wert)}</strong></div>`;

function kaertchen({ ort, kommune }, gibEintrag, jetzt) {
  if (ort) {
    const zeilen = ort.plaene.map((p) => zeile(ZEICHEN[alterKlasse(p.jahr, jetzt)],
      ort.plaene.length > 1 ? p.zusatz ?? planName(p) : t("hover.stand", { stand: "" }).trim(), standText(p))).join("");
    return `<div class="pop-eyebrow" lang="de">${esc(ort.kommune.name)}</div><div class="pop-title" lang="de">${esc(ort.name.replaceAll(" · ", ", "))}</div>
      ${zeilen}<div class="pop-pinhint">${esc(t("hover.schule"))}</div>`;
  }
  const e = gibEintrag(kommune);
  return `<div class="pop-eyebrow">${esc(t(`land.${kommune.land}`))}</div><div class="pop-title" lang="de">${esc(kommune.name)}</div>
    ${e?.zeile ? `<div>${esc(e.zeile)}</div>` : ""}<div class="pop-meta">${esc(e?.zugang ?? "")}</div>
    <div class="pop-pinhint">${esc(t("hover.kommune"))}</div>`;
}

/**
 * EIN Kärtchen unter der Maus – nur mit Maus: Auf Touch-Geräten (hover: none) käme es beim Antippen
 * und bliebe neben dem Sheet stehen, das dasselbe zeigt. `gibRand(punkt)`: verdeckte Ränder
 * (js/ui/platz.js), damit es sich zur freien Seite öffnet. `gibFlaeche(punkt)`: HTML für die Fläche
 * unter der Maus, wenn dort kein Punkt liegt; dann folgt das Kärtchen der Maus.
 */
export function bindeHover(map, { daten, jetzt, gibEintrag, gibRand, gibFlaeche }) {
  const popup = new Popup({ closeButton: false, closeOnClick: false, maxWidth: "290px", offset: 12 });
  const ohneHover = window.matchMedia("(hover: none)");
  map.on("mousemove", (e) => {
    if (ohneHover.matches) return;
    const ziel = treffer(map, e.point, daten);
    const html = ziel ? kaertchen(ziel, gibEintrag, jetzt) : gibFlaeche(e.point);
    map.getCanvas().style.cursor = html ? "pointer" : "";
    if (!html) { popup.remove(); return; }
    const ort = ziel?.ort ?? ziel?.kommune ?? { lon: e.lngLat.lng, lat: e.lngLat.lat };
    popup.setPadding(gibRand(e.point));
    popup.setLngLat([ort.lon, ort.lat]).setHTML(html).addTo(map);
  });
  map.getCanvas().addEventListener("mouseleave", () => popup.remove());
  return popup;
}
