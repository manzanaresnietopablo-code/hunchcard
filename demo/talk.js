// The conversation, without words or screen: it hears readings of messages and answers with what to do.
import { belief, decide, observe, trust } from '../js/hunchcard.js';

export const BAR = decide(1, { harm: 3 }).needed; // a mistake is three times worse than a success is good
const DAY = 864e5, HOUR = 36e5, MOODS = { calm: .55, upset: .15, worried: .15, happy: .15 };
const rank = b => Object.entries(b).sort((x, y) => y[1] - x[1]);
const flat = like => { const v = Object.values(like); return Math.min(...v) > .35 * Math.max(...v); };

export class Talk {
  /** reader: how much to trust whoever reads the messages (0.7 for an agent of yours that nobody has measured). */
  constructor(needs, { reader = .7 } = {}) {
    this.needs = needs; this.me = trust({ known: ['ai-1', 'ai-2'], weights: { 'ai-1': reader, 'ai-2': reader } });
    this.claim = this.fresh(); this.waiting = []; this.done = []; this.closed = []; this.last = {}; this.tries = 0; this.blanks = 0; this.n = 0; this.who = 1;
    this.mood = this.start('emotion', { ...MOODS }, HOUR);
  }
  start(topic, prior, ms = DAY) { return { topic, prior, evidence: [], stated: null, stated_at: null, stated_by: null, expires: new Date(Date.now() + ms).toISOString() }; }
  fresh(k, stay = .6) { const n = this.needs.length; return this.start('need', Object.fromEntries(this.needs.map(x => [x, k ? (x === k ? stay : (1 - stay) / (n - 1)) : 1 / n]))); }
  rank(claim = this.claim) { return rank(belief(claim, this.me)); }
  add(claim, id, likelihood) { observe(claim, { id, by: 'ai-' + this.who, note: '-', likelihood }); }

  /**
   * reading: { parts: [{ like }], yes, no, kind, mood }. A part for each different thing in the message; `yes` and `no` are
   * the needs that the person confirms or rejects when they answer the last question.
   * Returns { undo, act, again, ask, say }: needs to take back, new needs to attend, one already attended, options to offer,
   * and 'thanks', 'bye', 'ok', 'more', 'reword' or 'person'.
   */
  hear({ parts, yes = [], no = [], kind = '', mood }) {
    const id = 'm' + ++this.n, out = { undo: [], act: [], again: null, ask: null, say: null }, { asked = [], told = [] } = this.last;
    // a yes or a no only counts for what was asked or said: a careless reader must not put words in anyone's mouth
    no = no.filter(k => asked.includes(k) || told.includes(k)); yes = yes.filter(k => (asked.includes(k) || told.includes(k)) && !no.includes(k));
    if (mood) this.add(this.mood, id, mood);

    // the person's word goes first
    for (const k of no) {
      if (told.includes(k) && this.done.includes(k)) { this.done = this.done.filter(x => x !== k); out.undo.push(k); this.claim = this.fresh(); }
    }
    if (no.length) this.add(this.claim, id + '-no', Object.fromEntries(this.needs.map(k => [k, no.includes(k) ? .01 : 1])));
    const settle = k => { if (this.done.includes(k)) out.again ??= k; else { this.done.push(k); out.act.push(k); } };
    for (const k of yes) { this.claim.stated = k; this.claim.stated_at = new Date().toISOString(); this.claim.stated_by = 'ai-' + this.who; settle(k); this.closed.push(this.claim); this.claim = this.fresh(k); }

    // then, what the message suggests. What only repeats the answer adds nothing
    let news = parts.filter(p => !flat(p.like)).filter(p => !yes.includes(rank(p.like)[0][0]));
    if (news.length) {
      const top = this.claim.evidence.length ? this.rank()[0][0] : null, i = Math.max(0, news.findIndex(p => rank(p.like)[0][0] === top));
      this.add(this.claim, id, news[i].like);
      news.forEach((p, j) => { if (j !== i) { const c = this.fresh(); this.add(c, id, p.like); this.waiting.push(c); } });
    }
    const open = [];
    for (const c of [this.claim, ...this.waiting]) {
      const [k, p] = this.rank(c)[0];
      if (p >= BAR - 1e-9) { if (news.length || c !== this.claim) settle(k); if (c !== this.claim) this.closed.push(c); } else if (c !== this.claim || c.evidence.length) open.push(c);
    }
    this.waiting = open.filter(c => c !== this.claim);
    // a need waiting to be cleared up goes before one with no clues
    const useful = c => { const [a, b] = this.rank(c); return a[1] >= .25 && !(this.done.includes(a[0]) && !news.length); };
    let next = open.find(useful);
    if (next && next !== this.claim) { this.waiting = [...this.waiting.filter(c => c !== next), ...(this.claim.evidence.length && useful(this.claim) ? [this.claim] : [])]; this.claim = next; }

    if (next && (news.length || no.length || yes.length || !kind)) {
      const r = this.rank().filter(([k]) => !this.done.includes(k) || k === this.rank()[0][0]), options = r.filter(([, p], i) => !i || p >= .12).slice(0, 2).map(x => x[0]); // never three: "both" would be a riddle
      if (this.done.includes(options[0]) && options.length === 1) out.again ??= options[0];
      else out.ask = options;
    }
    if (out.act.length) this.tries = 0;
    if (news.length || out.act.length) this.blanks = 0;
    if (out.ask) {
      const same = asked.length && out.ask.length === asked.length && out.ask.every(k => asked.includes(k));
      if (!out.act.length) this.tries++;
      if (this.tries > 3) { out.ask = null; out.say = 'person'; } else if (same && !news.length) { out.ask = null; out.say = 'reword'; }
    } else if (!out.act.length && !out.again) {
      if (kind) out.say = kind;
      else if (this.done.length && !out.undo.length) out.say = 'ok';
      else { out.say = ++this.blanks > 4 ? 'person' : 'more'; }
    }
    this.last = out.ask ? { asked: out.ask, told: out.act } : out.act.length ? { told: out.act } : out.say === 'reword' ? { asked } : { told };
    if (out.act.length) this.who = 2;
    return out;
  }
}
