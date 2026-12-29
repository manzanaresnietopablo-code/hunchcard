"""Does sending evidence beat sending conclusions when agents repeat things to each other?

A person is in one of 4 hidden states. They leave 4 messages; each one points to
the true state 55% of the time. Six agents read 2 messages each, with small
differences in how they read them, and then talk in pairs for several rounds.
Three ways to combine what they hear:
  multiply  - treat every opinion received as new, independent evidence
  average   - take the mean of both opinions
  cards     - exchange evidence and count each message once (this library)
"""
import json
import random

from hunchcard import Claim, Evidence

H = ["a", "b", "c", "d"]
RELIABILITY = 0.55


def norm(p):
    t = sum(p.values())
    return {h: v / t for h, v in p.items()}


def trial(rng, rounds):
    truth = rng.choice(H)
    cues = [truth if rng.random() < RELIABILITY else rng.choice([h for h in H if h != truth]) for _ in range(4)]
    agents = []
    for i in range(6):
        c = Claim("goal", {h: 0.25 for h in H})
        for m in rng.sample(range(4), 2):
            r = min(0.7, max(0.4, RELIABILITY + rng.gauss(0, 0.05)))
            c.observe(Evidence(f"m{m}", f"agent-{i}", "cue", {h: r if h == cues[m] else (1 - r) / 3 for h in H}))
        agents.append(c)
    mult, avg = [c.belief() for c in agents], [c.belief() for c in agents]
    for _ in range(rounds):
        order = list(range(6))
        rng.shuffle(order)
        for x, y in zip(order[::2], order[1::2]):
            agents[x] = agents[y] = agents[x].merge(agents[y])
            mult[x] = mult[y] = norm({h: max(1e-12, mult[x][h] * mult[y][h]) for h in H})
            avg[x] = avg[y] = {h: (avg[x][h] + avg[y][h]) / 2 for h in H}
    out = {}
    for name, beliefs in (("multiply", mult), ("average", avg), ("cards", [c.belief() for c in agents])):
        b = beliefs[0]
        g = max(b, key=b.get)
        out[name] = (g == truth, b[g], sum((b[h] - (h == truth)) ** 2 for h in H))
    return out


def run(n=20000, rounds=5, seed=7):
    rng = random.Random(seed)
    tot = {}
    for _ in range(n):
        for k, v in trial(rng, rounds).items():
            tot.setdefault(k, []).append(v)
    return {k: {"right": round(sum(x[0] for x in v) / n, 3), "claimed_confidence": round(sum(x[1] for x in v) / n, 3),
                "brier": round(sum(x[2] for x in v) / n, 3),
                "wrong_but_over_90": round(sum((not x[0]) and x[1] > 0.9 for x in v) / n, 3)} for k, v in tot.items()}


if __name__ == "__main__":
    print(json.dumps({f"{r} rounds": run(rounds=r) for r in (1, 5)}, indent=1))
