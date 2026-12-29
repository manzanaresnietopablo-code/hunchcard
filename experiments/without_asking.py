"""How far can an agent get without asking? Two ways: listen longer, or act in a way that suits the two likeliest needs.

    python experiments/without_asking.py abcd/data/abcd_v1.1.json.gz

One agent team follows each customer from the first message. It is tuned on past conversations.
"""
import sys

import numpy as np

from common import EVERYONE, FAR, base_rates, classifiers, reader
from customer_service import load
from hunchcard import Claim, Evidence, Trust, decide


def steps(data, prior, read, names):
    for i, (messages, y) in enumerate(data):
        like, c, out = read(0, i), Claim("need", prior, expires=FAR), []
        for j in range(len(messages)):
            c.observe(Evidence(f"m{j}", "ai-0", "message", dict(zip(names, map(float, like[j])))))
            out.append(Claim("need", prior, list(c.evidence), expires=FAR))
        yield out, y


def main(path):
    data = load(path)
    train, dev, test = data["train"], data["dev"], data["test"]
    names = sorted({y for _, y in train})
    like = classifiers(train, [t for m, _ in dev + test for t in m], names, ngram_range=(1, 2))
    cut = sum(len(m) for m, _ in dev)
    prior = dict(zip(names, map(float, base_rates(train, names))))
    trust, need = Trust(known=EVERYONE), decide(0.5, harm=3).needed - 1e-12
    trust.tune([(s[-1], y) for s, y in steps(dev, prior, reader(like[:, :cut], dev), names)])
    people = [([sorted(c.belief(trust).items(), key=lambda x: -x[1]) for c in s], y) for s, y in steps(test, prior, reader(like[:, cut:], test), names)]
    print("messages heard   sure of one need   wrong   sure of one or two   wrong")
    for k in (1, 2, 3, 4, 5, 6, 8, 99):
        row = []
        for n in (1, 2):
            done = wrong = 0
            for beliefs, y in people:
                for b in beliefs[:k]:  # act at the first moment it is sure enough
                    if sum(p for _, p in b[:n]) >= need:
                        done += 1
                        wrong += y not in [h for h, _ in b[:n]]
                        break
            row += [done / len(people), wrong / max(done, 1)]
        print(f"{'all' if k == 99 else k:>14}   {row[0]:16.1%}   {row[1]:5.1%}   {row[2]:18.1%}   {row[3]:5.1%}")


if __name__ == "__main__":
    main(sys.argv[1])
