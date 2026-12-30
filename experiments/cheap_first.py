"""A cheap reader first, and the dear one only when there is doubt. How much is lost, and how many messages does it save?

    python experiments/cheap_first.py abcd/data/abcd_v1.1.json.gz multiwoz/data/MultiWOZ_2.2

The dear reader is Claude Opus 5.6: 90 conversations of ABCD and 50 of MultiWOZ that it read without seeing the answers. The
cheap ones are the classifier of the other tests and a real language model of 98 MB, SmolLM2-135M, which has not been trained
for this (small_model.py). Each time that the dear one reads, the cheap one learns how far to believe itself (Experience), and
2% of the messages without doubt are read by the dear one too. It starts from nothing, in 40 random orders.

"The new ones" (20 and 30) were read after everything was decided, to check it. When to call the dear one had been adjusted with
the dev parts, after seeing the others. The answers of the customers are simulated.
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

    def __init__(self, usual, cheap, dear, experience, way, rng=random):
        self.talk = Talk(usual, usual=usual, experience=experience, experts={"dear": None})
        self.cheap, self.dear, self.way, self.rng, self.calls = cheap, dear, way, rng, 0

    def hear(self, r):
        if not r.parts:
            return self.talk.hear(r)
        at = r.parts[0]["at"]
        if self.way != "dear":
            r = Reading([self.cheap[at]])
            if self.way == "cheap" or not self.talk.doubts(r) and self.rng.random() >= .02:
                return self.talk.hear(r)
        self.calls += 1
        like, clear = self.dear.read.get(at, (self.dear.flat, []))
        return self.talk.hear(Reading([{k: like.get(k, .01) for k in self.talk.needs}], clear=clear), "dear")


def table(title, usual, letters, talks, orders=40):
    """talks: (cheap readings, dear reader text, goals). Each order starts from nothing: what is learned, it learns on the way."""
    points = lambda r: r[..., 0] - 3 * r[..., 1] - .3 * r[..., 2]
    messages = sum(len(t[0]) for t in talks)
    print(f"\n{title}: {len(talks)} conversations, {messages} messages\n{'':24}{'solved':>8}{'wrong per 100':>15}{'questions':>11}{'points':>8}{'read by the dear one':>22}   against the dear one")
    got = {}
    for name, way in (("only the cheap one", "cheap"), ("the cheap one first", "both"), ("only the dear one", "dear")):
        rows, calls = np.zeros((orders, len(talks), 5)), 0
        for k in range(orders):
            rng, e = random.Random(k), Experience("cheap")
            for n in rng.sample(range(len(talks)), len(talks)):
                cheap, dear, goals = talks[n]
                ai = Two(usual, cheap, With(dear, letters, "*!"), e, way, rng)
                rows[k, n] = rehearse(ai, [{"at": j} for j in range(len(cheap))], goals, rng)
                calls += ai.calls
        got[name] = rows, calls / orders / messages
    for name, (r, share) in got.items():
        d = (points(r) - points(got["only the dear one"][0])).mean(0)
        m = r.mean((0, 1))
        print(f"{name:24}{m[0]:8.1%}{100 * m[1]:15.1f}{m[2]:11.2f}{points(r).mean():8.2f}{share:22.0%}   {d.mean():+.2f} ±{1.96 * d.std() / len(d) ** .5:.2f}")


def main(abcd, multiwoz):
    one = lambda people: [[(t, n) for t in m] for m, n in people]
    here = Path(__file__).parent
    dear, tiny = (json.loads((here / f).read_text(encoding="utf-8")) for f in ("claude_readings.json", "small_model_readings.json"))
    d = customers(abcd)
    sets = {"ABCD": (ABCD, study(one(d["train"]), one(d["test"])), [("first", 0), ("second", 0), ("third", 0)]),
            "MultiWOZ": (WOZ, study(load_multiwoz(multiwoz, "train"), load_multiwoz(multiwoz, "test")), [("second", 30), ("third", 20)])}
    for title, (letters, (usual, (test,)), parts) in sets.items():
        key, names = title.lower(), tiny["needs"][title.lower()]
        small = iter(tiny[key])
        talks = {part: [(test[i][0], dear[part]["reader"][str(skip + n)], test[i][1], [{k: max(.01, float(np.exp(.3 * v))) for k, v in zip(names, m)} for m in next(small)])
                        for n, i in enumerate(dear[part][key])] for part, skip in parts}
        for what, picked in (("the new ones", talks["third"]), ("the ones used to adjust it", [t for p, _ in parts[:-1] for t in talks[p]])):
            table(f"{title}, {what}, trained classifier first", usual, letters, [t[:3] for t in picked])
            table(f"{title}, {what}, SmolLM2 first", dict.fromkeys(names, 1.0), letters, [(t[3], t[1], t[2]) for t in picked])


if __name__ == "__main__":
    main(*sys.argv[1:])
