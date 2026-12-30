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

// Abdeckung dazu: Nordstadt ist Kreis und Gemeinde zugleich, der Südkreis hat drei Gemeinden. Der Plan
// für Aying steht beim Landkreis.
export const ABDECKUNG = {
  version: 1,
  stufen: ["plan", "nichts", "unklar", "ohne_schule"],
  gemeinden: {
    felder: ["ags", "name", "stufe", "gesucht", "schulen", "grundschulen", "mit_plan", "webseite", "kommune"],
    werte: [
      ["03101000", "Nordstadt", 0, "2026-12-29", 8, 4, 3, null, "nordstadt"],
      ["09184001", "Aying", 0, "2026-12-28", 1, 1, 1, null, "suedkreis"],
      ["09184002", "Leerdorf", 1, "2026-12-28", 3, 2, 0, "https://leerdorf.example/", null],
      ["09184003", "Zudorf", 2, "2026-12-28", 1, 1, 0, "https://zudorf.example/", null],
    ],
  },
  kreise: {
    felder: ["ags", "name", "land", "mit_schule", "mit_plaenen", "grundschulen", "mit_plan", "kommune"],
    werte: [
      ["03101", "Nordstadt", "NI", 1, 1, 4, 3, null],
      ["09184", "Südkreis", "BY", 3, 1, 4, 1, "suedkreis"],
    ],
  },
};
// Flächen als TopoJSON, Schritte von einem Zehntelgrad: ein Quadrat und drei Rechtecke nebeneinander
export const FLAECHEN = {type: "Topology", transform: {scale: [0.1, 0.1], translate: [0, 0]},
  objects: {gemeinden: {type: "GeometryCollection", geometries: [{type: "MultiPolygon", id: "03101000", arcs: [[[0]]]}, {type: "MultiPolygon", id: "09184001", arcs: [[[1, 2]]]}, {type: "MultiPolygon", id: "09184002", arcs: [[[3, 4, 5, -3]]]}, {type: "MultiPolygon", id: "09184003", arcs: [[[6, -5]]]}]},
    kreise: {type: "GeometryCollection", geometries: [{type: "MultiPolygon", id: "03101", arcs: [[[0]]]}, {type: "MultiPolygon", id: "09184", arcs: [[[1, 3, 6, 5]]]}]}},
  arcs: [[[98, 518], [4, 0], [0, 4], [-4, 0], [0, -4]], [[110, 482], [-2, 0], [0, -4], [2, 0]], [[110, 478], [0, 4]], [[110, 478], [2, 0]], [[112, 478], [0, 4]], [[112, 482], [-2, 0]], [[112, 478], [2, 0], [0, 4], [-2, 0]]]};
