import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { Alone, CASES, converse } from './exam.js';
import { text } from './export.mjs';
import { ModelReader, NEEDS, SmallReader } from './reader.js';
import { Talk } from './talk.js';

const small = new SmallReader(JSON.parse(readFileSync(new URL('./model.json', import.meta.url)))), K = small.needs;

test('the exam, with six ways of answering', async () => {
  for (let way = 0; way < 6; way++) for (const [i, [, c]] of CASES.entries()) {
    const r = await converse(c, new Talk(K), (s, last) => small.read(s, last), i + way);
    assert.equal(r.result, 'solved', c.says[0]);
    assert.equal(r.wrong, 0, c.says[0]);
  }
});

const like = k => Object.fromEntries(K.map(n => [n, k == null ? .5 : [].concat(k).includes(n) ? 1 : .05]));
const say = (t, k, more = {}) => t.hear({ parts: k === undefined ? [] : [{ like: like(k) }], ...more });

test('"both" means both', () => {
  const t = new Talk(K), out = say(t, ['change', 'refund', 'cancel']);
  assert.equal(out.ask.length, 2); // never three: "both" would be a riddle
  assert.deepEqual(say(t, undefined, { yes: out.ask }).act, out.ask);
});
test('"neither" is remembered, and "that is not it" takes it back', () => {
  const t = new Talk(K);
  say(t, ['change', 'refund']);
  const { ask } = say(t, undefined, { no: ['change', 'refund'] });
  assert.ok(!ask?.includes('change') && !ask?.includes('refund'));
  say(t, 'invoice'); say(t, 'invoice'); say(t, 'invoice');
  assert.deepEqual(t.done, ['invoice']);
  t.last = { told: ['invoice'] };
  assert.deepEqual(say(t, undefined, { no: ['invoice'] }).undo, ['invoice']);
  assert.deepEqual(t.done, []);
});
test('a yes to something nobody asked does not count', () => {
  const t = new Talk(K);
  assert.deepEqual(say(t, null, { yes: ['payment'] }).act, []);
});
test('it calls a person instead of asking for ever', () => {
  const t = new Talk(K); let out;
  for (let i = 0; i < 6 && out?.say !== 'person'; i++) out = say(t, null);
  assert.equal(out.say, 'person');
});

test('with a reader that slips, it never goes silent or repeats itself without end', async () => {
  let seed = 7; const R = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648, any = () => K[Math.floor(R() * K.length)];
  for (let n = 0; n < 3000; n++) {
    const goals = [...new Set(Array.from({ length: 1 + Math.floor(R() * 3) }, any))], more = Object.fromEntries(goals.map(k => [k, ['#' + k, '#' + k]]));
    const read = (s, last) => {
      const real = s.match(/#(\w+)/)?.[1], r = real ? { parts: [{ like: like(R() < .25 ? any() : real) }], yes: [], no: [], kind: '' } : small.read(s, last);
      if (R() < .1) r.yes = [any()];
      if (R() < .1) r.no = [any()];
      return r;
    };
    const { log } = await converse({ goals, says: ['#' + goals[0]], more }, new Talk(K), read, n);
    let before = '', times = 0;
    for (const { out } of log) {
      assert.ok(out.act.length || out.undo.length || out.again || out.ask || out.say);
      const now = out.ask && !out.act.length ? [...out.ask].sort().join() : '';
      times = now && now === before ? times + 1 : 0; before = now;
      assert.ok(times < 4);
    }
  }
});

test('nothing that a model writes is trusted', async () => {
  const good = { parts: [{ need: like('refund'), clue: ['broken', 'invented'] }], yes: ['nothing'], no: 'x', mood: { calm: 9, upset: -1, worried: .5, happy: .5 }, kind: 'script', lead: 7 };
  const r = await new ModelReader(async () => good).read('it is broken');
  assert.deepEqual([r.clue, r.yes, r.no, r.kind, r.lead, r.mood.calm, r.mood.upset], [['broken'], [], [], '', '', 1, .01]);
  for (const bad of [null, {}, { parts: [] }, { parts: [{ need: { refund: 'a lot' } }] }]) await assert.rejects(new ModelReader(async () => bad).read('hi'));
  assert.deepEqual(Object.keys(NEEDS).sort(), [...K].sort());
});

test('the command `hunchcard exam` has the same customers', () => {
  assert.equal(readFileSync(new URL('../src/hunchcard/exam.json', import.meta.url), 'utf8'), text, 'run: node demo/export.mjs');
});
test('a model alone can take the exam too', async () => {
  const c = { goals: ['invoice'], says: ['the bill'], more: { invoice: ['the bill'] }, en: 1 }, replies = [{ act: ['script'], ask: ['refund', 'invoice'] }, { act: ['invoice', 'invoice'], say: 'hi' }];
  const r = await converse(c, new Alone(NEEDS, async p => { assert.ok(p.includes('the bill') && !p.includes('{needs}')); return replies.shift(); }));
  assert.deepEqual([r.result, r.questions, r.wrong, r.turns], ['solved', 1, 0, 2]);
});
test('every place has names for its needs, and packs.json is up to date', async () => {
  const { packs } = await import('./export.mjs'), { NAMES, PLACES } = await import('./situations.js'), all = JSON.parse(packs);
  assert.equal(readFileSync(new URL('./packs.json', import.meta.url), 'utf8'), packs, 'run: node demo/export.mjs');
  for (const l of ['es', 'en']) {
    assert.deepEqual(Object.keys(PLACES[l]), Object.keys(all));
    for (const [k, v] of Object.entries(NAMES[l])) assert.deepEqual(Object.keys(v), Object.keys(all[k].needs));
  }
  assert.deepEqual(all.shop.needs, NEEDS);
});
