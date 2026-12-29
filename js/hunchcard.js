// Hunchcard 0.2 for JavaScript: the core rules, with no dependencies.
// Checked against the Python library with tests/vectors.json.
export const VERSION = '0.2', MAX_INFERRED = 0.95, STRANGER_LIMIT = 9, START = 0.7;

export class CardError extends Error {}

/** Same message, same id, in any language. Pass the id of the message, not a short text: that could be guessed. */
export async function evidenceId(channel, message) {
  const text = JSON.stringify([channel, message].map(s => s.normalize('NFC')));
  const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return [...new Uint8Array(hash)].map(b => b.toString(16).padStart(2, '0')).join('').slice(0, 16);
}

/**
 * How far you let each agent move your beliefs. `known`: your own agents.
 * `weights`: from 0 (ignored) to 1. `proven`: agents with a good record.
 * `sharpness`: how sure to be overall, tuned with the Python library.
 */
export function trust({ known = [], weights = {}, proven = [], start = START, sharpness = 1 } = {}) {
  const has = new Set(known), good = new Set([...known, ...proven]);
  const weight = a => Object.hasOwn(weights, a) ? weights[a] : start;
  return { sharpness, weight, knows: a => has.has(a) && weight(a) > 0, proven: a => good.has(a) };
}

/** What the evidence supports, recomputed by whoever receives the claim. */
export function belief(claim, by = trust()) {
  const names = Object.keys(claim.prior);
  if (claim.stated != null && by.knows(claim.stated_by)) return { [claim.stated]: 1 };
  const messages = new Map(), moves = new Map();
  for (const e of claim.evidence) messages.set(e.id, [...(messages.get(e.id) ?? []), e]);
  const move = a => moves.get(a) ?? moves.set(a, names.map(() => 0)).get(a);
  for (const readings of messages.values()) {
    const w = readings.map(e => by.weight(e.by)), total = w.reduce((a, b) => a + b), top = Math.max(...w);
    readings.forEach((e, k) => {
      if (w[k] > 0) { const m = move(e.by); names.forEach((h, i) => { m[i] += top * w[k] / total * Math.log(e.likelihood[h]); }); }
    });
  }
  const hint = names.indexOf(claim.stated);
  if (hint >= 0 && by.weight(claim.stated_by) > 0) move(claim.stated_by)[hint] += Math.min(1, by.weight(claim.stated_by) / START) * Math.log(STRANGER_LIMIT);
  // sharpness never applies to strangers: tuning must not widen their limit
  const logs = names.map(h => by.sharpness * Math.log(claim.prior[h]));
  for (const [agent, m] of moves) {
    const reach = Math.max(...m) - Math.min(...m);
    const scale = by.proven(agent) ? by.sharpness : reach === 0 ? 1 : Math.min(1, Math.log(STRANGER_LIMIT) / reach);
    m.forEach((v, i) => { logs[i] += scale * v; });
  }
  const top = Math.max(...logs), raw = logs.map(v => Math.exp(v - top)), sum = raw.reduce((a, b) => a + b);
  let p = raw.map(v => v / sum);
  const best = p.indexOf(Math.max(...p));
  if (p[best] > MAX_INFERRED) {
    const rest = 1 - p[best];
    p = p.map((v, i) => i === best ? MAX_INFERRED : (1 - MAX_INFERRED) * (rest > 0 ? v / rest : 1 / (p.length - 1)));
  }
  return Object.fromEntries(names.map((h, i) => [h, p[i]]));
}

const strength = e => { const v = Object.values(e.likelihood); return Math.log(Math.max(...v) / Math.min(...v)); };

/** How much weight the past keeps if the subject may have changed with this probability. */
function keep(claim, change) {
  const names = Object.keys(claim.prior), readers = new Map();
  for (const e of claim.evidence) readers.set(e.id, (readers.get(e.id) ?? 0) + 1);
  const moved = names.map(h => claim.evidence.reduce((s, e) => s + START * Math.log(e.likelihood[h]) / readers.get(e.id), 0)), top = Math.max(...moved);
  const at = k => { const raw = names.map((h, i) => claim.prior[h] * Math.exp(k * (moved[i] - top))), sum = raw.reduce((a, b) => a + b); return raw.map(v => v / sum); };
  const now = at(1), best = now.indexOf(Math.max(...now)), goal = (1 - change) * now[best] + change * claim.prior[names[best]];
  if (goal >= now[best]) return 1;
  let low = 0, high = 1;
  for (let i = 0; i < 40; i++) { const mid = (low + high) / 2; if (at(mid)[best] < goal) low = mid; else high = mid; }
  return high;
}

/**
 * Add a reading. People change the subject: `change` is how likely that is between two messages, and it limits how sure
 * the earlier ones can make anyone. `fade` replaces it with a fixed loss of weight, and it is 0.3 by default for "emotion".
 */
export function observe(claim, ev, { fade = claim.topic === 'emotion' ? 0.3 : null, change = 0.03 } = {}) {
  if (!((fade ?? 0) >= 0 && (fade ?? 0) <= 1 && change >= 0 && change < 1)) throw new RangeError('fade goes from 0 to 1, and change from 0 to less than 1');
  if (claim.evidence.some(e => e.id === ev.id && e.by === ev.by)) return;
  if (claim.evidence.every(e => e.id !== ev.id)) {
    fade ??= keep(claim, change);
    claim.evidence = claim.evidence.map(e => ({ ...e, likelihood: Object.fromEntries(Object.entries(e.likelihood).map(([h, v]) => [h, v ** fade])) }));
  }
  claim.evidence.push(ev);
}

/** Join two claims. Each agent's reading of a message is kept once. */
export function merge(a, b) {
  const names = Object.keys(a.prior);
  if (a.topic !== b.topic || names.length !== Object.keys(b.prior).length || names.some(h => !(h in b.prior)))
    throw new CardError('only claims with the same topic and hypotheses can be merged');
  const same = names.every(h => Math.abs(a.prior[h] - b.prior[h]) <= 1e-9);
  const found = new Map();
  for (const e of [...a.evidence, ...b.evidence]) {
    const key = JSON.stringify([e.id, e.by]), old = found.get(key);
    if (!old || strength(e) < strength(old)) found.set(key, e);
  }
  const said = [a, b].filter(c => c.stated != null).sort((x, y) => Date.parse(y.stated_at) - Date.parse(x.stated_at))[0];
  return {
    topic: a.topic,
    prior: same ? { ...a.prior } : Object.fromEntries(names.map(h => [h, 1 / names.length])),
    evidence: [...found.values()].sort((x, y) => x.id < y.id || (x.id === y.id && x.by < y.by) ? -1 : 1),
    stated: said?.stated ?? null, stated_at: said?.stated_at ?? null, stated_by: said?.stated_by ?? null,
    expires: Date.parse(a.expires) <= Date.parse(b.expires) ? a.expires : b.expires,
  };
}

/** "act", "ask" or "get_permission". Being right is worth 1 and being wrong costs `harm`. */
export function decide(confidence, { harm = 1, askCost = 0.3, irreversible = false } = {}) {
  if (irreversible) return { action: 'get_permission', needed: 1 };
  const needed = (1 - askCost + harm) / (1 + harm);
  return { action: confidence >= needed ? 'act' : 'ask', needed };
}
