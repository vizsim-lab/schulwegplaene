// kommune.js — Steckbrief einer Kommune: Zugang, Umfang, Stand, Hinweis, Link zur Quelle und alle
// einzeln erfassten Pläne. Ein Plan in der Liste öffnet seine Schule (js/ui/schule.js), der Pfeil
// daneben gleich den Plan.
//
// Texte aus den Daten (Namen, Hinweise, Pflege) sind fremd: immer über esc() ins HTML, mit lang="de".
import { ZEICHEN, alterKlasse, planName, nurDatei, standKurz, zugangKlasse } from "../data/modell.js";
import { datum, t, zahl } from "../sprache/texte.js";
import { MELDEN, esc, punktHtml } from "./html.js";

export function erstelleKommune({ jetzt, gibSichtbar, beiPlan, beiZeigen, beiSchliessen }) {
  const el = document.getElementById("kommune-detail");
  let k = null;

  el.addEventListener("click", (e) => {
    if (e.target.closest("[data-schliessen]")) { schliesse(); return; }
    if (e.target.closest("[data-zeigen]")) { beiZeigen(k); return; }
    const plan = e.target.closest("button[data-plan]");
    if (plan) beiPlan(k.plaene[Number(plan.dataset.plan)]);
  });

  function zeige(kommune) {
    k = kommune;
    el.hidden = false;
    zeichne();
    el.scrollTop = 0;
  }

  function schliesse() {
    if (el.hidden) return;
    el.hidden = true;
    k = null;
    beiSchliessen?.();
  }

  function umfang() {
    const n = k.plaene.length;
    const werte = { n: zahl(n), umfang: zahl(k.umfang ?? 0) };
    const art = k.mindestens ? "_mindestens" : "";
    if (!n && ["auf_anfrage", "pruefen"].includes(k.zugang)) return ""; // dort sagt der Hinweis alles
    if (!n) return t(k.umfang ? `kommune.unerfasst${art}` : "kommune.unbekannt", werte);
    if (!k.umfang) return t("kommune.erfasst", werte);
    return n === k.umfang && !k.mindestens ? zahl(n) : t(`kommune.erfasst${art || "_von"}`, werte);
  }

  function fakten() {
    const jahre = k.plaene.map((p) => p.jahr).filter((j) => j != null);
    const [von, bis] = [Math.min(...jahre), Math.max(...jahre)];
    const ohne = k.plaene.length - jahre.length;
    return [
      ["kommune.umfang", umfang()],
      ["kommune.stand", jahre.length && (von === bis ? String(von) : t("jahre.bis", { von, bis }))],
      ["kommune.ohne_datum", ohne && t(ohne === 1 ? "plaene.1" : "plaene.n", { n: zahl(ohne) })],
      ["kommune.pflege", k.pflege, true],
    ].filter(([, wert]) => wert)
      .map(([name, wert, deutsch]) => `<div><dt>${esc(t(name))}</dt><dd${deutsch ? ' lang="de"' : ""}>${esc(wert)}</dd></div>`).join("");
  }

  function planZeile(p, i, sichtbar) {
    const name = planName(p);
    const vorweg = nurDatei(p) ? `<small>${esc(t(`aus.${p.stand_aus}_kurz`))}</small> ` : "";
    return `<li class="plan-zeile${sichtbar.has(p) ? "" : " is-aus"}">
      <button type="button" data-plan="${i}">${punktHtml(ZEICHEN[alterKlasse(p.jahr, jetzt)])}
        <span class="plan-name" lang="de">${esc(name)}</span><span class="plan-stand">${vorweg}${esc(standKurz(p))}</span></button>
      <a href="${esc(p.link)}" target="_blank" rel="noopener" title="${esc(t(p.direkt ? "plan.oeffnen" : "plan.zur_liste"))}" aria-label="${esc(t("plan.oeffnen_titel", { name }))}">↗</a></li>`;
  }

  function zeichne() {
    if (!k) return;
    const sichtbar = gibSichtbar();
    const aus = k.plaene.filter((p) => !sichtbar.has(p)).length;
    const zugang = zugangKlasse(k.zugang), was = fakten();
    el.innerHTML = `
      <header class="detail-kopf">
        <div>
          <div class="pop-eyebrow">${esc(t({ 5: "kommune.eyebrow_kreis", 9: "kommune.eyebrow_verband" }[k.ags.length] ?? "kommune.eyebrow", { land: t(`land.${k.land}`) }))}</div>
          <h2 class="detail-titel" lang="de">${esc(k.name)}</h2>
        </div>
        <button class="detail-zu" data-schliessen aria-label="${esc(t("schliessen"))}" type="button">×</button>
      </header>
      <div class="kommune-zugang">${punktHtml(ZEICHEN[zugang])}${esc(t(`zugang.${zugang}`))}</div>
      ${was ? `<dl class="detail-fakten">${was}</dl>` : ""}
      <p class="detail-text" lang="de">${esc(k.hinweis)}</p>
      <div class="detail-links">
        ${k.liste ? `<a class="knopf" href="${esc(k.liste)}" target="_blank" rel="noopener">${esc(t("kommune.zur_seite"))} ↗</a>` : ""}
        ${k.orte.length ? `<button type="button" class="knopf knopf--leise" data-zeigen>${esc(t("kommune.zeigen"))}</button>` : ""}
      </div>
      ${k.plaene.length ? `<div class="detail-abschnitt">${esc(t("kommune.liste"))}</div>
        ${aus ? `<div class="pop-meta">${esc(t("kommune.gefiltert", { n: zahl(aus) }))}</div>` : ""}
        <ul class="plan-liste">${k.plaene.map((p, i) => planZeile(p, i, sichtbar)).join("")}</ul>` : ""}
      <div class="pop-foot detail-links"><span class="pop-meta">${esc(t("kommune.recherche", { datum: datum(k.recherche) }))}</span>
        <a href="${MELDEN}" target="_blank" rel="noopener">${esc(t("kommune.melden"))}</a></div>`;
  }

  return { zeige, schliesse, aktualisiere: zeichne, get kommune() { return k; } };
}
