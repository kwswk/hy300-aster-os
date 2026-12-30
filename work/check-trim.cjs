'use strict';
// Exercise the real inline script without a browser, saved pairing or network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const file = path.join(__dirname, '../outputs/Aster/assets/direct.html');
const script = fs.readFileSync(file, 'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const element = () => ({getContext: () => ({}), addEventListener() {}});
const ctx = {
  document: {getElementById: element, querySelector: element, querySelectorAll: () => [], addEventListener() {}},
  window: {addEventListener() {}}, setInterval() {}
};
const trim = vm.runInNewContext(script + '\ntrimPlan', ctx, {filename: file});
const base = Object.freeze([8, 114, 63, 127, 3, 152, 9, 57]);
let cases = 0;
function check(v, edge, step, expected) {
  const before = v.slice();
  if (expected) assert.deepEqual(Array.from(trim(v, edge, step)), expected);
  else assert.throws(() => trim(v, edge, step));
  assert.deepEqual(v, before);
  ++cases;
}
for (const [edge, pair] of Object.entries({top:[0,2], bottom:[4,6], left:[1,7], right:[3,5]})) {
  for (const step of [2, 6]) {
    for (const limited of pair) {
      for (const room of [0, 1, 2, 5, 6, 165]) {
        const v = base.slice();
        v[limited] = 165 - room;
        const target = v.map((x,i) => pair.includes(i) ? x + Math.min(step, room) : x);
        check(v, edge, step, room ? target : null);
      }
    }
  }
}
check([8,114,63,165,3,152,9,57], 'top', 6, [14,114,69,165,3,152,9,57]);
for (const edge of ['diagonal', 'constructor', '__proto__']) check(base, edge, 2);
for (const step of [0, -2, 1.5, 7, NaN, Infinity]) check(base, 'left', step);
for (const v of [[], base.slice(1), [...base, 0], ...[-1, 166, 0.5, NaN, '1'].map(x => [x, ...base.slice(1)])])
  check(v, 'top', 2);
console.log(`Passed ${cases} offline trim checks across all edges, limits and invalid requests.`);
