import { test } from "node:test";
import assert from "node:assert/strict";
import { HOEHE, jahresSaeulen } from "../../js/ui/diagramme.js";

test("Säulen: eine je Jahr mit Plänen, über ihrem Reglerwert, außerhalb der Auswahl blass", () => {
  const html = jahresSaeulen([[2020, 1], [2021, 0], [2022, 100]], [2021, 2022], 2022);
  const s = html.match(/<span[^>]*>/g);
  assert.equal(s.length, 2);
  assert.match(s[0], /--x:0\.0000;height:2px/); // ein einzelner Plan bleibt sichtbar
  assert.match(s[0], /is-aus/);
  assert.match(s[0], /title="2020: 1 Plan"/);
  assert.match(s[1], new RegExp(`--x:1\\.0000;height:${HOEHE}px`));
  assert.doesNotMatch(s[1], /is-aus/);
  assert.match(s[1], /title="2022: 100 Pläne"/);
});
