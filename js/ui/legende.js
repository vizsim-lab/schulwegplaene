// legende.js — die Legende rechts: Farbe nach Alter, Zugang oder Abdeckung, Klassen mit Zählern, Zeitraum mit
// Säulen je Jahr, Quellen. Setzt nur ZUSTAND und ruft `geaendert()`; was die Karte daraus macht,
// entscheidet main.js.
//
// data-tip nur an reinen Hinweis-Zeichen (ⓘ), nie an Bedienelementen: Der Tooltip fängt Klicks darauf
// ab (Touch, js/ui/tooltip.js). Knöpfe tragen `title`. Texte über t(); nach einem Sprachwechsel baut
// `uebersetze()` alles Erzeugte neu.
import { ALTER, ZEICHEN, ZUGANG, jeJahr, klassenJahre, standardZustand } from "../data/modell.js";
import { ANTEILE, STUFEN } from "../data/abdeckung.js";
import { datum, prozent, t, zahl } from "../sprache/texte.js";
import { jahresSaeulen } from "./diagramme.js";
import { BKG, ENTFERNEN, esc, flaecheHtml, ODBL, punktHtml } from "./html.js";

const $ = (id) => document.getElementById(id);

/** Legende auf- oder zuklappen – von js/ui/platz.js, wenn eine Seitenleiste Platz braucht. Von Hand
 *  (Titelzeile) meldet die Legende das als Ereignis „legende-klappt“ (detail.vonHand). */
export function klappeLegende(zu) {
  const legende = $("legend");
  if (!legende || legende.classList.contains("collapsed") === zu) return;
  legende.classList.toggle("collapsed", zu);
  const pfeil = legende.querySelector(".toggle-root");
  pfeil?.classList.toggle("open", !zu);
  pfeil?.setAttribute("aria-expanded", String(!zu));
}

export function erstelleLegende({ daten, zustand, jetzt, geaendert }) {
  const legende = $("legend");
  const saeulen = jeJahr(daten);
  let stand = null; // zuletzt gezeichnete Zahlen: { klassen, kommunen, plaene, nurDatei }
  let abdeckung = { laedt: true }; // oder { fehler } oder { ebene, zahlen, summe } (js/data/abdeckung.js)

  // Ein-/Ausklappen: Wurzel und Abschnitte (Zustand als Klasse, CSS entscheidet)
  legende.addEventListener("click", (e) => {
    const kopf = e.target.closest("[data-toggle]");
    if (!kopf || e.target.closest("input, label, .info-icon, .sprachwahl")) return;
    const ziel = kopf.dataset.toggle === "legend-root" ? legende : kopf.closest(".legend-section");
    const zu = ziel.classList.toggle("collapsed");
    const pfeil = kopf.querySelector(".toggle-arrow");
    pfeil?.classList.toggle("open", !zu);
    pfeil?.setAttribute("aria-expanded", String(!zu));
    if (ziel === legende) legende.dispatchEvent(new CustomEvent("legende-klappt", { detail: { zu, vonHand: true } }));
  });
  if (legende.classList.contains("collapsed")) {
    const pfeil = legende.querySelector(".toggle-root");
    pfeil?.classList.remove("open");
    pfeil?.setAttribute("aria-expanded", "false");
  }

  const aendere = (neu) => {
    Object.assign(zustand, neu);
    zeichne();
    geaendert();
  };

  $("farbe-chips").addEventListener("click", (e) => {
    const b = e.target.closest("[data-farbe]");
    if (b && b.dataset.farbe !== zustand.farbe) aendere({ farbe: b.dataset.farbe });
  });

  // Zeitraum: zwei Regler übereinander
  const von = $("jahr-von");
  const bis = $("jahr-bis");
  for (const r of [von, bis]) {
    r.min = daten.jahre[0];
    r.max = daten.jahre[1];
    r.step = 1;
    r.addEventListener("input", () => {
      let [a, b] = [Number(von.value), Number(bis.value)];
      if (a > b) { if (r === von) b = a; else a = b; }
      aendere({ jahre: [a, b] });
    });
  }
  $("ohne-datum").addEventListener("change", (e) => aendere({ ohneDatum: e.target.checked }));
  $("filter-zurueck").addEventListener("click", () => {
    const { jahre, ohneDatum } = standardZustand(daten);
    aendere({ jahre, ohneDatum });
  });

  /** Knöpfe, Regler und Häkchen nach dem Zustand, dann die zuletzt gemeldeten Zahlen. */
  function zeichne() {
    $("farbe-chips").querySelectorAll("[data-farbe]").forEach((b) => {
      const an = b.dataset.farbe === zustand.farbe;
      b.classList.toggle("is-active", an);
      b.setAttribute("aria-checked", String(an));
    });
    const tip = { alter: "farbe.alter_tip", abdeckung: "farbe.abdeckung_tip" }[zustand.farbe];
    $("farbe-hinweis").innerHTML = esc(t(`farbe.${zustand.farbe}_hinweis`))
      + (tip ? ` <span class="info-icon" data-tip="${esc(t(tip))}">i</span>` : "");
    // Die Abdeckung zählt jeden Plan, gleich wie alt
    legende.querySelector('[data-section="filter"]').hidden = zustand.farbe === "abdeckung";
    [von.value, bis.value] = zustand.jahre;
    const [a, b] = zustand.jahre;
    $("jahre-wert").textContent = a === b ? a : `${a}–${b}`;
    $("jahres-saeulen").innerHTML = jahresSaeulen(saeulen, zustand.jahre, jetzt);
    $("ohne-datum").checked = zustand.ohneDatum;
    $("filter-zurueck").hidden = zustand.jahre.join() === daten.jahre.join() && zustand.ohneDatum;
    if (stand) zeichneZahlen(stand);
  }

  /** Stufen der Ebene, die die Karte gerade zeigt: Kreise oder Gemeinden. */
  function abdeckungHtml() {
    const { laedt, fehler, ebene, zahlen, summe } = abdeckung;
    if (laedt || fehler) return `<div class="legend-hint">${esc(t(fehler ? "farbe.abdeckung_fehler" : "farbe.abdeckung_laden"))}</div>`;
    const kreise = ebene === "kreise";
    const zeile = (k) => {
      const n = zahlen[ebene][k.id] ?? 0;
      return `<div class="legend-item${n ? "" : " is-leer"}"><span class="label-wrapper">${flaecheHtml(k)}${esc(t(kreise ? `anteil.${k.id}` : `stufe.${k.id}`))}</span>`
        + `<span class="count-badge" title="${esc(t(`klasse.anzahl.${ebene}`))}">${zahl(n)}</span></div>`;
    };
    return `<div class="legend-gruppe">${esc(t(kreise ? "anteil.titel" : "stufe.titel"))}</div>${(kreise ? ANTEILE : STUFEN).map(zeile).join("")}`
      + (kreise
        ? `<div class="legend-hint">${esc(t("anteil.summe", { prozent: prozent((summe.mit_plan / summe.grundschulen) * 100), n: zahl(summe.mit_plan), alle: zahl(summe.grundschulen) }))}</div>`
        : `<div class="legend-item"><span class="label-wrapper">${punktHtml(ZEICHEN.mit_plan)}${esc(t("klasse.schule_mit_plan"))}</span></div>`);
  }

  /** Was die Abdeckung zeigt, sobald sie geladen ist, und nach jedem Wechsel zwischen den Ebenen. */
  function setzeAbdeckung(neu) {
    abdeckung = neu;
    if (stand) zeichneZahlen(stand);
  }

  /** `klassen` aus zaehle(), dazu die Zahl der gezeigten Kommunen, Pläne und Hochladedaten. */
  function zeichneZahlen(neu) {
    stand = neu;
    const zeile = (klasse, name, was) => {
      const n = neu.klassen[klasse] ?? 0;
      return `<div class="legend-item${n ? "" : " is-leer"}"><span class="label-wrapper">${punktHtml(ZEICHEN[klasse])}${esc(name)}</span>`
        + `<span class="count-badge" title="${esc(t(`klasse.anzahl.${was}`))}">${zahl(n)}</span></div>`;
    };
    $("klassen-legende").innerHTML = zustand.farbe === "abdeckung" ? abdeckungHtml() : zustand.farbe === "zugang"
      ? ZUGANG.map((k) => zeile(k.id, t(`zugang.${k.id}`), "kommunen")).join("")
      : ALTER.map((k) => zeile(k.id, klassenJahre(k.id, jetzt), "plaene")).join("")
        + zeile("ohne", t("klasse.ohne"), "plaene")
        + `<div class="legend-gruppe">${esc(t("klasse.ohne_plaene"))}</div>`
        + zeile("digital", t("klasse.digital"), "kommunen") + zeile("offen", t("klasse.offen"), "kommunen");
    $("datei-hinweis").hidden = !neu.nurDatei;
    $("datei-hinweis").textContent = neu.nurDatei ? t(neu.nurDatei === 1 ? "farbe.datei_1" : "farbe.datei", { n: zahl(neu.nurDatei) }) : "";
    $("fc-kommunen").textContent = zahl(neu.kommunen);
    $("fc-plaene").textContent = zahl(neu.plaene);
  }

  /** Erzeugte Texte neu bauen (beim Start und nach einem Sprachwechsel). */
  function uebersetze() {
    $("quellen-text").innerHTML = `
      <p>${esc(t("quellen.plaene"))} <a href="${ENTFERNEN}" target="_blank" rel="noopener">${esc(t("quellen.entfernen"))}</a></p>
      <p>${esc(t("quellen.sammlung"))} <a href="${ODBL}" target="_blank" rel="noopener">${esc(t("quellen.lizenz"))}</a></p>
      <p>${esc(t("quellen.lagen"))}</p>
      <p>${esc(t("quellen.bkg"))} <a href="${BKG}" target="_blank" rel="noopener">${esc(t("quellen.bkg_liste"))}</a></p>
      <p>${esc(t("quellen.karte"))}</p>
      <p>${esc(t("quellen.stand", { datum: datum(daten.stand) }))}</p>`;
    zeichne();
  }

  uebersetze();
  return { zeichne, zeichneZahlen, setzeAbdeckung, uebersetze };
}
