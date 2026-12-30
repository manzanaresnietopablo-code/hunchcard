"""A cheap reader that is too sure of itself. Does Hunchcard learn not to believe it?

    python experiments/too_sure.py abcd/data/abcd_v1.1.json.gz multiwoz/data/MultiWOZ_2.2 Taskmaster/TM-2-2020/data

The classifier of the other tests says that a message leaves "no doubt" as soon as its favourite passes a level, which is too
soon. `obeys`: an assistant that does what it says. Up to 1,000 conversations in five random orders, without the first 100.
"""
import random
import sys

import numpy as np
import replication
from changing_needs import load_multiwoz
from customer_service import load as customers
from whole_conversations import points, study

from hunchcard import Experience, Reading, Step, Talk
from hunchcard.practice import rehearse


class Obeys:
    def __init__(self):
        self.done, self.no = [], set()

    def hear(self, r):
        self.no |= set(r.no)
        self.done = [k for k in self.done if k not in r.no]
        out = Step(act=[k for k in r.clear if k not in self.done and k not in self.no])
        self.done += out.act
        return out


class TooSure:
    def __init__(self, ai, usual, level):
        self.ai, self.usual, self.level = ai, usual, level

    def hear(self, r):
        if r.parts:
            p = {k: v * self.usual[k] for k, v in r.parts[0].items()}
            k = max(p, key=p.get)
            r = Reading(r.parts, clear=[k] if p[k] >= self.level * sum(p.values()) else [])
        return self.ai.hear(r)


def main(abcd, multiwoz, taskmaster):
    one = lambda people: [[(t, n) for t in m] for m, n in people]
    d, (learn, _, spoken) = customers(abcd), replication.load(taskmaster)
    print(f"{'':14}{'says it from':>13}{'':18}{'solved':>8}{'wrong per 100':>15}{'questions':>11}{'points':>8}")
    for title, (usual, (people,)) in (("ABCD", study(one(d["train"]), one(d["test"]))), ("MultiWOZ", study(load_multiwoz(multiwoz, "train"), load_multiwoz(multiwoz, "test"))),
                                      ("Taskmaster-2", study(one(learn), one(spoken)))):
        for level in (.3, .5, .7):
            for name in ("obeys", "Hunchcard", "with Experience"):
                rows = []
                for seed in range(5):
                    rng, e = random.Random(seed), Experience("a")
                    for i, (m, g) in enumerate(rng.sample(people, min(1000, len(people)))):
                        ai = Obeys() if name == "obeys" else Talk(usual, usual=usual, experience=e if name != "Hunchcard" else None)
                        r = rehearse(TooSure(ai, usual, level), m, g, rng)
                        rows += [r] if i >= 100 else []
                r = np.array(rows, float)
                print(f"{title:14}{level:13.0%}   {name:15}{r[:, 0].mean():8.1%}{100 * r[:, 1].mean():15.1f}{r[:, 2].mean():11.2f}{points(r).mean():8.2f}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
