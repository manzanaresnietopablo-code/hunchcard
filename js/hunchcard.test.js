import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { belief, decide, evidenceId, merge, observe, trust } from './hunchcard.js';

const vectors = JSON.parse(readFileSync(new URL('../tests/vectors.json', import.meta.url)));
test('same results as Python', async () => {
  for (const v of vectors) {
    if (v.evidence_id) assert.equal(await evidenceId(...v.evidence_id), v.result);
    else {
      const claim = v.observe && { ...v.observe, evidence: [] };
      if (claim) for (const e of v.observe.evidence) observe(claim, e);
      const got = belief(claim ?? merge(...v.merge), trust(v));
      assert.deepEqual(Object.keys(got).sort(), Object.keys(v.result).sort());
      for (const h in got) assert.ok(Math.abs(got[h] - v.result[h]) < 1e-9);
    }
  }
});
test('feelings fade and needs do not', () => {
  for (const [topic, first] of [['emotion', 0.1 ** 0.3], ['need', 0.1]]) {
    const c = { topic, prior: { x: 0.5, y: 0.5 }, evidence: [] };
    observe(c, { id: '1', by: 'a', likelihood: { x: 1, y: 0.1 } });
    observe(c, { id: '2', by: 'a', likelihood: { x: 0.5, y: 0.5 } }, { change: 0 });
    observe(c, { id: '2', by: 'b', likelihood: { x: 0.5, y: 0.5 } });
    observe(c, { id: '1', by: 'a', likelihood: { x: 1, y: 0.1 } });
    assert.equal(c.evidence.length, 3);
    assert.ok(Math.abs(c.evidence[0].likelihood.y - first) < 1e-12);
  }
});
test('decide', () => {
  assert.equal(decide(0.87).action, 'act');
  assert.equal(decide(0.87, { harm: 5 }).action, 'ask');
  assert.equal(decide(1, { irreversible: true }).action, 'get_permission');
});
