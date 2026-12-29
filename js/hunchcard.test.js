import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { belief, decide, evidenceId, merge, trust } from './hunchcard.js';

const vectors = JSON.parse(readFileSync(new URL('../tests/vectors.json', import.meta.url)));
test('same results as Python', async () => {
  for (const v of vectors) {
    if (v.evidence_id) assert.equal(await evidenceId(...v.evidence_id), v.result);
    else {
      const got = belief(merge(...v.merge), trust(v));
      assert.deepEqual(Object.keys(got).sort(), Object.keys(v.result).sort());
      for (const h in got) assert.ok(Math.abs(got[h] - v.result[h]) < 1e-9);
    }
  }
});
test('decide', () => {
  assert.equal(decide(0.87).action, 'act');
  assert.equal(decide(0.87, { harm: 5 }).action, 'ask');
  assert.equal(decide(1, { irreversible: true }).action, 'get_permission');
});
