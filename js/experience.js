// Learn from the answers how often a hunch is right, without anyone labelling conversations.
// It only keeps numbers, so several AIs can put theirs together. The same as src/hunchcard/experience.py.
const START = [0, 1, 0], SPREAD = [1, .5, 1]; // before any experience a hunch is worth what it says, and it takes evidence to change that
const logit = p => { p = Math.min(.99, Math.max(.01, p)); return Math.log(p / (1 - p)); }, squash = z => 1 / (1 + Math.exp(-z));

function solve(a, b) { // three equations with three unknowns, by elimination
  const m = a.map((r, i) => [...r, b[i]]), out = [0, 0, 0];
  for (let i = 0; i < 3; i++) for (let j = i + 1; j < 3; j++) { const f = m[j][i] / m[i][i]; m[j] = m[j].map((x, k) => x - f * m[i][k]); }
  for (let i = 2; i >= 0; i--) { let v = m[i][3]; for (let j = i + 1; j < 3; j++) v -= m[i][j] * out[j]; out[i] = v / m[i][i]; }
  return out;
}

function fit(seen, start) { // Newton's method for a logistic regression that begins at `start` and needs evidence to move away
  let w = [...start];
  for (let turn = 0; turn < 12; turn++) {
    const g = w.map((x, i) => (start[i] - x) / SPREAD[i] ** 2), h = w.map((_, i) => w.map((_, j) => i === j ? 1 / SPREAD[i] ** 2 : 0));
    for (const [z, later, right, n] of seen.values()) {
      const x = [1, z / 5, +(later === 1)], p = squash(Math.max(-30, Math.min(30, w[0] + w[1] * x[1] + w[2] * x[2])));
      for (let i = 0; i < 3; i++) { g[i] += x[i] * (right - n * p); for (let j = 0; j < 3; j++) h[i][j] += x[i] * x[j] * n * p * (1 - p); }
    }
    const step = solve(h, g), size = Math.max(...step.map(Math.abs)), k = size ? Math.min(1, 2 / size) : 1;
    w = w.map((a, i) => a + step[i] * k);
    if (size < 1e-10) break;
  }
  return [w[0], Math.max(0, w[1]), w[2]]; // more confidence never means less
}
const only = (seen, apart) => new Map([...seen].filter(([, c]) => (c[1] === 2) === apart));
const total = ({ seen, clear }) => clear[1] + [...seen.values()].reduce((a, c) => a + c[3], 0);
const median = l => { const s = [...l].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const copy = ({ seen, clear }) => ({ seen: new Map([...seen].map(([k, v]) => [k, [...v]])), clear: [...clear] });
const plain = ({ seen, clear }) => ({ seen: [...seen.values()].sort((a, b) => a[0] - b[0] || a[1] - b[1]), clear });
function load(x) {
  const count = (right, n) => Number.isInteger(right) && Number.isInteger(n) && right >= 0 && right <= n && n <= 1e9;
  if (!Array.isArray(x?.seen) || !Array.isArray(x.clear) || !count(...x.clear) || x.seen.some(([z, later, right, n]) => !Number.isInteger(z) || Math.abs(z) > 23 || ![0, 1, 2].includes(later) || !count(right, n))) throw new Error('this is not an experience');
  return { seen: new Map(x.seen.map(c => [`${c[0]},${c[1]}`, [...c]])), clear: [...x.clear] };
}

export class Experience {
  /** by: a name for this AI that no other one uses; without it, one is made up. Or what toJSON() gave, to go on where it was. */
  constructor(by) {
    Object.assign(this, { by: by || crypto.randomUUID(), seen: new Map(), clear: [0, 0], others: new Map() });
    if (by && typeof by === 'object') { Object.assign(this, load(by), { by: String(by.by) }); for (const [k, v] of Object.entries(by.others ?? {})) if (k !== this.by) this.others.set(k, load(v)); }
    this.update();
  }
  get size() { return total(this); }
  /** A hunch turned out to be right or wrong. kind: 0, the first need. 1, when something had already been attended. 2, a message that on its own pointed to something new. */
  note(confidence, right, later = 0) {
    const z = Math.floor(5 * logit(confidence) + .5) + 0, key = `${z},${+later}`, c = this.seen.get(key) ?? [z, +later, 0, 0];
    c[2] += +right; c[3]++; this.seen.set(key, c); this.refit();
  }
  /** The same for what people ask for in plain words. */
  noteClear(right) { this.clear[0] += +right; this.clear[1]++; }
  sureClear() { return (this.clear[0] + 60 * this.startClear) / (this.clear[1] + 60); }
  /** How likely a hunch with this confidence is to be right, by what has been seen. */
  sure(confidence, kind = 0) { const w = +kind === 2 ? this.wNew : this.w; return squash(Math.max(-30, Math.min(30, w[0] + w[1] * logit(confidence) + w[2] * (+kind === 1)))); }
  refit() { this.w = fit(only(this.seen, false), this.start); this.wNew = fit(only(this.seen, true), this.startNew); }
  /** Learn from another AI that you trust. The longest record of each one is kept, so merging again adds nothing. */
  merge(other) {
    for (const [by, x] of [[other.by, other], ...other.others]) {
      const mine = by === this.by ? this : this.others.get(by);
      if (mine && total(x) <= total(mine)) continue;
      if (by === this.by) Object.assign(this, copy(x)); else this.others.set(by, copy(x));
    }
    this.update(); return this;
  }
  update() {
    const all = [...this.others.values()], middle = apart => { const f = all.map(x => fit(only(x.seen, apart), START)); return f.length ? START.map((_, i) => median(f.map(w => w[i]))) : START; };
    [this.start, this.startNew] = [middle(false), middle(true)]; // the middle value: one that lies cannot move it far
    this.startClear = all.length ? median(all.map(({ clear: [r, n] }) => (r + 57) / (n + 60))) : .95;
    this.refit();
  }
  toJSON() { return { by: this.by, ...plain(this), others: Object.fromEntries([...this.others].sort(([a], [b]) => a < b ? -1 : 1).map(([k, v]) => [k, plain(v)])) }; }
}
