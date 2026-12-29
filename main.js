// main.js — Start der Karte: Daten laden, Karte und Legende aufbauen, Zustand <-> Karte.
//
// Ablauf: data/index.json laden (parallel zur Karte), Zustand aus dem Permalink (#…) lesen, Ebenen
// anlegen, bei jeder Änderung `zeichne()`. Links steht immer höchstens eine Seitenleiste: der
// Steckbrief einer Kommune oder eine Schule mit ihrem Plan. Test-Hook: window.__app (tests/web/).
import { Map as Karte } from "./js/lib/maplibre.js";
import { ladeIndex } from "./js/data/laden.js";
import {
  ansicht, csv, entpacke, halbmesser, kommuneZeile, kommunenPunkte, nurDatei, ortePunkte, standText, standardZustand,
  suche, zaehle, zugangKlasse,
} from "./js/data/modell.js";
import { addBasemapTerrain } from "./js/map/basemapTerrain.js";
import { bindeHover, fuegeEbenenHinzu, setzeAuswahl, setzePunkte, treffer } from "./js/map/ebenen.js";
import { t } from "./js/sprache/texte.js";
import { bindeUmschalter, ersteSprache, wendeAn } from "./js/sprache/umschalter.js";
import { erstelleKommune } from "./js/ui/kommune.js";
import { erstelleLegende } from "./js/ui/legende.js";
import { setupMobileLayout } from "./js/ui/mobileLayout.js";
import { erstellePlatz } from "./js/ui/platz.js";
import { erstelleSchule } from "./js/ui/schule.js";
import { addNavigationControl, beschrifteSteuerung, setupMapPanel } from "./js/ui/setupMapPanel.js";
import { setupTooltips } from "./js/ui/tooltip.js";
import { setupPhotonGeocoder } from "./js/utils/geocoder.js";
import { dekodiere, kodiere } from "./js/utils/permalinkFormat.js";

const DEUTSCHLAND = [[5.9, 47.3], [15.0, 55.05]];
const JETZT = new Date().getFullYear(); // Alter in Kalenderjahren (js/data/modell.js)

// Sprache sofort anwenden – vor dem Laden der Daten, damit die Legende nicht erst deutsch steht
ersteSprache();
wendeAn();

async function start() {
  setupTooltips();
  const karte = new Karte({
    container: "map", style: "./style.json", bounds: DEUTSCHLAND, attributionControl: { compact: true }, dragRotate: false,
  });
  // Auf den STIL warten, nicht auf "load": "load" kommt erst, wenn auch die Hintergrund-Kacheln da
  // sind – ist OpenFreeMap nicht erreichbar, bliebe die Karte sonst ganz leer.
  const [index] = await Promise.all([
    ladeIndex(),
    new Promise((ok) => (karte.isStyleLoaded() ? ok() : karte.once("style.load", ok))),
  ]);

  const daten = entpacke(index);
  const standard = standardZustand(daten);
  const aufruf = dekodiere(location.hash, standard);
  const zustand = aufruf.zustand;
  if (aufruf.karte) karte.jumpTo({ center: [aufruf.karte.lon, aufruf.karte.lat], zoom: aufruf.karte.zoom });

  addBasemapTerrain(karte);
  fuegeEbenenHinzu(karte);

  let a = { plaene: [], kommunen: [], orte: [] }; // was die Karte gerade zeigt
  let sichtbar = new Set();

  const kommune = erstelleKommune({
    jetzt: JETZT,
    gibSichtbar: () => sichtbar,
    beiPlan: (p) => oeffnePlan(p, { hin: true }),
    beiZeigen: (k) => {
      if (platz.mobil()) kommune.schliesse(); // auf dem Handy die Karte frei machen
      zeigeOrte(k);
    },
    beiSchliessen: () => { setzeAuswahl(karte, null); merkeLink(); },
  });
  const schule = erstelleSchule({
    jetzt: JETZT,
    beiKommune: (k) => oeffneKommune(k),
    beiSchliessen: () => { setzeAuswahl(karte, null); merkeLink(); },
  });
  const legende = erstelleLegende({ daten, zustand, jetzt: JETZT, geaendert: () => zeichne() });
  // Panels nehmen Rücksicht: Legende klappt bei Platzmangel zu, Auswahl bleibt sichtbar (js/ui/platz.js)
  const platz = erstellePlatz(karte);

  let nr = 0;
  function zeichne() {
    a = ansicht(daten, zustand, JETZT);
    sichtbar = new Set(a.plaene);
    setzePunkte(karte, kommunenPunkte(a), ortePunkte(a));
    legende.zeichneZahlen({
      klassen: zaehle(a, zustand, JETZT),
      kommunen: a.kommunen.length,
      plaene: a.plaene.length,
      nurDatei: a.plaene.filter(nurDatei).length,
    });
    kommune.aktualisiere();
    merkeLink();
    document.documentElement.dataset.gezeichnet = String(++nr);
  }

  let linkTimer = null;
  function merkeLink() {
    clearTimeout(linkTimer);
    linkTimer = setTimeout(() => {
      const c = karte.getCenter();
      const offen = { kommune: kommune.kommune?.code ?? null, plan: schule.plan?.id ?? null };
      history.replaceState(null, "", `#${kodiere(zustand, standard, { zoom: karte.getZoom(), lat: c.lat, lon: c.lng }, offen)}`);
    }, 250);
  }
  karte.on("moveend", merkeLink);

  function oeffneKommune(k, { sofort = false } = {}) {
    schule.schliesse();
    kommune.zeige(k);
    setzeAuswahl(karte, k, halbmesser(a.kommunen.find((e) => e.kommune === k)?.plaene.length ?? 0));
    platz.waehle([k.lon, k.lat], { sofort });
    merkeLink();
  }

  /** Schule eines Plans öffnen. `ort`: der angeklickte Punkt, sonst der erste des Plans; `hin`: die
   *  Karte dorthin bewegen (aus Liste und Suche). Ohne Lage bleibt die Karte, wo sie ist. */
  function oeffnePlan(p, { ort = p.orte[0] ?? null, hin = false, sofort = false } = {}) {
    kommune.schliesse();
    schule.zeige(p, ort);
    setzeAuswahl(karte, ort);
    if (ort && hin) {
      karte.flyTo({ center: [ort.lon, ort.lat], zoom: Math.max(karte.getZoom(), 13), offset: platz.versatz(), duration: sofort ? 0 : 900 });
    } else if (ort) {
      platz.waehle([ort.lon, ort.lat], { sofort });
    }
    merkeLink();
  }

  function zeigeOrte(k) {
    const [lon, lat] = ["lon", "lat"].map((x) => k.orte.map((o) => o[x]));
    karte.fitBounds([[Math.min(...lon), Math.min(...lat)], [Math.max(...lon), Math.max(...lat)]], { padding: platz.rand(), maxZoom: 14, duration: 900 });
  }

  const popup = bindeHover(karte, {
    daten,
    jetzt: JETZT,
    gibEintrag: (k) => {
      const e = a.kommunen.find((x) => x.kommune === k);
      return e && { zeile: kommuneZeile(e), zugang: t(`zugang.${zugangKlasse(k.zugang)}`) };
    },
    gibRand: (punkt) => platz.popupRand(punkt),
  });
  karte.on("click", (e) => {
    popup.remove(); // was das Kärtchen zeigte, steht gleich in der Seitenleiste
    const finger = e.originalEvent?.pointerType === "touch" || window.matchMedia("(hover: none)").matches;
    const ziel = treffer(karte, e.point, daten, finger ? 10 : 2);
    if (ziel?.ort) oeffnePlan(ziel.ort.plaene.find((p) => sichtbar.has(p)) ?? ziel.ort.plaene[0], { ort: ziel.ort });
    else if (ziel) oeffneKommune(ziel.kommune);
    else { kommune.schliesse(); schule.schliesse(); }
  });

  document.getElementById("export-csv").addEventListener("click", () => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([csv(a.plaene)], { type: "text/csv;charset=utf-8" }));
    link.download = `schulwegplaene_${daten.stand}.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });

  setupPhotonGeocoder(karte, {
    versatz: () => platz.versatz(),
    eigene: (text) => suche(daten, text).map((x) => ({
      primary: x.name,
      secondary: x.plan ? t("suche.plan", { kommune: x.kommune.name, stand: standText(x.plan) }) : t("suche.kommune"),
      waehle() {
        if (x.plan) {
          const ort = x.plan.orte.find((o) => o.name.split(" · ").includes(x.name)) ?? x.plan.orte[0] ?? null;
          oeffnePlan(x.plan, { ort, hin: true });
        } else {
          oeffneKommune(x.kommune);
          if (x.kommune.orte.length) zeigeOrte(x.kommune);
          else karte.flyTo({ center: [x.kommune.lon, x.kommune.lat], zoom: Math.max(karte.getZoom(), 9), offset: platz.versatz() });
        }
      },
    })),
  });
  setupMapPanel(karte);
  addNavigationControl(karte);
  beschrifteSteuerung();
  setupMobileLayout();
  // Ohne Ausschnitt im Link: ganz Deutschland, zwischen Suche, Legende und Rand
  if (!aufruf.karte) karte.fitBounds(DEUTSCHLAND, { padding: platz.rand(), animate: false });
  zeichne();

  // Sprachwechsel: statische Texte setzt der Umschalter, hier alles Erzeugte neu zeichnen
  bindeUmschalter(() => {
    popup.remove();
    beschrifteSteuerung(); // Kompass entsteht erst kurz nach dem Einhängen
    legende.uebersetze();
    zeichne();
    schule.aktualisiere();
  });

  const plan = aufruf.plan && daten.plaene.find((p) => p.id === aufruf.plan);
  const k = aufruf.kommune && daten.kommunen.find((x) => x.code === aufruf.kommune);
  if (plan) oeffnePlan(plan, { hin: !aufruf.karte, sofort: true });
  else if (k) {
    if (!aufruf.karte) karte.jumpTo({ center: [k.lon, k.lat], zoom: 8.5 });
    oeffneKommune(k, { sofort: true });
  }
  window.__app = { karte, daten, zustand, kommune, schule, platz, oeffneKommune, oeffnePlan, zeichne, ansicht: () => a };
  document.documentElement.dataset.bereit = "1";
}

start().catch((err) => {
  console.error(err);
  const el = document.getElementById("fehler");
  el.textContent = t("fehler.laden", { fehler: err.message });
  el.hidden = false;
});
