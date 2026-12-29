// texte.js — die Texte der Oberfläche auf Deutsch (Standard) und Englisch, dazu Zahlen und Daten im
// Format der Sprache. REIN (kein DOM, kein window): tests/unit/texte.test.js prüft, dass beide
// Sprachen dieselben Schlüssel und Platzhalter haben.
//
// Übersetzt wird, was die Oberfläche selbst schreibt. Inhalte aus den Daten (Namen, Hinweise, Pflege)
// bleiben deutsch, im HTML mit lang="de". Neue Texte immer in beiden Sprachen.

export const SPRACHEN = ["de", "en"];
const GEBIETE = { de: "de-DE", en: "en-GB" };
let aktuell = "de";

export const sprache = () => aktuell;

export function setzeSprache(s) {
  if (SPRACHEN.includes(s)) aktuell = s;
  return aktuell;
}

export const TEXTE = {
  de: {
    "dokument.titel": "Schulwegpläne in Deutschland – wo es sie gibt und wie alt sie sind",
    "dokument.beschreibung": "Schulwegpläne deutscher Städte und Gemeinden auf einer Karte: wo es sie gibt, von wann sie sind und wo man sie findet. Im Aufbau, noch unvollständig.",
    "karte": "Karte",
    "schliessen": "Schließen",
    "sprache.wahl": "Sprache wählen",
    "fehler.laden": "Die Karte konnte nicht geladen werden: {fehler}",

    "legende.untertitel": "Wo es sie gibt und wie alt sie sind",
    "legende.info": "Gesammelt aus den Webseiten von Städten, Gemeinden, Kreisen und Schulen. Vollständig ist das nicht: Kein Punkt heißt nicht, dass es keinen Plan gibt. Viele werden nur auf Papier verteilt.",
    "legende.klappen": "Legende ein-/ausklappen",

    "farbe.titel": "Was die Farbe zeigt",
    "farbe.gruppe": "Farbe nach",
    "farbe.alter": "Alter der Pläne",
    "farbe.zugang": "Zugang",
    "farbe.alter_hinweis": "Blau: höchstens drei Jahre alt. Kommunen haben die Farbe ihres mittleren Plans, nah dran steht jede Schule für sich.",
    "farbe.alter_tip": "Gerechnet in Kalenderjahren. In Baden-Württemberg sollen Schulwegpläne alle drei Jahre erneuert werden, andere Länder nennen meist keine Frist. Mittlerer Plan heißt: Die Hälfte der Pläne ist so alt oder älter. Je mehr Pläne, desto größer der Punkt.",
    "farbe.zugang_hinweis": "Wie man in einer Kommune an die Pläne kommt.",
    "farbe.datei": "Bei {n} Plänen ist nur bekannt, von wann die Datei ist. Sie können älter sein.",
    "farbe.datei_1": "Bei einem Plan ist nur bekannt, von wann die Datei ist. Er kann älter sein.",
    "klasse.anzahl.plaene": "Pläne in der Karte",
    "klasse.anzahl.kommunen": "Kommunen in der Karte",
    "klasse.ohne": "ohne Datum",
    "klasse.ohne_plaene": "Kommunen ohne einzelne Pläne",
    "klasse.digital": "digitale Karte statt einzelner Pläne",
    "klasse.offen": "noch nicht erfasst oder nicht im Netz",
    "zugang.plaene_online": "Pläne je Schule im Netz",
    "zugang.einzeln": "nur einzelne Schulen",
    "zugang.karte": "digitale Karte oder Geodienst",
    "zugang.auf_anfrage": "nur auf Anfrage",
    "zugang.pruefen": "Hinweis gefunden, noch zu prüfen",
    "jahre.bis": "{von} bis {bis}",
    "jahre.aelter": "{jahr} und älter",

    "filter.zeitraum": "Erstellt",
    "filter.jahr_von": "Jahr von",
    "filter.jahr_bis": "Jahr bis",
    "filter.ohne_datum": "auch ohne Datum zeigen",
    "filter.zurueck": "Alle zeigen",
    "saeule.1": "{jahr}: 1 Plan",
    "saeule.n": "{jahr}: {n} Pläne",

    "quellen.titel": "Quellen & Hinweise",
    "quellen.klappen": "Quellen ein-/ausklappen",
    "quellen.plaene": "Die Karte verlinkt die Pläne nur. Die Rechte liegen bei den Kommunen.",
    "quellen.entfernen": "Link entfernen lassen",
    "quellen.sammlung": "Links, Namen und Jahre stehen unter der ODbL: Alle dürfen sie nutzen, mit der Nennung „Schulwegpläne, vizsim-lab“. Geänderte Fassungen behalten die Lizenz.",
    "quellen.lizenz": "Lizenztext",
    "quellen.lagen": "Lage der Schulen: © OpenStreetMap-Mitwirkende (ODbL), über den Namen zugeordnet. Lage der Kommunen: Wikidata (CC0) und OpenStreetMap.",
    "quellen.bkg": "Gemeinden und Einwohnerzahlen: © BKG (2026) dl-de/by-2-0, Daten verändert.",
    "quellen.bkg_liste": "Datenquellen",
    "quellen.karte": "Hintergrundkarte: © OpenStreetMap-Mitwirkende, OpenFreeMap. Relief: Mapterhorn.",
    "quellen.stand": "Stand der Sammlung: {datum}.",

    "zaehler.kommunen": "Kommunen",
    "zaehler.plaene": "Pläne",
    "beta.tip": "Im Aufbau: Weitere Kommunen kommen dazu, Angaben ohne Gewähr.",
    "export.label": "Pläne als CSV laden",
    "export.titel": "Gezeigte Pläne als CSV laden (ODbL)",
    "github.label": "Code auf GitHub",
    "github.titel": "Code und Daten auf GitHub",
    "melden.label": "Schulwegplan melden",
    "melden.titel": "Fehlenden Schulwegplan melden",

    "plaene.1": "1 Plan",
    "plaene.n": "{n} Pläne",
    "stand.ohne": "ohne Datum",
    "stand.schuljahr": "Schuljahr {von}/{bis}",
    "aus.plan": "steht im Plan",
    "aus.seite": "laut Webseite",
    "aus.dateiname": "steht im Dateinamen",
    "aus.schuljahr": "gilt für dieses Schuljahr",
    "aus.meldung": "laut Pressemeldung",
    "aus.datei": "von diesem Tag ist die PDF-Datei, der Plan kann älter sein",
    "aus.upload": "hochgeladen, der Plan kann älter sein",
    "aus.ohne": "Weder die Seite noch der Dateiname nennt ein Datum. Oft steht es klein im Plan.",
    "aus.datei_kurz": "Datei von",
    "aus.upload_kurz": "hochgeladen",

    "hover.kommune": "Klick: alle Pläne",
    "hover.schule": "Klick: Plan öffnen",
    "hover.stand": "Stand {stand}",

    "panel.kommune": "Schulwegpläne einer Kommune",
    "panel.schule": "Schulwegplan einer Schule",
    "kommune.eyebrow": "Kommune · {land}",
    "kommune.eyebrow_kreis": "Kreis · {land}",
    "kommune.eyebrow_verband": "Gemeindeverband · {land}",
    "kommune.zeile.karte": "digitale Karte",
    "kommune.umfang": "Pläne",
    "kommune.erfasst": "{n} einzeln erfasst",
    "kommune.erfasst_von": "{n} von {umfang} erfasst",
    "kommune.erfasst_mindestens": "{n} von mindestens {umfang} erfasst",
    "kommune.unerfasst": "{umfang}, noch nicht einzeln erfasst",
    "kommune.unerfasst_mindestens": "mindestens {umfang}, noch nicht einzeln erfasst",
    "kommune.unbekannt": "noch nicht einzeln erfasst",
    "kommune.stand": "Stand",
    "kommune.ohne_datum": "ohne Datum",
    "kommune.pflege": "Erneuerung",
    "kommune.zur_seite": "Seite der Quelle öffnen",
    "kommune.zeigen": "Schulen in der Karte zeigen",
    "kommune.liste": "Alle Pläne",
    "kommune.gefiltert": "Der Filter blendet {n} davon in der Karte aus.",
    "kommune.recherche": "Zuletzt angesehen am {datum}.",
    "kommune.melden": "Fehlt etwas? Melden",
    "plan.oeffnen": "Plan öffnen",
    "plan.zur_liste": "Zur Seite mit dem Plan",
    "plan.oeffnen_titel": "Plan öffnen: {name}",
    "plan.auch_fuer": "Der Plan gilt auch für: {schulen}.",
    "plan.ohne_lage": "Diese Schule ist noch nicht verortet und fehlt darum in der Karte.",
    "plan.alle": "Alle Pläne in {kommune}",
    "plan.melden": "Fehler melden",

    "einstellungen": "Karteneinstellungen",
    "einstellungen.hintergrund": "Hintergrundkarte",
    "einstellungen.luftbild": "Luftbild",
    "einstellungen.relief": "Relief",
    "einstellungen.relief_text": "Gelände aus Mapterhorn",
    "steuerung.plus": "Hineinzoomen",
    "steuerung.minus": "Herauszoomen",
    "steuerung.norden": "Nach Norden ausrichten",
    "steuerung.quellenangabe": "Quellenangabe ein-/ausklappen",
    "suche.platzhalter": "Schule, Ort oder Adresse suchen",
    "suche.label": "Schule oder Ort suchen",
    "suche.loeschen": "Suche löschen",
    "suche.keine": "Keine Treffer",
    "suche.unbekannt": "Unbenannt",
    "suche.plan": "{kommune}, Schulwegplan {stand}",
    "suche.kommune": "Schulwegpläne in dieser Kommune",

    "land.BB": "Brandenburg",
    "land.BE": "Berlin",
    "land.BW": "Baden-Württemberg",
    "land.BY": "Bayern",
    "land.HB": "Bremen",
    "land.HE": "Hessen",
    "land.HH": "Hamburg",
    "land.MV": "Mecklenburg-Vorpommern",
    "land.NI": "Niedersachsen",
    "land.NW": "Nordrhein-Westfalen",
    "land.RP": "Rheinland-Pfalz",
    "land.SH": "Schleswig-Holstein",
    "land.SL": "Saarland",
    "land.SN": "Sachsen",
    "land.ST": "Sachsen-Anhalt",
    "land.TH": "Thüringen",
  },
  en: {
    "dokument.titel": "School route maps in Germany – where they exist and how old they are",
    "dokument.beschreibung": "Safe route maps to school published by German towns, on one map: where they exist, when they were made and where to find them. Work in progress, not complete.",
    "karte": "Map",
    "schliessen": "Close",
    "sprache.wahl": "Choose language",
    "fehler.laden": "The map could not be loaded: {fehler}",

    "legende.untertitel": "Where they exist and how old they are",
    "legende.info": "Schulwegpläne show children the safest way to school. Collected from the websites of towns, districts and schools. It is not complete: no dot does not mean there is no plan. Many are only handed out on paper.",
    "legende.klappen": "Expand or collapse the legend",

    "farbe.titel": "What the colour shows",
    "farbe.gruppe": "Colour by",
    "farbe.alter": "Age of the maps",
    "farbe.zugang": "Access",
    "farbe.alter_hinweis": "Blue: three years old at most. Towns take the colour of their middle map; zoom in to see every school.",
    "farbe.alter_tip": "Counted in calendar years. Baden-Württemberg wants school route maps renewed every three years, most other states set no interval. Middle map means: half of the maps are this old or older. The more maps, the bigger the dot.",
    "farbe.zugang_hinweis": "How to get hold of the maps in each town.",
    "farbe.datei": "For {n} maps only the date of the file is known. They may be older.",
    "farbe.datei_1": "For one map only the date of the file is known. It may be older.",
    "klasse.anzahl.plaene": "School route maps shown",
    "klasse.anzahl.kommunen": "Towns shown",
    "klasse.ohne": "no date",
    "klasse.ohne_plaene": "Towns without single maps",
    "klasse.digital": "digital map instead of single maps",
    "klasse.offen": "not recorded yet or not online",
    "zugang.plaene_online": "one map per school online",
    "zugang.einzeln": "single schools only",
    "zugang.karte": "digital map or geodata service",
    "zugang.auf_anfrage": "on request only",
    "zugang.pruefen": "hint found, still to be checked",
    "jahre.bis": "{von} to {bis}",
    "jahre.aelter": "{jahr} and older",

    "filter.zeitraum": "Made in",
    "filter.jahr_von": "From year",
    "filter.jahr_bis": "To year",
    "filter.ohne_datum": "also show those without a date",
    "filter.zurueck": "Show all",
    "saeule.1": "{jahr}: 1 map",
    "saeule.n": "{jahr}: {n} maps",

    "quellen.titel": "Sources & notes",
    "quellen.klappen": "Expand or collapse the sources",
    "quellen.plaene": "This site only links to the school route maps. The rights belong to the towns.",
    "quellen.entfernen": "Request removal of a link",
    "quellen.sammlung": "Links, names and years are available under the ODbL: anyone may use them, crediting “Schulwegpläne, vizsim-lab”. Modified versions keep the licence.",
    "quellen.lizenz": "Licence text",
    "quellen.lagen": "School locations: © OpenStreetMap contributors (ODbL), matched by name. Town locations: Wikidata (CC0) and OpenStreetMap.",
    "quellen.bkg": "Municipalities and population: © BKG (2026) dl-de/by-2-0, data modified.",
    "quellen.bkg_liste": "Data sources",
    "quellen.karte": "Base map: © OpenStreetMap contributors, OpenFreeMap. Relief: Mapterhorn.",
    "quellen.stand": "Collection as of {datum}.",

    "zaehler.kommunen": "towns",
    "zaehler.plaene": "maps",
    "beta.tip": "Work in progress: more towns to come, no guarantee.",
    "export.label": "Download as CSV",
    "export.titel": "Download the school route maps shown as CSV (ODbL)",
    "github.label": "Code on GitHub",
    "github.titel": "Code and data on GitHub",
    "melden.label": "Suggest a school route map",
    "melden.titel": "Suggest a missing school route map",

    "plaene.1": "1 map",
    "plaene.n": "{n} maps",
    "stand.ohne": "no date",
    "stand.schuljahr": "School year {von}/{bis}",
    "aus.plan": "printed on the map",
    "aus.seite": "according to the website",
    "aus.dateiname": "from the file name",
    "aus.schuljahr": "valid for this school year",
    "aus.meldung": "according to a press report",
    "aus.datei": "date of the PDF file, the map may be older",
    "aus.upload": "uploaded then, the map may be older",
    "aus.ohne": "Neither the website nor the file name gives a date. It is often printed in small type on the map.",
    "aus.datei_kurz": "file from",
    "aus.upload_kurz": "uploaded",

    "hover.kommune": "Click: all maps",
    "hover.schule": "Click: open the map",
    "hover.stand": "As of {stand}",

    "panel.kommune": "School route maps of a town",
    "panel.schule": "School route map of a school",
    "kommune.eyebrow": "Town · {land}",
    "kommune.eyebrow_kreis": "District · {land}",
    "kommune.eyebrow_verband": "Group of municipalities · {land}",
    "kommune.zeile.karte": "digital map",
    "kommune.umfang": "Maps",
    "kommune.erfasst": "{n} recorded one by one",
    "kommune.erfasst_von": "{n} of {umfang} recorded",
    "kommune.erfasst_mindestens": "{n} of at least {umfang} recorded",
    "kommune.unerfasst": "{umfang}, not recorded one by one yet",
    "kommune.unerfasst_mindestens": "at least {umfang}, not recorded one by one yet",
    "kommune.unbekannt": "not recorded one by one yet",
    "kommune.stand": "As of",
    "kommune.ohne_datum": "without a date",
    "kommune.pflege": "Renewal",
    "kommune.zur_seite": "Open the source page",
    "kommune.zeigen": "Show the schools on the map",
    "kommune.liste": "All maps",
    "kommune.gefiltert": "The filter hides {n} of them.",
    "kommune.recherche": "Last looked at on {datum}.",
    "kommune.melden": "Something missing? Tell us",
    "plan.oeffnen": "Open the map",
    "plan.zur_liste": "Go to the page with the map",
    "plan.oeffnen_titel": "Open the map: {name}",
    "plan.auch_fuer": "This map also covers: {schulen}.",
    "plan.ohne_lage": "This school has no location yet and is therefore missing here.",
    "plan.alle": "All maps in {kommune}",
    "plan.melden": "Report an error",

    "einstellungen": "Map settings",
    "einstellungen.hintergrund": "Base map",
    "einstellungen.luftbild": "Aerial photo",
    "einstellungen.relief": "Relief",
    "einstellungen.relief_text": "Terrain from Mapterhorn",
    "steuerung.plus": "Zoom in",
    "steuerung.minus": "Zoom out",
    "steuerung.norden": "Turn north up",
    "steuerung.quellenangabe": "Expand or collapse the attribution",
    "suche.platzhalter": "Search school, town or address",
    "suche.label": "Search school or town",
    "suche.loeschen": "Clear search",
    "suche.keine": "No results",
    "suche.unbekannt": "Unnamed",
    "suche.plan": "{kommune}, school route map {stand}",
    "suche.kommune": "School route maps in this town",

    "land.BB": "Brandenburg",
    "land.BE": "Berlin",
    "land.BW": "Baden-Württemberg",
    "land.BY": "Bavaria",
    "land.HB": "Bremen",
    "land.HE": "Hesse",
    "land.HH": "Hamburg",
    "land.MV": "Mecklenburg-Western Pomerania",
    "land.NI": "Lower Saxony",
    "land.NW": "North Rhine-Westphalia",
    "land.RP": "Rhineland-Palatinate",
    "land.SH": "Schleswig-Holstein",
    "land.SL": "Saarland",
    "land.SN": "Saxony",
    "land.ST": "Saxony-Anhalt",
    "land.TH": "Thuringia",
  },
};

/** Text zum Schlüssel; {name} wird aus `werte` ersetzt. Fehlt er, gilt Deutsch, dann der Schlüssel. */
export function t(schluessel, werte = {}, s = aktuell) {
  const vorlage = TEXTE[s]?.[schluessel] ?? TEXTE.de[schluessel] ?? schluessel;
  return vorlage.replace(/\{(\w+)\}/g, (m, name) => (name in werte ? String(werte[name]) : m));
}

const formate = new Map();
export function zahl(v, s = aktuell) {
  if (!formate.has(s)) formate.set(s, new Intl.NumberFormat(GEBIETE[s]));
  return formate.get(s).format(v);
}

const MONATE = {
  de: ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"],
  en: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
};

/** "2026-12-29" -> "29.12.2026" bzw. "29 December 2026". */
export function datum(iso, s = aktuell) {
  const [j, m, tag] = iso.split("-");
  return s === "de" ? `${tag}.${m}.${j}` : `${Number(tag)} ${MONATE.en[Number(m) - 1]} ${j}`;
}

/** "2025-09" -> "September 2025". */
export const monatJahr = (iso, s = aktuell) => `${MONATE[s][Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;

/** "2025-09" -> "09/2025" bzw. "Sep 2025". */
export const monatKurz = (iso, s = aktuell) =>
  (s === "de" ? `${iso.slice(5, 7)}/${iso.slice(0, 4)}` : `${MONATE.en[Number(iso.slice(5, 7)) - 1].slice(0, 3)} ${iso.slice(0, 4)}`);
