"""Some customers need more than one thing. Can a card hold several needs?

    python experiments/several_needs.py sgd multiwoz/data/MultiWOZ_2.2 abcd/data/abcd_v1.1.json.gz Taskmaster/TM-2-2020/data

(See changing_needs.py for the data.) At the end of each conversation: which things has this person needed?
    one need         the card with a single claim, its favourite
    one need, wide   the same card, every need above a bar
    message by message   every need that some message supports above a bar, with no memory. The serious rival
    yes or no        a claim per need. A message about something else says little against it
Everything is chosen with the dev part of SGD to get the best F1, and measured once on the rest.
"""
import sys

import numpy as np
import replication
from changing_needs import LEAK, cap, follow, load, load_multiwoz, reader, split
from common import base_rates
from common import classifiers as six_readers
from customer_service import load as customers

WEIGHT = 0.7


def yes_or_no(like, prior, share, start):
    """Probability that each need is among this person's needs. A message is about this need with probability `share`."""
    out = []
    for k in range(len(prior)):
        rest = np.delete(like, k, 1) @ (np.delete(prior, k) / (1 - prior[k]))  # how expected the message is if it is about something else
        move = WEIGHT * np.log(share * like[:, k] / rest + 1 - share).sum()
        out.append(1 / (1 + (1 - start) / start * np.exp(-move)))
    return np.array(out)


def guesses(like, prior, way, x):
    """The set of needs, never empty."""
    if way == "one need":
        p, bar = follow(like, prior, "leak", LEAK)[-1], 2
    elif way == "one need, wide":
        p, bar = follow(like, prior, "leak", LEAK)[-1], x[0]
    elif way == "message by message":
        q = like * prior
        p, bar = (q / q.sum(1, keepdims=True)).max(0), x[0]
    else:
        p, bar = yes_or_no(like, prior, x[1], x[2]), x[0]
    return {int(p.argmax()), *np.flatnonzero(p >= bar).tolist()}


def measure(people, prior, way, x=None):
    rows = []
    for like, truth in people:
        g = guesses(like, prior, way, x)
        rows.append((2 * len(g & truth) / (len(g) + len(truth)), g == truth, len(g - truth), len(truth - g)))
    return np.array(rows, float)


BARS = [.3, .4, .5, .6, .7, .8, .9, .95, .98]
GRID = {"one need": [None], "one need, wide": [(b,) for b in (.02, .05, .1, .15, .2, .3, .4)], "message by message": [(b,) for b in BARS],
        "yes or no": [(b, s, t) for b in BARS for s in (.3, .5, .7, .9) for t in (.05, .1, .2)]}


def table(title, people, prior, chosen):
    got = {w: measure(people, prior, w, chosen[w]) for w in GRID}
    ours = got["yes or no"]
    print(f"\n{title}: {len(people)} conversations, {np.mean([len(t) for _, t in people]):.1f} needs each\n{'':22}{'F1':>7}{'all exact':>11}{'invented per 100':>18}{'missed per 100':>16}   F1, yes or no is better by")
    for w, r in got.items():
        d = ours[:, 0] - r[:, 0]
        print(f"{w:22}{r[:, 0].mean():7.3f}{r[:, 1].mean():11.1%}{100 * r[:, 2].mean():18.1f}{100 * r[:, 3].mean():16.1f}   {d.mean():+.3f} ±{1.96 * d.std() / len(d) ** .5:.3f}")


def main(sgd, multiwoz, abcd, taskmaster):
    def study(train, *tests):
        names = sorted({n for t in train for _, n in t})
        y = [names.index(n) for t in train for _, n in t]
        prior = np.bincount(y, minlength=len(names)) / len(y)
        read, out = reader([s for t in train for s, _ in t], y, len(names), prior), []
        for talks in tests:
            talks = [t for t in talks if all(n in names for _, n in t)]
            out.append(list(zip(split(read, talks), [{names.index(n) for _, n in t} for t in talks])))
        return prior, out

    prior, (dev, test) = study(load(sgd, "train"), load(sgd, "dev"), load(sgd, "test"))
    chosen = {w: max(g, key=lambda x: measure(dev, prior, w, x)[:, 0].mean()) for w, g in GRID.items()}
    print("chosen with SGD dev:", {w: x for w, x in chosen.items() if x})
    table("SGD", test, prior, chosen)
    prior, (fresh,) = study(load_multiwoz(multiwoz, "train"), load_multiwoz(multiwoz, "test"))
    table("MultiWOZ", fresh, prior, chosen)
    d, (learn, _, spoken) = customers(abcd), replication.load(taskmaster)
    for title, train, test in (("ABCD, one need", d["train"], d["test"]), ("Taskmaster-2, one need", learn, spoken)):
        kinds = sorted({n for _, n in train})
        like, at, people = six_readers(train, [t for m, _ in test for t in m], kinds, ngram_range=(1, 2))[0], 0, []
        for m, n in test:
            people.append((like[at:at + len(m)], {kinds.index(n)}))
            at += len(m)
        table(title, people, base_rates(train, kinds), chosen)


if __name__ == "__main__":
    main(*sys.argv[1:])
