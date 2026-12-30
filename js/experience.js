// Learn from the answers how often a hunch is right, without anyone labelling conversations.
// It only keeps numbers, so several AIs can put theirs together. The same as src/hunchcard/experience.py.
// Before any experience a hunch is worth what it says, and something that leaves no doubt to the reader is right 95% of the time.
// It takes evidence to change that. What each kind of hunch is worth is learned apart, except 0 and 1, which share a line.
const GROUP = [0, 0, 1, 2], START = [[0, 1, 0], [0, 1, 0], [2.944, 0, 0]], SPREAD = [[1, .5, 1], [1, .5, 1], [.6, .5, 1]];
const logit = p => { p = Math.min(.99, Math.max(.01, p)); return Math.log(p / (1 - p)); }, squash = z => 1 / (1 + Math.exp(-z));

function solve(a, b) { // three equations with three unknowns, by elimination
  const m = a.map((r, i) => [...r, b[i]]), out = [0, 0, 0];
  for (let i = 0; i < 3; i++) for (let j = i + 1; j < 3; j++) { const f = m[j][i] / m[i][i]; m[j] = m[j].map((x, k) => x - f * m[i][k]); }
  for (let i = 2; i >= 0; i--) { let v = m[i][3]; for (let j = i + 1; j < 3; j++) v -= m[i][j] * out[j]; out[i] = v / m[i][i]; }
  return out;
}

function fit(seen, group, start, flat = false) { // Newton's method for a logistic regression that begins at `start` and needs evidence to move away. flat: without slope
  const spread = SPREAD[group], data = [...seen.values()].filter(c => GROUP[c[1]] === group); let w = [start[0], flat ? 0 : start[1], start[2]];
  for (let turn = 0; turn < (data.length ? 12 : 0); turn++) {
    const g = w.map((x, i) => (start[i] - x) / spread[i] ** 2), h = w.map((_, i) => w.map((_, j) => i === j ? 1 / spread[i] ** 2 : 0));
    for (const [z, kind, right, n] of data) {
      const x = [1, z / 5, +(kind === 1)], p = squash(Math.max(-30, Math.min(30, w[0] + w[1] * x[1] + w[2] * x[2])));
      for (let i = 0; i < 3; i++) { g[i] += x[i] * (right - n * p); for (let j = 0; j < 3; j++) h[i][j] += x[i] * x[j] * n * p * (1 - p); }
    }
    if (flat) { g[1] = 0; h[1] = [0, 1, 0]; h[0][1] = h[2][1] = 0; }
    const step = solve(h, g), size = Math.max(...step.map(Math.abs)), k = size ? Math.min(1, 2 / size) : 1;
    w = w.map((a, i) => a + step[i] * k);
    if (size < 1e-10) break;
  }
  return w[1] >= 0 ? w : fit(seen, group, start, true); // more confidence never means less
}
const total = seen => [...seen.values()].reduce((a, c) => a + c[3], 0);
const median = l => { const s = [...l].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const plain = seen => ({ seen: [...seen.values()].sort((a, b) => a[0] - b[0] || a[1] - b[1]) });
function load(x) {
  if (!Array.isArray(x?.seen) || x.seen.some(c => !Array.isArray(c) || c.length !== 4 || !c.every(Number.isInteger) || Math.abs(c[0]) > 23 || !(c[1] in GROUP) || c[2] < 0 || c[2] > c[3] || c[3] > 1e9)) throw new Error('this is not an experience');
  return new Map(x.seen.map(c => [`${c[0]},${c[1]}`, [...c]]));
}

export class Experience {
  /** by: a name for this AI that no other one uses; without it, one is made up. Or what toJSON() gave, to go on where it was. */
  constructor(by) {
    Object.assign(this, { by: by || crypto.randomUUID(), seen: new Map(), others: new Map() });
    if (by && typeof by === 'object') { Object.assign(this, { seen: load(by), by: String(by.by) }); for (const [k, v] of Object.entries(by.others ?? {})) if (k !== this.by) this.others.set(k, load(v)); }
    this.update();
  }
  get size() { return total(this.seen); }
  /**
   * A hunch turned out to be right or wrong. kind: 0, the first need. 1, when something had already been attended. 2, a message
   * that on its own pointed to something new. 3, something that left no doubt to the reader.
   */
  note(confidence, right, kind = 0) {
    const z = Math.floor(5 * logit(confidence) + .5) + 0, key = `${z},${+kind}`, c = this.seen.get(key) ?? [z, +kind, 0, 0], g = GROUP[+kind];
    c[2] += +right; c[3]++; this.seen.set(key, c); this.w[g] = fit(this.seen, g, this.start[g]);
  }
  /** How likely a hunch with this confidence is to be right, by what has been seen. */
  sure(confidence, kind = 0) { const w = this.w[GROUP[+kind]]; return squash(Math.max(-30, Math.min(30, w[0] + w[1] * logit(confidence) + w[2] * (+kind === 1)))); }
  /** Learn from another AI that you trust. The longest record of each one is kept, so merging again adds nothing. */
  merge(other) {
    for (const [by, seen] of [[other.by, other.seen], ...other.others]) {
      if (total(seen) <= total(by === this.by ? this.seen : this.others.get(by) ?? new Map())) continue;
      const copy = new Map([...seen].map(([k, v]) => [k, [...v]]));
      if (by === this.by) this.seen = copy; else this.others.set(by, copy);
    }
    this.update(); return this;
  }
  update() {
    const all = [...this.others.values()]; // the middle value: one that lies cannot move it far
    this.start = START.map((s, g) => all.length ? s.map((_, i) => median(all.map(x => fit(x, g, s)[i]))) : s);
    this.w = START.map((_, g) => fit(this.seen, g, this.start[g]));
  }
  toJSON() { return { by: this.by, ...plain(this.seen), others: Object.fromEntries([...this.others].sort(([a], [b]) => a < b ? -1 : 1).map(([k, v]) => [k, plain(v)])) }; }
}
