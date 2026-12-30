"""A cheap reader first, and the dear one only when there is doubt. How much is lost, and how many messages does it save?

    python experiments/cheap_first.py abcd/data/abcd_v1.1.json.gz multiwoz/data/MultiWOZ_2.2

The dear reader is Claude Opus 5.6, with the readings of claude_alone.py: 70 conversations of ABCD and 20 of MultiWOZ that it
read without seeing the answers. The cheap one is the classifier of the other tests, which costs almost nothing. It has learned
how far to believe itself with 300 conversations of the dev part. The other cheap one is a real language model of 98 MB,
SmolLM2-135M, which has not been trained for this nor learned anything (small_model.py). The answers of the customers are
simulated, 100 times each.
"""
import json
import random
import sys
from pathlib import Path

import numpy as np
from changing_needs import load_multiwoz
from claude_alone import ABCD, WOZ, With
from customer_service import load as customers
from whole_conversations import study

from hunchcard import Experience, Reading, Talk, Trust
from hunchcard.practice import rehearse


class Two:
    """Reads by position: `cheap` and `dear` give a reading for each message of this conversation."""

    def __init__(self, usual, cheap, dear, experience, way):
        self.talk = Talk(usual, usual=usual, experience=experience, experts={"dear": None})
        self.cheap, self.dear, self.way, self.calls = cheap, dear, way, 0

    def hear(self, r):
        if not r.parts:
            return self.talk.hear(r)
        at = r.parts[0]["at"]
        if self.way != "dear":
            r = Reading([self.cheap[at]])
            if self.way == "cheap" or not self.talk.doubts(r):
                return self.talk.hear(r)
        self.calls += 1
        like, clear = self.dear.read.get(at, (self.dear.flat, []))
        return self.talk.hear(Reading([{k: like.get(k, .01) for k in self.talk.needs}], clear=clear), "dear")


def learn(people, usual, seed=0):
    e, rng = Experience("cheap"), random.Random(seed)
    for m, g in rng.sample(people, min(300, len(people))):
        rehearse(Talk(usual, usual=usual, experience=e), m, g, rng)
    return e


def table(title, talks, reps=100):
    """talks: (cheap readings, dear reader text, letters, goals, usual, experience)."""
    points = lambda r: r[:, 0] - 3 * r[:, 1] - .3 * r[:, 2]
    print(f"\n{title}: {len(talks)} conversations, {sum(len(t[0]) for t in talks)} messages\n{'':24}{'solved':>8}{'wrong per 100':>15}{'questions':>11}{'points':>8}{'read by the dear one':>22}   against the dear one")
    got = {}
    for name, way in (("only the cheap one", "cheap"), ("the cheap one first", "both"), ("only the dear one", "dear")):
        rows, calls = [], 0
        for n, (cheap, dear, letters, goals, usual, e) in enumerate(talks):
            one = []
            for k in range(reps):
                ai = Two(usual, cheap, With(dear, letters, "*!"), Experience.from_dict(e.to_dict()), way)
                one.append(rehearse(ai, [{"at": j} for j in range(len(cheap))], goals, random.Random(1000 * n + k)))
                calls += ai.calls
            rows.append(np.mean(one, 0))
        got[name] = np.array(rows), calls / reps / sum(len(t[0]) for t in talks)
    for name, (r, share) in got.items():
        d = points(r) - points(got["only the dear one"][0])
        print(f"{name:24}{r[:, 0].mean():8.1%}{100 * r[:, 1].mean():15.1f}{r[:, 2].mean():11.2f}{points(r).mean():8.2f}{share:22.0%}   {d.mean():+.2f} ±{1.96 * d.std() / len(d) ** .5:.2f}")


def blind():
    """Which conversations Claude read: (set, position, its reading)."""
    d = json.loads((Path(__file__).parent / "claude_readings.json").read_text(encoding="utf-8"))
    a, b = d["first"], d["second"]
    return ([("abcd", i, a["reader"][str(n)]) for n, i in enumerate(a["abcd"])] + [("abcd", i, b["reader"][str(n)]) for n, i in enumerate(b["abcd"])],
            [("woz", i, b["reader"][str(30 + n)]) for n, i in enumerate(b["multiwoz"])])


def main(abcd, multiwoz):
    one = lambda people: [[(t, n) for t in m] for m, n in people]
    d = customers(abcd)
    for title, letters, picked, (usual, (dev, test)) in (("ABCD", ABCD, blind()[0], study(one(d["train"]), one(d["dev"]), one(d["test"]))),
                                                          ("MultiWOZ", WOZ, blind()[1], study(load_multiwoz(multiwoz, "train"), load_multiwoz(multiwoz, "dev"), load_multiwoz(multiwoz, "test")))):
        e = learn(dev, usual)
        tiny = json.loads((Path(__file__).parent / "small_model_readings.json").read_text(encoding="utf-8"))
        table(title + ", trained classifier first", [(test[i][0], text, letters, test[i][1], usual, e) for _, i, text in picked])
        names, flat = tiny["needs"][title.lower()], {k: 1.0 for k in tiny["needs"][title.lower()]}
        table(title + ", SmolLM2 first", [([{k: max(.01, float(np.exp(.3 * v))) for k, v in zip(names, m)} for m in talk], text, letters, test[i][1], flat, Experience("tiny"))
                                          for talk, (_, i, text) in zip(tiny[title.lower()], picked)])


if __name__ == "__main__":
    main(*sys.argv[1:])
