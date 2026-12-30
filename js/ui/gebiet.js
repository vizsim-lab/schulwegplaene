// gebiet.js — Seitenleiste eines Gebiets in der Ansicht „Abdeckung“: Kreis oder Gemeinde, was wir
// gefunden haben, wann gesucht wurde, und der Weg zu den Plänen.
//
// Texte aus den Daten (Namen, Webseiten) sind fremd: immer über esc() ins HTML, mit lang="de".
import { ANTEILE, STUFEN, anteil } from "../data/abdeckung.js";
import { datum, prozent, t, zahl } from "../sprache/texte.js";
import { MELDEN, esc, flaecheHtml } from "./html.js";

const KLASSEN = Object.fromEntries([...STUFEN, ...ANTEILE].map((k) => [k.id, k]));

export function erstelleGebiet({ beiKommune, beiGemeinden, beiSchliessen }) {
  const el = document.getElementById("gebiet-detail");
  let g = null;

  el.addEventListener("click", (e) => {
    if (e.target.closest("[data-schliessen]")) schliesse();
    else if (e.target.closest("[data-kommune]")) beiKommune(g.kommune);
    else if (e.target.closest("[data-gemeinden]")) beiGemeinden(g);
  });

  function zeige(gebiet) {
    g = gebiet;
    el.hidden = false;
    zeichne();
    el.scrollTop = 0;
  }

  function schliesse() {
    if (el.hidden) return;
    el.hidden = true;
    g = null;
    beiSchliessen?.();
  }

  const von = (n, alle) => t("gebiet.von", { n: zahl(n), alle: zahl(alle) });

  function fakten() {
    const gemeinde = g.art === "gemeinde";
    return [
      ["gebiet.grundschulen", g.grundschulen > 0 && von(g.mit_plan, g.grundschulen)],
      ["gebiet.gemeinden", !gemeinde && g.mit_schule > 1 && von(g.mit_plaenen, g.mit_schule)],
      ["gebiet.schulen", gemeinde && g.schulen > 0 && zahl(g.schulen)],
      ["gebiet.gesucht", gemeinde && g.gesucht && datum(g.gesucht)],
    ].filter(([, wert]) => wert).map(([name, wert]) => `<div><dt>${esc(t(name))}</dt><dd>${esc(wert)}</dd></div>`).join("");
  }

  function zeichne() {
    if (!g) return;
    const gemeinde = g.art === "gemeinde";
    const kopf = gemeinde ? t(`stufe.${g.klasse}`)
      : g.mit_plan ? t("gebiet.anteil", { prozent: prozent(anteil(g)) }) : t("gebiet.anteil_0");
    // Der Plan kommt vom Landkreis oder Verband, nicht von der Gemeinde selbst
    const fremd = gemeinde && g.klasse === "plan" && g.kommune && g.kommune.ags !== g.ags;
    const text = !gemeinde ? t("gebiet.text.kreis")
      : fremd ? t("gebiet.text.fremd", { name: g.kommune.name }) : t(`gebiet.text.${g.klasse}`);
    const weiter = g.kommune && (g.kommune.plaene.length || g.klasse !== "nichts");
    el.innerHTML = `
      <header class="detail-kopf">
        <div>
          <div class="pop-eyebrow">${esc(t(gemeinde ? "gebiet.gemeinde" : "gebiet.kreis", { land: t(`land.${g.land}`) }))}</div>
          <h2 class="detail-titel" lang="de">${esc(g.name)}</h2>
        </div>
        <button class="detail-zu" data-schliessen aria-label="${esc(t("schliessen"))}" type="button">×</button>
      </header>
      <div class="kommune-zugang">${flaecheHtml(KLASSEN[g.klasse])}${esc(kopf)}</div>
      <dl class="detail-fakten">${fakten()}</dl>
      <p class="detail-text">${esc(text)}</p>
      <div class="detail-links">
        ${weiter ? `<button type="button" class="knopf" data-kommune>${esc(t("gebiet.plaene", { name: g.kommune.name }))}</button>` : ""}
        ${!gemeinde && g.mit_schule > 1 ? `<button type="button" class="knopf knopf--leise" data-gemeinden>${esc(t("gebiet.zeigen"))}</button>` : ""}
        ${g.webseite ? `<a class="knopf knopf--leise" href="${esc(g.webseite)}" target="_blank" rel="noopener">${esc(t("gebiet.webseite"))} ↗</a>` : ""}
      </div>
      <div class="pop-foot detail-links"><span class="pop-meta">${esc(t("gebiet.papier"))}</span>
        <a href="${MELDEN}" target="_blank" rel="noopener">${esc(t("gebiet.melden"))}</a></div>`;
  }

  return { zeige, schliesse, aktualisiere: zeichne, get gebiet() { return g; } };
}
