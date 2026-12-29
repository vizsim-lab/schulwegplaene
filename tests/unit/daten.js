// Kleine Kartendaten für die Unit-Tests, im Aufbau von index.json: vier Kommunen, sechs Pläne.
export const JETZT = 2026;
export const INDEX = {
  version: 2,
  stand: "2026-12-29",
  kommunen: {
    felder: ["code", "ags", "name", "land", "lon", "lat", "zugang", "umfang", "mindestens", "pflege", "liste", "hinweis", "recherche", "einwohner"],
    werte: [
      ["nordstadt", "03101000", "Nordstadt", "NI", 10, 52, "plaene_online", 4, 0, null, "https://nord.example/", "Hinweis", "2026-12-29", 60000],
      ["suedkreis", "09184", "Südkreis", "BY", 11, 48, "plaene_online", 9, 1, "jährlich", "https://sued.example/", "Hinweis", "2026-12-29", 200000],
      ["kartenstadt", "05111000", "Kartenstadt", "NW", 7, 51, "geodaten", null, 0, null, "https://karte.example/", "Hinweis", "2026-12-29", 300000],
      ["fragdorf", "14612000", "Fragdorf", "SN", 13, 51, "auf_anfrage", null, 0, null, null, "Hinweis", "2026-12-29", null],
    ],
  },
  plaene: {
    felder: ["kommune", "id", "schulen", "zusatz", "adresse", "stand", "stand_aus", "link", "direkt"],
    werte: [
      [0, "nordstadt:grundschule-ahorn", ["Grundschule Ahorn"], null, null, "2026", "seite", "https://nord.example/a.pdf", 1],
      [0, "nordstadt:grundschule-ahorn-ausschnitt", ["Grundschule Ahorn"], "Ausschnitt", null, "2024-07", "upload", "https://nord.example/a2.pdf", 1],
      [0, "nordstadt:kaethe-kollwitz-schule", ["Käthe-Kollwitz-Schule", "Grundschule Mitte"], null, "Hauptstr. 1", "2011-05-11", "dateiname", "https://nord.example/k.pdf", 1],
      [0, "nordstadt:westschule", ["Westschule"], null, null, null, null, "https://nord.example/", 0],
      [1, "suedkreis:grundschule-aying", ["Grundschule Aying"], null, "Aying, Schulweg 1", "2025", "schuljahr", "https://sued.example/y.pdf", 1],
      [1, "suedkreis:grundschule-haar", ["Grundschule Haar"], null, null, "2021", "plan", "https://sued.example/h.pdf", 1],
    ],
  },
  orte: {
    felder: ["kommune", "name", "lon", "lat", "plaene"],
    werte: [
      [0, "Grundschule Ahorn", 10.01, 52.01, [0, 1]],
      [0, "Käthe-Kollwitz-Schule", 10.02, 52.02, [2]],
      [0, "Grundschule Mitte", 10.03, 52.03, [2]],
      [1, "Grundschule Aying", 11.1, 48.1, [4]],
    ],
  },
};
