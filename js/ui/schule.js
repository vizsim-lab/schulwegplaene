// schule.js — Seitenleiste einer Schule: ihr Plan mit Stand, Herkunft des Datums und Link zum
// Original. Gibt es für die Schule mehrere Pläne (etwa einen Ausschnitt), stehen alle untereinander.
//
// Texte aus den Daten sind fremd: immer über esc() ins HTML, mit lang="de".
import { ZEICHEN, alterKlasse, planName, standText } from "../data/modell.js";
import { t } from "../sprache/texte.js";
import { MELDEN, esc, punktHtml } from "./html.js";

export function erstelleSchule({ jetzt, beiKommune, beiSchliessen }) {
  const el = document.getElementById("schule-detail");
  let plan = null; // der gewählte Plan
  let ort = null; // sein Punkt in der Karte (null: noch nicht verortet)

  el.addEventListener("click", (e) => {
    if (e.target.closest("[data-schliessen]")) schliesse();
    else if (e.target.closest("[data-kommune]")) beiKommune(plan.kommune);
  });

  function zeige(neuerPlan, neuerOrt = null) {
    plan = neuerPlan;
    ort = neuerOrt;
    el.hidden = false;
    zeichne();
    el.scrollTop = 0;
  }

  function schliesse() {
    if (el.hidden) return;
    el.hidden = true;
    plan = null;
    ort = null;
    beiSchliessen?.();
  }

  function karte(p, titel) {
    const herkunft = t(`aus.${p.stand_aus ?? "ohne"}`);
    const hier = ort ? ort.name.split(" · ") : [p.schulen[0]];
    const andere = p.schulen.filter((s) => !hier.includes(s));
    return `<section class="plan-karte">
      ${titel ? `<h3 lang="de">${esc(titel)}</h3>` : ""}
      <div class="detail-held">${punktHtml(ZEICHEN[alterKlasse(p.jahr, jetzt)], " punkt--gross")}
        <div><div class="pop-hero">${esc(standText(p))}</div><div class="pop-meta">${esc(herkunft)}</div></div></div>
      <a class="knopf" href="${esc(p.link)}" target="_blank" rel="noopener">${esc(t(p.direkt ? "plan.oeffnen" : "plan.zur_liste"))} ↗</a>
      ${andere.length ? `<p class="detail-text">${esc(t("plan.auch_fuer", { schulen: andere.join(", ") }))}</p>` : ""}
    </section>`;
  }

  function zeichne() {
    if (!plan) return;
    const plaene = ort ? ort.plaene : [plan];
    const name = ort ? ort.name.replaceAll(" · ", ", ") : planName(plan);
    // Überschrift je Plan nur, wo der Titel nicht genügt: mehrere Pläne oder ein Zusatz
    const titel = (p) => (plaene.length > 1 || (ort && p.zusatz) ? p.zusatz ?? p.schulen.join(", ") : "");
    const adresse = plan.adresse && !plan.adresse.startsWith(plan.kommune.name) ? plan.adresse : plan.adresse ?? "";
    el.innerHTML = `
      <header class="detail-kopf">
        <div>
          <div class="pop-eyebrow" lang="de">${esc(plan.kommune.name)}</div>
          <h2 class="detail-titel" lang="de">${esc(name)}</h2>
          ${adresse ? `<div class="pop-meta" lang="de">${esc(adresse)}</div>` : ""}
        </div>
        <button class="detail-zu" data-schliessen aria-label="${esc(t("schliessen"))}" type="button">×</button>
      </header>
      ${plaene.map((p) => karte(p, titel(p))).join("")}
      ${ort ? "" : `<p class="pop-meta">${esc(t("plan.ohne_lage"))}</p>`}
      <div class="pop-foot detail-links">
        <button type="button" class="link-knopf" data-kommune>${esc(t("plan.alle", { kommune: plan.kommune.name }))}</button>
        <a href="${MELDEN}" target="_blank" rel="noopener">${esc(t("plan.melden"))}</a>
      </div>`;
  }

  return { zeige, schliesse, aktualisiere: zeichne, get plan() { return plan; }, get ort() { return ort; } };
}
