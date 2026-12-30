// The conversation of the demo: Talk, from the library, with a mood and two assistants that hand over what they know.
import { Talk as Core } from '../js/talk.js';
import { belief, decide, observe, trust } from '../js/hunchcard.js';

export const BAR = decide(1, { harm: 3 }).needed; // a mistake is three times worse than a success is good
const HOUR = 36e5;

export class Talk extends Core {
  /** reader: how much to trust whoever reads the messages (0.7 for an agent of yours that nobody has measured). */
  constructor(needs, { reader = .7, toPerson, urgent } = {}) {
    super(needs, { by: 'ai-1', toPerson, urgent, trust: trust({ known: ['ai-1', 'ai-2'], weights: { 'ai-1': reader, 'ai-2': reader } }) });
    this.mood = { topic: 'emotion', prior: { calm: .55, upset: .15, worried: .15, happy: .15 }, evidence: [], stated: null, stated_at: null, stated_by: null, expires: new Date(Date.now() + HOUR).toISOString() };
  }
  get who() { return +this.by.slice(3); }
  set who(n) { this.by = 'ai-' + n; }
  /** reading: { parts: [{ like }], yes, no, kind, mood }, as the readers of the demo give it. */
  hear({ parts, mood, ...rest }) {
    if (mood) observe(this.mood, { id: 'm' + (this.n + 1), by: this.by, note: '-', likelihood: mood, lang: 'und' });
    const out = super.hear({ ...rest, parts: parts.map(p => p.like) });
    if (out.act.length) this.by = 'ai-2';
    return { ...out, ask: out.ask.length ? out.ask : null, say: out.say || null };
  }
}
