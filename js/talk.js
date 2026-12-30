// What to do after each message of a person: act, ask, listen or call someone. The same as src/hunchcard/talk.py.
import { belief, decide, observe, trust } from './hunchcard.js';

const DAY = 864e5, STAY = .85, rank = b => Object.entries(b).sort((x, y) => y[1] - x[1]), top = like => rank(like)[0][0];
const flat = like => { const v = Object.values(like); return Math.min(...v) > .35 * Math.max(...v); };

export class Talk {
  /** needs: names of what the person may need. trust: how much to believe whoever reads the messages, as `by`. usual: how often people need each thing, if you know it. */
  constructor(needs, { by = 'agent', channel = '', trust: t = trust({ known: [by] }), usual, harm = 3, atLeast } = {}) {
    this.needs = [...new Set(needs)];
    if (this.needs.length < 2) throw new Error('a conversation needs at least two things that the person may need');
    Object.assign(this, { by, channel, trust: t, bar: atLeast ?? decide(1, { harm }).needed, waiting: [], closed: [], done: [], last: {}, tries: 0, blanks: 0, n: 0 });
    const w = this.needs.map(k => usual ? usual[k] : 1), sum = w.reduce((a, b) => a + b, 0);
    if (!w.every(v => v > 0 && Number.isFinite(v))) throw new Error('`usual` must give every need a number above 0');
    this.usual = Object.fromEntries(this.needs.map((k, i) => [k, w[i] / sum]));
    this.claim = this.fresh();
  }
  fresh(k) {
    const rest = 1 - (this.usual[k] ?? 0), prior = Object.fromEntries(Object.entries(this.usual).map(([x, v]) => [x, k == null ? v : x === k ? STAY : (1 - STAY) * v / rest]));
    return { topic: 'need', prior, evidence: [], stated: null, stated_at: null, stated_by: null, expires: new Date(Date.now() + DAY).toISOString() };
  }
  rank(claim = this.claim) { return rank(belief(claim, this.trust)); }
  add(claim, id, likelihood, note = '-') { observe(claim, { id, by: this.by, note, likelihood, lang: 'und' }); }

  /**
   * reading: { parts, yes, no, kind }. parts: for each different thing in the message, how expected it is under each need (0.01 to 1).
   * yes, no: the needs that the person confirms or rejects when they answer the last question. kind: '', 'thanks' or 'bye'.
   * Returns { act, ask, undo, again, say }: needs to attend now, one or two to offer, mistakes to take back, more about one
   * already attended, and 'more', 'reword', 'person', 'thanks', 'bye', 'ok' or ''.
   */
  hear({ parts = [], yes = [], no = [], kind = '' }) {
    for (const p of parts) if (Object.keys(p).length !== this.needs.length || this.needs.some(k => !(p[k] >= .01 && p[k] <= 1))) throw new Error('each part must rate every need from 0.01 to 1, and nothing else');
    const n = ++this.n, id = this.channel ? `${this.channel}:${n}` : `m${n}`, out = { act: [], ask: [], undo: [], again: null, say: '' }, { asked = [], told = [] } = this.last;
    // a yes or a no only counts for what was asked or said: a careless reader must not put words in anyone's mouth
    const said = new Set([...asked, ...told]);
    no = [...new Set(no)].filter(k => said.has(k)); yes = [...new Set(yes)].filter(k => said.has(k) && !no.includes(k));

    // the person's word goes first
    for (const k of no) if (told.includes(k) && this.done.includes(k)) {
      this.done = this.done.filter(x => x !== k); out.undo.push(k);
      const old = this.closed.filter(c => this.rank(c)[0][0] === k);
      this.closed = this.closed.filter(c => !old.includes(c));
      this.claim = old.length && old.at(-1).stated === null ? old.at(-1) : this.fresh(); // the rest of what it knew still counts
    }
    if (no.length) this.add(this.claim, id + '-no', Object.fromEntries(this.needs.map(k => [k, no.includes(k) ? .01 : 1])), 'the person said no');
    const settle = k => { if (this.done.includes(k)) out.again ??= k; else { this.done.push(k); out.act.push(k); } };
    for (const k of yes) {
      Object.assign(this.claim, { stated: k, stated_at: new Date().toISOString(), stated_by: this.by });
      settle(k); this.closed.push(this.claim); this.claim = this.fresh(k);
    }

    // then, what the message suggests. What only repeats the answer adds nothing
    const news = parts.filter(p => !flat(p) && !yes.includes(top(p)));
    if (news.length) {
      const best = this.claim.evidence.length ? this.rank()[0][0] : null, i = Math.max(0, news.findIndex(p => top(p) === best));
      this.add(this.claim, id, news[i]);
      news.forEach((p, j) => { if (j !== i) { const c = this.fresh(); this.waiting.push(c); this.add(c, id, p); } });
    }
    const pending = [];
    for (const c of [this.claim, ...this.waiting]) {
      const [k, p] = this.rank(c)[0];
      if (p >= this.bar - 1e-9) {
        if (!c.evidence.length || (c === this.claim && !news.length)) continue;
        const first = !this.done.includes(k);
        settle(k);
        if (first) this.closed.push(c);
        // start again, so that what they needed before does not hide what comes next, but keep the hints of something else
        if (c === this.claim && (first || top(c.evidence.at(-1).likelihood) === k)) this.claim = this.fresh(k);
      } else if (c !== this.claim || c.evidence.length) pending.push(c);
    }
    this.waiting = pending.filter(c => c !== this.claim);

    // a need waiting to be cleared up goes before one with no clues
    const useful = c => { const [k, p] = this.rank(c)[0]; return p >= .25 && !(this.done.includes(k) && !news.length); };
    const now = pending.find(useful);
    if (now && now !== this.claim) { this.waiting = [...this.waiting.filter(c => c !== now), ...(this.claim.evidence.length && useful(this.claim) ? [this.claim] : [])]; this.claim = now; }
    if (now && (news.length || no.length || yes.length || !kind)) {
      const ranked = this.rank(), left = ranked.filter(([k]) => !this.done.includes(k) || k === ranked[0][0]);
      const options = left.filter(([, p], i) => !i || p >= .12).slice(0, 2).map(x => x[0]); // never three: "both" would be a riddle
      if (this.done.includes(options[0]) && options.length === 1) out.again ??= options[0]; else out.ask = options;
    }
    const [a, b, c] = this.claim.evidence.slice(-3).map(e => top(e.likelihood));
    if (out.again && news.length && !out.act.length && !out.ask.length && c && a === b && b === c && !this.done.includes(a)) { out.again = null; out.ask = [a]; } // three times in a row it sounded like something else
    if (out.act.length) this.tries = 0;
    if (news.length || out.act.length) this.blanks = 0;
    if (out.ask.length) {
      if (!out.act.length) this.tries++;
      if (this.tries > 3) { out.ask = []; out.say = 'person'; } else if (asked.length === out.ask.length && out.ask.every(k => asked.includes(k)) && !news.length) { out.ask = []; out.say = 'reword'; }
    } else if (!out.act.length && !out.again) out.say = kind || (this.done.length && !out.undo.length ? 'ok' : ++this.blanks > 4 ? 'person' : 'more');
    this.last = out.ask.length ? { asked: out.ask, told: out.act } : out.act.length ? { told: out.act } : out.say === 'reword' ? { asked } : { told };
    return out;
  }
}
