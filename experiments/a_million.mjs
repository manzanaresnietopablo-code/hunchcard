// More than a million invented situations, to look for mistakes in the conversation rules: node experiments/a_million.mjs [thousands] [other version of js/]
//
// Each one draws a different person and a different reader. People need nothing, one, two or three things, talk vaguely, go off
// the subject, answer or ignore questions, change their mind, ask for things in plain words, and complain or keep quiet when the
// agent is wrong. Readers go from almost perfect to very bad, and from too sure to too shy. It measures the rules, not people:
// everything here is invented, so the figures only serve to compare versions and to find what breaks.
import { Talk } from '../js/talk.js';
import { Experience } from '../js/experience.js';

const thousands = +(process.argv[2] ?? 1000), Before = process.argv[3] ? (await import(new URL(process.argv[3].replace(/\/?$/, '/'), 'file:///') + 'talk.js')).Talk : null;
let seed = 1; const R = () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const int = (a, b) => a + Math.floor(R() * (b - a + 1)), any = l => l[Math.floor(R() * l.length)], chance = p => R() < p;

/** A person and a reader. */
function world() {
  const needs = Array.from({ length: int(2, 12) }, (_, i) => 'n' + i), goals = [];
  for (let i = chance(.05) ? 0 : chance(.65) ? 1 : chance(.7) ? 2 : 3; i > 0 && goals.length < needs.length; i--) goals.push(any(needs.filter(k => !goals.includes(k))));
  return { needs, goals, vague: R() * .6, plain: any([0, 0, .2, .5, 1]), ignores: any([0, 0, .1, .4]), quiet: any([0, 0, .3, 1]), mind: chance(.1) && goals.length === 1 && needs.length > 2,
    good: any([.55, .7, .8, .9, .97]), spread: any([.02, .1, .3, .6]), slips: any([0, .02, .05, .15]), mode: any(['one by one', 'one by one', 'mixed']) };
}
/** What the reader gives for a message about `about`, or about nothing. */
function rate(w, about) {
  const seen = about && (chance(w.good) ? about : any(w.needs));
  return Object.fromEntries(w.needs.map(k => [k, about ? (k === seen ? 1 : Math.min(1, Math.max(.01, w.spread * 2 * R()))) : .5]));
}

function run(w, ai, broken) {
  let goals = [...w.goals], left = new Set(goals), old = [], out, asked = [], told = [], questions = 0, wrong = 0, deaf = 0, repeated = 0, same = 0, before = '';
  const later = []; let end = 'tired', patience = goals.length ? 10 + 3 * goals.length : 4;
  for (let turn = 0; turn < patience; turn++) {
    let r = { parts: [], yes: [], no: [], kind: '', clear: [] }, plain = null;
    if (w.mind && turn === 2) { const k = any(w.needs.filter(x => !goals.includes(x))); old = goals; goals = [k]; left = new Set(goals); }
    const bad = told.filter(k => !goals.includes(k) && !old.includes(k)), now = w.mode === 'mixed' ? any([...left]) : [...left][0];
    if (bad.length && !chance(w.quiet)) { r.no = bad; if (chance(.4) && now) r.parts = [rate(w, now)]; }
    else if (asked.length && !chance(w.ignores)) { r.yes = asked.filter(k => left.has(k)); r.no = asked.filter(k => !goals.includes(k)); if (chance(w.slips)) [r.yes, r.no] = [r.no, r.yes]; if (!r.yes.length && now && chance(.3)) r.parts = [rate(w, now)]; }
    else if (!now) { if (chance(.5)) r.kind = any(['thanks', 'bye']); else r.parts = [rate(w, chance(.5) && goals.length ? any(goals) : null)]; }
    else if (chance(w.plain) && turn) { plain = now; const p = rate(w, now), hit = chance(1 - (1 - w.good) / 4) ? now : any(w.needs); p[hit] = 1; r.parts = [p]; r.clear = [hit]; if (hit !== now) plain = null; }
    else r.parts = [rate(w, chance(w.vague) ? null : now)];
    if (r.parts.length && left.size > 1 && chance(.15)) r.parts.push(rate(w, any([...left])));
    const attended = [...ai.done]; out = ai.hear(r);
    const ask = out.ask, act = out.act;
    // rules that must never break
    if (!(act.length || ask.length || out.undo.length || out.again || out.say)) broken('silent');
    if (ask.length > 2 || new Set(ask).size < ask.length) broken('strange question');
    if (ask.some(k => ai.done.includes(k))) { repeated++; broken('asks about something already attended'); }
    if (plain && !ai.done.includes(plain) && !ask.includes(plain) && out.say !== 'person') { deaf++; broken('ignores what was asked for in plain words'); }
    same = ask.length && !act.length && [...ask].sort().join() === before ? same + 1 : 0; before = act.length ? '' : [...ask].sort().join();
    if (same > 2) broken('repeats the same question');
    if (act.some(k => attended.includes(k))) broken('attends the same thing twice');
    questions += +!!ask.length; wrong += act.filter(k => !goals.includes(k) && !old.includes(k)).length;
    for (const k of act) left.delete(k); for (const k of out.undo) if (goals.includes(k)) left.add(k);
    asked = ask; told = act;
    if (out.say === 'person') { end = 'person'; break; }
    if (!left.size && !ask.length && later.push(0) > 1) break;
  }
  return { solved: +(end !== 'person' && !left.size), person: +(end === 'person'), wrong, questions, points: +(end !== 'person' && !left.size) - 3 * wrong - .3 * questions };
}

const ways = { ...(Before && { '0.7': w => new Before(w.needs) }), 'this version': w => new Talk(w.needs), 'with experience': (w, e) => new Talk(w.needs, { experience: e }) };
const total = {}, faults = {}, groups = {}, KEYS = ['solved', 'person', 'wrong', 'questions', 'points'], many = 50;
const add = (o, k, r) => { const t = o[k] ??= Object.fromEntries(['n', ...KEYS].map(x => [x, 0])); t.n++; for (const x of KEYS) t[x] += r[x]; };
const start = Date.now();
for (let i = 0; i < thousands * 1000 / many; i++) {
  // fifty people for each reader, so that experience has something to learn from
  const same = world(), e = new Experience(), people = Array.from({ length: many }, () => ({ ...world(), needs: same.needs, good: same.good, spread: same.spread, slips: same.slips }));
  for (const w of people) w.goals = w.goals.map(k => +k.slice(1) % w.needs.length).filter((x, j, a) => a.indexOf(x) === j).map(x => 'n' + x), w.mind &&= w.goals.length === 1 && w.needs.length > 2;
  const from = seed;
  for (const [name, make] of Object.entries(ways)) {
    seed = from;
    for (const [j, w] of people.entries()) {
      seed = from + 7919 * (j + 1);
      const r = run(w, make(w, e), f => { const x = faults[f] ??= {}; x[name] = (x[name] ?? 0) + 1; });
      add(total, name, r);
      for (const [g, v] of [['reader right', w.good], ['sure of itself', w.spread], ['needs', w.goals.length], ['keeps quiet when it is wrong', w.quiet], ['ignores questions', w.ignores], ['changes their mind', w.mind], ['speaks plainly', w.plain]]) add(groups[`${g}: ${v}`] ??= {}, name, r);
    }
  }
}
const n = Object.values(total)[0].n, row = t => `${(100 * t.solved / t.n).toFixed(1).padStart(8)}%${(100 * t.person / t.n).toFixed(1).padStart(9)}%${(100 * t.wrong / t.n).toFixed(1).padStart(15)}${(t.questions / t.n).toFixed(2).padStart(11)}${(t.points / t.n).toFixed(3).padStart(9)}`;
console.log(`${n.toLocaleString('en')} situations, ${Object.keys(ways).length} ways, ${Math.round((Date.now() - start) / 1000)} s\n${' '.repeat(18)}   solved   person  wrong per 100  questions   points`);
for (const [k, t] of Object.entries(total)) console.log(k.padEnd(18) + row(t));
console.log('\nBroken rules (times)'); for (const [f, x] of Object.entries(faults)) console.log(' ', f, JSON.stringify(x)); if (!Object.keys(faults).length) console.log('  none');
console.log('\nPoints by kind of situation'); for (const k of Object.keys(groups).sort()) console.log(' ', k.padEnd(38), Object.entries(groups[k]).map(([w, t]) => `${w} ${(t.points / t.n).toFixed(2)}`).join('   '));
