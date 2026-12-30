"""Whole conversations, with questions and answers: does Talk decide better than simpler assistants?

    python experiments/whole_conversations.py abcd/data/abcd_v1.1.json.gz sgd multiwoz/data/MultiWOZ_2.2 Taskmaster/TM-2-2020/data

(See changing_needs.py for the data.) The messages were written by people. What is simulated is how the customer answers
the assistant: they say the next message, and when they are asked "is it X or Y?" they answer with the truth. The
assistant understands one of every 20 answers the wrong way round. If it attends the wrong thing, the customer says so.
Customers go on writing after their problem is attended, as they did in the data: the conversation ends when there are no
messages left or when the assistant calls a person.

    first impression     attends the favourite of each message. It never asks
    message by message   each message on its own: attends above a bar and asks below it
    adding up            the same, but it adds up every message in a single guess
    hunchcard            hunchcard.Talk
All of them see the same readings, know how common each need is, understand the answers, remember what was rejected and
call a person after three questions in a row. The bar and how much to believe the reader are chosen for each one with
the dev part of the same data (Taskmaster-2 has none: it uses ABCD's).
Points: 1 if everything was solved, -3 for each wrong decision and -0.3 for each question, the costs that decide() uses.
"""
import random
import sys

import numpy as np
import replication
from changing_needs import load, load_multiwoz, reader, split
from customer_service import load as customers

from hunchcard import Reading, Step, Talk, Trust
from hunchcard.practice import BARS, WEIGHTS, rehearse
from hunchcard.talk import _flat

GRID = [(b, w) for b in BARS for w in WEIGHTS]
FIXED = (0.925, 0.7)  # what the library does if nobody chooses


class Simple:
    """The rivals. `memory`: add up all the messages, or look only at the last one."""

    def __init__(self, prior, x, memory=False, asks=True):
        self.prior, (self.bar, self.w), self.memory, self.asks = np.array(list(prior.values())), x, memory, asks
        self.names, self.done, self.no, self.z, self.tries, self.last = list(prior), [], set(), np.zeros(len(prior)), 0, []

    def hear(self, r):
        out = Step()
        for k in r.no:
            self.no.add(k)
            if k in self.done:
                self.done.remove(k)
        for k in r.yes:
            if k not in self.done:
                self.done.append(k)
                out.act.append(k)
        if r.parts and _flat(r.parts[0]):
            return self.end(out)
        if r.parts:
            move = np.log(list(r.parts[0].values())) * self.w
            self.z = self.z + move if self.memory else move
        elif r.yes:
            return self.end(out)
        p = self.prior * np.exp(self.z - self.z.max()) * [.01 if k in self.no else 1 for k in self.names]
        p /= p.sum()
        first, second = (self.names[i] for i in np.argsort(-p)[:2])
        if first in self.done:
            return self.end(out)
        if not self.asks or p.max() >= self.bar:
            self.done.append(first)
            out.act.append(first)
        elif p.max() >= .25:
            out.ask = [first] + ([second] if np.sort(p)[-2] >= .12 and second not in self.done else [])
        return self.end(out)

    def end(self, out):
        self.tries = 0 if out.act else self.tries + bool(out.ask)
        if self.tries > 3:
            out.ask, out.say = [], "person"
        return out


WAYS = {"first impression": lambda p, x: Simple(p, x, asks=False), "message by message": lambda p, x: Simple(p, x),
        "adding up": lambda p, x: Simple(p, x, memory=True),
        "hunchcard": lambda p, x: Talk(p, usual=p, at_least=x[0], trust=Trust(known={"agent"}, weights={"agent": x[1]}))}


def measure(people, prior, way, x, seed=5):
    rng = random.Random(seed)
    return np.array([rehearse(WAYS[way](prior, x), m, g, rng) for m, g in people], float)


def points(r):
    return r[:, 0] - 3 * r[:, 1] - .3 * r[:, 2]


def study(train, *tests):
    """Each conversation: [(message, need)...]. The reader only learns from train."""
    names = sorted({n for t in train for _, n in t})
    y = [names.index(n) for t in train for _, n in t]
    base = np.bincount(y, minlength=len(names)) / len(y)
    read, out = reader([s for t in train for s, _ in t], y, len(names), base), []
    for talks in tests:
        talks = [t for t in talks if all(n in names for _, n in t)]
        out.append([([dict(zip(names, map(float, l))) for l in like], {n for _, n in t}) for like, t in zip(split(read, talks), talks)])
    return dict(zip(names, map(float, base))), out


def table(title, dev, test, prior, chosen=None):
    chosen = chosen or {w: max(GRID, key=lambda x: points(measure(dev, prior, w, x)).mean()) for w in WAYS}
    got = {w: measure(test, prior, w, chosen[w]) for w in WAYS} | {"hunchcard, as it comes": measure(test, prior, "hunchcard", FIXED)}
    ours = points(got["hunchcard"])
    print(f"\n{title}: {len(test)} conversations, {np.mean([len(g) for _, g in test]):.1f} needs each, {len(prior)} possible\n{'':24}{'solved':>8}{'wrong per 100':>15}{'questions':>11}{'messages':>10}{'person':>8}{'points':>8}   hunchcard is better by")
    for w, r in got.items():
        d = ours - points(r)
        print(f"{w:24}{r[:, 0].mean():8.1%}{100 * r[:, 1].mean():15.1f}{r[:, 2].mean():11.2f}{r[:, 3].mean():10.1f}{r[:, 4].mean():8.1%}{points(r).mean():8.2f}   {d.mean():+.2f} ±{1.96 * d.std() / len(d) ** .5:.2f}")
    print("chosen with dev (bar, trust):", chosen, flush=True)
    return chosen


def main(abcd, sgd, multiwoz, taskmaster):
    one = lambda people: [[(t, n) for t in m] for m, n in people]
    d = customers(abcd)
    prior, (dev, test) = study(one(d["train"]), one(d["dev"]), one(d["test"]))
    same = table("ABCD", dev, test, prior)
    for title, f, folder in (("SGD", load, sgd), ("MultiWOZ", load_multiwoz, multiwoz)):
        prior, (dev, test) = study(f(folder, "train"), f(folder, "dev"), f(folder, "test"))
        table(title, dev, test, prior)
    learn, _, spoken = replication.load(taskmaster)
    prior, (test,) = study(one(learn), one(spoken))
    table("Taskmaster-2", None, test, prior, same)


def how_many(abcd, sgd, multiwoz, taskmaster):
    """How many past conversations does tuning need? Forty draws of each size."""
    one = lambda people: [[(t, n) for t in m] for m, n in people]
    d, pick = customers(abcd), random.Random(1)
    for title, (prior, (dev, test)) in (("ABCD", study(one(d["train"]), one(d["dev"]), one(d["test"]))),
                                        ("MultiWOZ", study(*(load_multiwoz(multiwoz, k) for k in ("train", "dev", "test"))))):
        seen = {}
        score = lambda x: seen.setdefault(x, points(measure(test, prior, "hunchcard", x)).mean())
        past = {x: points(measure(dev, prior, "hunchcard", x)) for x in GRID}
        print(f"\n{title}, points as it comes: {score(FIXED):.2f}")
        for n in (10, 30, 100, 300):
            got = []
            for _ in range(40):
                rows = pick.sample(range(len(dev)), n)
                got.append(score(max(GRID, key=lambda x: past[x][rows].mean())))
            print(f"  tuned with {n:3} conversations: {np.mean(got):.2f} on average, {min(got):.2f} in the worst draw")


if __name__ == "__main__":
    main(*sys.argv[1:])
    how_many(*sys.argv[1:])
