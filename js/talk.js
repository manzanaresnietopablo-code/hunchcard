// What to do after each message of a person: act, ask, listen or call someone. The same as src/hunchcard/talk.py.
import { belief, decide, observe, trust } from './hunchcard.js';

const DAY = 864e5, ELSE = .25, DOUBT = .1, SURE = .95, HINT = .4, STAY = .85, rank = b => Object.entries(b).sort((x, y) => y[1] - x[1]), top = like => rank(like)[0][0];
const flat = like => { const v = Object.values(like); return Math.min(...v) > .35 * Math.max(...v); };

export class Talk {
  /** needs: names of what the person may need. trust: how much to believe whoever reads the messages, as `by`. usual: how often people need each thing, if you know it. experience: an Experience, shared by all your conversations. toPerson: needs that always go to a person. urgent: the same, as soon as a message may be about it, without asking first. experts: other readers that may take a message, { name: its Experience or null }. */
  constructor(needs, { by = 'agent', channel = '', trust: given, usual, harm = 3, atLeast, experience = null, toPerson = [], urgent = [], experts = {} } = {}) {
    this.needs = [...new Set(needs)];
    if (this.needs.length < 2) throw new Error('a conversation needs at least two things that the person may need');
    const names = Object.keys(experts), t = given ?? trust({ known: [by, ...names], weights: Object.fromEntries(names.map(k => [k, 1])) });
    Object.assign(this, { by, channel, trust: t, bar: atLeast ?? decide(1, { harm }).needed, waiting: [], closed: [], done: [], last: {}, tries: 0, blanks: 0, n: 0, experience, experts, reader: by, bet: [], trial: [], denied: [], hints: {}, upset: 0, toPerson: this.needs.filter(k => toPerson.includes(k) || urgent.includes(k)), urgent: this.needs.filter(k => urgent.includes(k)) });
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
  /** Would this reading make it ask, get lost or call a person? Then a better reader is worth its price. If one takes the message, hear() teaches the usual one with it. */
  doubts(reading) {
    const { trust: t, experience, experts, ...rest } = this, copy = Object.assign(Object.create(Object.getPrototypeOf(this)), structuredClone(rest), { trust: t, experience, experts, bet: [] });
    const s = copy.hear(reading);
    this.trial = [...copy.bet.map(b => [...b]), ...Object.entries(copy.hints).filter(([k, p]) => p > (this.hints[k] ?? 0) && !copy.done.includes(k)).map(([k, p]) => [k, p, 2])];
    if (copy.bet.some(([k, p, kind]) => s.act.includes(k) && (copy.book?.sure(p, kind) ?? (+kind === 3 ? .95 : p)) < SURE)) return true; // sure enough to act if there was nobody better, but there is
    return s.ask.length > 0 || ['more', 'reword', 'person'].includes(s.say)
      || Object.entries(copy.hints).some(([k, p]) => !copy.done.includes(k) && !copy.denied.includes(k) && p > (this.hints[k] ?? 0) && (copy.book?.sure(p, 2) ?? p) >= DOUBT); // or a hint of something else
  }
  /** What is known about whoever read the last message. */
  get book() { return this.reader === this.by ? this.experience : this.experts[this.reader] ?? null; }
  /** How likely a need is by a single message, without the rest of the conversation. */
  alone(like, k) { return like[k] * this.usual[k] / this.needs.reduce((a, x) => a + like[x] * this.usual[x], 0); }
  add(claim, id, likelihood, note = '-') { observe(claim, { id, by: this.reader, note, likelihood, lang: 'und' }); }

  /**
   * reading: { parts, yes, no, kind }. parts: for each different thing in the message, how expected it is under each need (0.01 to 1).
   * yes, no: the needs that the person confirms or rejects when they answer the last question. kind: '', 'thanks' or 'bye'.
   * by: the expert that read this message, if it was not the usual reader.
   * clear: the needs that the message leaves no doubt about, so that a careful person would start on them without asking.
   * Returns { act, ask, undo, again, say }: needs to attend now, one or two to offer, mistakes to take back, more about one
   * already attended, and 'more', 'reword', 'person', 'thanks', 'bye', 'ok' or ''.
   */
  hear({ parts = [], yes = [], no = [], kind = '', clear = [], upset = false }, by = null) {
    if (by && by !== this.by && !(by in this.experts)) throw new Error(`${by} is not one of the experts`);
    for (const p of parts) if (Object.keys(p).length !== this.needs.length || this.needs.some(k => !(p[k] >= .01 && p[k] <= 1))) throw new Error('each part must rate every need from 0.01 to 1, and nothing else');
    const n = ++this.n, id = this.channel ? `${this.channel}:${n}` : `m${n}`, out = { act: [], ask: [], undo: [], again: null, say: '', upset: !!upset, alarm: false }, { asked = [], told = [] } = this.last;
    // a yes or a no only counts for what was asked or said: a careless reader must not put words in anyone's mouth
    const said = new Set([...asked, ...told]);
    no = [...new Set(no)].filter(k => said.has(k)); yes = [...new Set(yes)].filter(k => said.has(k) && !no.includes(k));

    // what was asked is settled by the answer. What was done, by a complaint or by its absence
    if (this.book) for (const [k, p, later] of this.bet) if (!asked.includes(k) || yes.length || no.length) {
      const right = yes.includes(k) || (!asked.includes(k) && !no.includes(k));
      this.book.note(p, right, later);
    }
    this.bet = []; this.reader = by || this.by;
    if (by && by !== this.by && this.experience) { // a better reader has read what the usual one was going to misread, or not: a lesson for free
      const sees = this.needs.filter(k => clear.includes(k) || parts.some(p => !flat(p) && this.alone(p, k) >= .8));
      for (const [k, p, kind] of this.trial) if (sees.length || kind === 2) this.experience.note(p, sees.includes(k), kind); // a message that says nothing does not settle what came before it
    }
    this.trial = [];
    const before = this.done.length > 0;
    this.upset += +!!upset;

    // the person's word goes first
    for (const k of no) if (told.includes(k) && this.done.includes(k)) {
      this.done = this.done.filter(x => x !== k); out.undo.push(k);
      const old = this.closed.filter(c => this.rank(c)[0][0] === k);
      this.closed = this.closed.filter(c => !old.includes(c));
      this.claim = old.length && old.at(-1).stated === null ? old.at(-1) : this.fresh(); // the rest of what it knew still counts
    }
    for (const k of no) if (!this.denied.includes(k)) this.denied.push(k);
    if (no.length) this.add(this.claim, id + '-no', Object.fromEntries(this.needs.map(k => [k, no.includes(k) ? .01 : 1])), 'the person said no');
    const settle = k => { if (this.done.includes(k)) out.again ??= k; else { this.done.push(k); out.act.push(k); } };
    for (const k of yes) {
      Object.assign(this.claim, { stated: k, stated_at: new Date().toISOString(), stated_by: this.reader });
      settle(k); this.closed.push(this.claim); this.claim = this.fresh(k);
    }

    // then, what leaves no doubt to the reader: older hints must not bury it. Experience learns if that can be believed
    const plain = new Set(), unsure = [];
    // once they have said that it is not that, it takes a stronger sign to raise the alarm again, but it can be raised
    const worry = this.urgent.map(k => [k, Math.max(0, ...parts.filter(p => !flat(p)).map(p => p[k]))]), alarm = worry.filter(([k, p]) => p >= (this.denied.includes(k) ? .8 : .5)).map(x => x[0]);
    for (const k of new Set([...alarm, ...clear])) {
      const part = parts.find(p => p[k] >= .5);
      if (!part || yes.includes(k) || no.includes(k)) continue; // the reader contradicts itself, or this is already settled
      const alone = this.alone(part, k), sure = alarm.includes(k) ? 1 : this.book?.sure(alone, 3) ?? .95;
      if (sure < .5 && !this.done.includes(k)) continue; // with this reader it means little: one more hint
      plain.add(part);
      const c = this.fresh(), known = Object.fromEntries(this.rank())[k] ?? 0;
      this.add(c, id, part);
      if (this.done.includes(k)) settle(k);
      else if (alarm.includes(k) || (sure >= this.bar - 1e-9 && !this.denied.includes(k))) {
        Object.assign(c, { stated: k, stated_at: new Date().toISOString(), stated_by: this.reader });
        settle(k); this.closed.push(c); if (!alarm.includes(k)) this.bet.push([k, alone, 3]);
        if (!this.claim.evidence.length || known >= .12) this.claim = this.fresh(k); // it settles the doubt there was
      } else {
        unsure.push(k); this.bet.push([k, alone, 3]);
        if (this.claim.evidence.length) this.waiting.push(this.claim);
        this.claim = c;
      }
    }

    // last, what the message suggests. What only repeats the answer adds nothing
    const news = parts.filter(p => !flat(p) && !yes.includes(top(p)) && !plain.has(p));
    if (news.length) {
      const best = this.claim.evidence.length ? this.rank()[0][0] : null, i = Math.max(0, news.findIndex(p => top(p) === best));
      this.add(this.claim, id, news[i]);
      news.forEach((p, j) => { if (j !== i) { const c = this.fresh(); this.waiting.push(c); this.add(c, id, p); } });
    }
    const pending = [];
    for (const c of [this.claim, ...this.waiting]) {
      const [k, p] = this.rank(c)[0];
      if (out.undo.includes(k)) continue; // they have just said that it was a mistake
      if ((this.done.includes(k) || !this.book ? p : this.book.sure(p, this.done.length > 0)) >= this.bar - 1e-9) {
        if (!c.evidence.length || (c === this.claim && !news.length)) continue;
        const first = !this.done.includes(k);
        if (first) this.bet.push([k, p, before]);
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
    // a sign that is not clear is asked about at once: waiting for them to say more is how it gets missed
    const doubt = worry.filter(([k, p]) => p >= .25 && !this.done.includes(k) && !this.denied.includes(k)).map(x => x[0]);
    out.alarm = doubt.length > 0 || this.urgent.some(k => out.act.includes(k));
    if (doubt.length) out.ask = doubt.slice(0, 1);
    else if (unsure.length) out.ask = unsure.filter(k => !this.done.includes(k)).slice(0, 2);
    else if (now && (news.length || (!plain.size && (no.length || yes.length || !kind)))) {
      const ranked = this.rank(), left = ranked.filter(([k]) => !this.done.includes(k)), least = this.done.includes(ranked[0][0]) ? ELSE : 0; // what is already attended is not asked again
      const options = left.filter(([, p], i) => p >= (i ? .12 : least)).slice(0, 2).map(x => x[0]); // never three: "both" would be a riddle
      if (options.length) { out.ask = options; this.bet.push([options[0], left[0][1], before]); } else out.again ??= ranked[0][0];
    }
    // taken for more of the same, but the message on its own says something else. It often comes up again by itself, so it is
    // only asked about when they are leaving: "before you go, did you also need...?" And only with experience, which learns if these hints are worth anything
    if (before && news.length) {
      const x = top(news[0]), p = this.alone(news[0], x);
      this.hints[x] = Math.max(this.hints[x] ?? 0, p);
    }
    if (this.book && kind && !(out.act.length || out.ask.length || out.undo.length || no.length)) {
      const missed = Object.entries(this.hints).filter(([k]) => !this.done.includes(k) && !this.denied.includes(k)).map(([k, p]) => [this.book.sure(p, 2), k, p]).sort((x, y) => y[0] - x[0] || (x[1] < y[1] ? 1 : -1))[0];
      if (missed && missed[0] >= HINT) { out.ask = [missed[1]]; this.claim = this.fresh(); this.bet.push([missed[1], missed[2], 2]); }
    }
    const [a, b, c] = this.claim.evidence.slice(-3).map(e => top(e.likelihood));
    if (out.again && news.length && !out.act.length && !out.ask.length && c && a === b && b === c && !this.done.includes(a)) { out.again = null; out.ask = [a]; } // three times in a row it sounded like something else
    if (out.act.length) this.tries = 0;
    if (news.length || plain.size) this.blanks = 0;
    if (out.ask.length) {
      if (!out.act.length) this.tries++;
      if (this.tries > (this.upset ? 1 : 3)) { out.ask = []; out.say = 'person'; } else if (asked.length === out.ask.length && out.ask.every(k => asked.includes(k)) && !news.length && !plain.size) { out.ask = []; out.say = 'reword'; }
    } else if (!out.act.length && !out.again) out.say = kind || (this.done.length && !out.undo.length ? 'ok' : ++this.blanks > (this.upset ? 1 : 4) ? 'person' : 'more');
    if (out.act.some(k => this.toPerson.includes(k))) { out.ask = []; out.say = 'person'; }
    this.bet = this.bet.filter(([k]) => out.ask.includes(k) || out.act.includes(k)); // what was not said in the end cannot be settled
    this.last = out.ask.length ? { asked: out.ask, told: out.act } : out.act.length ? { told: out.act } : out.say === 'reword' ? { asked } : { told };
    return out;
  }
}
