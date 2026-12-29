"""Can a company choose the most mistakes it accepts, and have it hold? And when the agent asks, how many options should it offer?

    python experiments/error_limit.py abcd/data/abcd_v1.1.json.gz Taskmaster/TM-2-2020/data

Three ways to choose the bar for acting alone, from n past conversations whose need is known:
    fixed        0.93, whatever happens
    by eye       the lowest bar with no more mistakes than accepted in those conversations
    guaranteed   the lowest bar whose worst plausible error (exact binomial, 95% sure, corrected for trying six bars) is accepted
All the conversations of each dataset act as "the world": we draw n past ones at random 2,000 times and look at the real
error of the bar in the whole world. The guarantee holds if the limit is broken in at most 5% of the draws.
"""
import functools
import sys

import numpy as np
import replication
from common import FAR, base_rates, classifiers
from customer_service import load
from hunchcard import Claim, Evidence, Trust
from hunchcard.trust import BARS
from hunchcard.trust import worst_error as _worst

worst_error = functools.cache(_worst)

DRAWS = 2000


def beliefs(train, world, half=False):
    names = sorted({n for _, n in train})
    prior = dict(zip(names, map(float, base_rates(train, names))))
    like, at, out = classifiers(train, [t for m, _ in world for t in m], names, ngram_range=(1, 2))[0], 0, []
    for m, n in world:
        c = Claim("need", prior, expires=FAR)
        for j in range(len(m) // 2 if half else len(m)):
            c.observe(Evidence(f"m{j}", "me", "message", dict(zip(names, map(float, like[at + j])))))
        at += len(m)
        out.append((sorted(c.belief(Trust(known={"me"})).items(), key=lambda x: -x[1]), n))
    return out


def error(p, ok, bar):
    go = p >= bar - 1e-12
    return (go & ~ok).sum() / max(1, go.sum()), go.mean()


def choose(p, ok, most, way):
    """None: with these conversations no bar can be trusted, so always ask."""
    good = None
    for bar in BARS:
        go = p >= bar - 1e-12
        n, bad = go.sum(), (go & ~ok).sum()
        if n and (bad / n <= most if way == "by eye" else worst_error(int(bad), int(n), 0.05 / len(BARS)) <= most):
            good = bar
    return good


def table(title, world):
    p, ok = np.array([b[0][1] for b, _ in world]), np.array([b[0][0] == n for b, n in world])
    e, h = error(p, ok, .93)
    print(f"\n{title}: {len(p)} conversations. Fixed bar 0.93: {h:.0%} handled, {e:.1%} wrong")
    rng = np.random.default_rng(1)
    print(f"{'':24}{'by eye':>28}{'guaranteed':>30}\n{'':24}" + f"{'limit broken':>14}{'handled':>14}" * 2 + f"{'no bar':>10}")
    for most in (.02, .03, .05):
        for n in (100, 300, 1000):
            row = f"at most {most:.0%}, {n:5} past   "
            for way in ("by eye", "guaranteed"):
                broken = handled = none = 0
                for _ in range(DRAWS):
                    i = rng.integers(0, len(p), n)
                    bar = choose(p[i], ok[i], most, way)
                    if bar is None:
                        none += 1
                        continue
                    e, h = error(p, ok, bar)
                    broken += e > most
                    handled += h
                row += f"{broken / DRAWS:14.1%}{handled / DRAWS:14.0%}"
            print(row + f"{none / DRAWS:10.0%}")


def shift(title, world):
    """The guarantee assumes that new customers are like the past ones. What if only the hardest needs arrive?"""
    p, ok, need = np.array([b[0][1] for b, _ in world]), np.array([b[0][0] == n for b, n in world]), np.array([n for _, n in world])
    hard = sorted(set(need), key=lambda n: ok[need == n].mean())[:3]
    new = np.isin(need, hard)
    rng, broken, tries, errors = np.random.default_rng(2), 0, 0, []
    for _ in range(DRAWS):
        i = rng.integers(0, len(p), 1000)
        bar = choose(p[i], ok[i], .03, "guaranteed")
        if bar is not None:
            tries += 1
            e = error(p[new], ok[new], bar)[0]
            errors.append(e)
            broken += e > .03
    print(f"\n{title}, if only the three hardest needs arrive later (limit 3%, 1000 past): broken in {broken / tries:.0%} of the draws, {np.mean(errors):.1%} wrong on average")


def options(title, world):
    print(f"\n{title}: when it is not sure (below 0.93), options offered until they add up to a given probability")
    unsure = [(b, n) for b, n in world if b[0][1] < .93]
    for cover in (.8, .9, .95):
        size, hit = [], []
        for b, n in unsure:
            k = 1 + next((i for i, s in enumerate(np.cumsum([v for _, v in b])) if s >= cover - 1e-9), len(b) - 1)
            size.append(k)
            hit.append(n in [h for h, _ in b[:k]])
        print(f"  {cover:.0%}: {np.mean(size):.1f} options on average ({np.mean(np.array(size) <= 3):.0%} of the times three or fewer), the right one is there {np.mean(hit):.1%} of the times")
    for k in (2, 3):
        print(f"  always {k}: the right one is there {np.mean([n in [h for h, _ in b[:k]] for b, n in unsure]):.1%} of the times")


def main(abcd, taskmaster):
    d = load(abcd)
    learn, dev, test = replication.load(taskmaster)
    for title, train, world in (("ABCD", d["train"], d["dev"] + d["test"]), ("Taskmaster-2", learn, dev + test)):
        full = beliefs(train, world)
        table(f"{title}, whole conversation", full)
        shift(title, full)
        options(title + ", halfway", beliefs(train, world, half=True))


if __name__ == "__main__":
    main(*sys.argv[1:])
