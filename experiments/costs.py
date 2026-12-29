"""What each method costs when the bar for acting depends on the price of a mistake.

    python experiments/costs.py abcd/data/abcd_v1.1.json.gz

An agent acts when (1 - confidence) * mistake < question, and otherwise it asks.
A question costs 1. The customers bounce between four agents (case E of customer_service.py).
"""
import json
import sys

import numpy as np

from common import base_rates, classifiers, reader, sizes
from customer_service import BOUNCED, load, relay, tuned, whole_text


def curve(rows, bars):
    """Out of 1,000 customers: [handled, wrong] for each bar."""
    return [[round(1000 * float((rows[:, 1] >= b).mean()), 1), round(1000 * float(((rows[:, 1] >= b) & (rows[:, 0] == 0)).mean()), 1)] for b in bars]


def main(path):
    data = load(path)
    train, dev, test = data["train"], data["dev"], data["test"]
    names = sorted({y for _, y in train})
    like = classifiers(train, [t for m, _ in dev + test for t in m], names, ngram_range=(1, 2))
    cut = sum(len(m) for m, _ in dev)
    prior, d, t = dict(zip(names, map(float, base_rates(train, names)))), {}, {}
    fresh = relay(sizes(test), prior, reader(like[:, cut:], test), names, BOUNCED, t)
    relay(sizes(dev), prior, reader(like[:, :cut], dev), names, BOUNCED, d)
    after = tuned(d, t, sizes(dev), sizes(test), names)
    whole = np.array([(names[int(p.argmax())] == y, p.max()) for p, (_, y) in zip(whole_text(train, dev, test, names), test)], float)
    ratios = [1.5, 2, 3, 4, 5, 7, 10, 15, 20, 30, 50, 100]
    bars = [1 - 1 / r for r in ratios]
    out = {"ratios": ratios, "fresh": {}, "tuned": {}}
    for title, results in (("fresh", fresh), ("tuned", after)):
        print(f"\n{title}: cost per 1,000 customers, in questions, when a mistake costs as much as N questions")
        print(f"{'':12}" + "".join(f"{r:>8}" for r in ratios))
        for k in ("multiply", "average", "geometric", "cards", "whole text"):
            c = curve(whole if k == "whole text" else results[k], bars)
            out[title][k] = c
            print(f"{k:12}" + "".join(f"{1000 - h + w * r:8.0f}" for (h, w), r in zip(c, ratios)))
    return out


if __name__ == "__main__":
    result = main(sys.argv[1])
    if len(sys.argv) > 2:
        json.dump(result, open(sys.argv[2], "w"))
