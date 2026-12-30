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

test('a whole conversation, the same as in Python', async () => {
  const { Talk } = await import('./talk.js'), { Experience } = await import('./experience.js'), all = new Experience(), other = new Experience('x'), { turnPrompt } = await import('./reader.js');
  const v = JSON.parse(readFileSync(new URL('../tests/talk_vectors.json', import.meta.url)));
  for (const { needs, bar, usual, shared, to_person: toPerson, urgent, turns } of v.talks) {
    const t = new Talk(needs, { atLeast: bar, usual, experience: shared ? all : null, toPerson, urgent, experts: { expert: other } });
    for (const { reading, by, doubt, step, done, rank } of turns) {
      assert.equal(t.doubts(reading), doubt);
      const got = Object.fromEntries(Object.entries(t.hear(reading, by)).filter(([, x]) => x && x.length !== 0));
      assert.deepEqual(got, step);
      assert.deepEqual(t.done, done);
      assert.equal(t.rank()[0][0], rank[0]); assert.ok(Math.abs(t.rank()[0][1] - rank[1]) < 1e-9);
    }
  }
  assert.deepEqual(JSON.parse(JSON.stringify(other)).seen, v.expert.seen);
  const { w, ...kept } = v.experience;
  const { others, ...own } = kept, mine = JSON.parse(JSON.stringify(all));
  assert.deepEqual(mine.seen, own.seen);
  const again = new Experience(kept);
  assert.deepEqual(JSON.parse(JSON.stringify(again.merge(new Experience(kept)))), kept);
  all.by = kept.by; for (const [by, x] of Object.entries(others)) all.merge(new Experience({ by, ...x }));
  for (const e of [all, again]) w.forEach((g, i) => g.forEach((x, j) => assert.ok(Math.abs(e.w[i][j] - x) < 1e-6)));
  assert.throws(() => new Experience({ by: 'x', seen: [[1, 0, 5, 2]] }));
  for (const p of v.prompt) assert.equal(turnPrompt(p.message, p.needs, p.last, p.before), p.result);
});

test('the dear model only reads when the cheap one is not enough', async () => {
  const { Listener } = await import('./reader.js'), needs = { a: 'one', b: 'two', c: 'three' }, say = (parts, clear = []) => async () => ({ parts: [parts], clear });
  let dear = 0; const { Experience } = await import('./experience.js'), exp = new Experience('cheap');
  for (let i = 0; i < 60; i++) exp.note(.95, true, 3);
  const listen = cheap => new Listener(needs, cheap, { audit: 0, experience: exp, expert: async () => { dear++; return { parts: [{ a: 1, b: .02, c: .02 }], clear: ['a'] }; } });
  assert.deepEqual((await listen(say({ a: .02, b: 1, c: .02 }, ['b'])).hear('x')).act, ['b']);
  assert.equal(dear, 0);
  const l = listen(say({ a: .9, b: 1, c: .2 }));
  assert.deepEqual((await l.hear('x')).act, ['a']);
  assert.equal(exp.size, 61); // and the cheap one learns from it
  assert.deepEqual([dear, l.consulted, l.talk.closed[0].stated_by], [1, 1, 'expert']);
});
