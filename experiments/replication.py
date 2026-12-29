"""The same test with other data: Taskmaster-2 (Byrne et al., 2020; Google; CC BY 4.0).

    git clone https://github.com/google-research-datasets/Taskmaster
    python experiments/replication.py Taskmaster/TM-2-2020/data

Spoken conversations between two people: a customer with one of seven kinds of request
and an assistant. The kinds are easy to tell apart, so the classifiers only learn from
100 conversations of each kind, as in a company that is just starting.
"""
import json
import random
import sys
from pathlib import Path

from common import EVERYONE, base_rates, classifiers, margin, reader, show, sizes
from customer_service import BOUNCED, ONCE, business, handled_margin, relay, tuned, whole_text
from how_much_data import claims
from hunchcard import Trust, decide


def load(folder, seed=5):
    rng, train, rest = random.Random(seed), [], []
    for f in sorted(Path(folder).glob("*.json")):
        own = [([t for x in c["utterances"] if x["speaker"] == "USER" and len((t := x["text"]).split()) >= 2], f.stem) for c in json.loads(f.read_text(encoding="utf-8"))]
        own = [c for c in own if len(c[0]) >= 2]
        rng.shuffle(own)
        train += own[:100]
        rest += own[100:]
    rng.shuffle(train), rng.shuffle(rest)
    return train, rest[:1000], rest[1000:3000]


def main(folder):
    import numpy as np
    train, dev, test = load(folder)
    names = sorted({y for _, y in train})
    print(f"{len(test)} conversations, {np.mean([len(m) for m, _ in test]):.1f} customer messages each, {len(names)} kinds of request")
    like = classifiers(train, [t for m, _ in dev + test for t in m], names, ngram_range=(1, 2))
    cut = sum(len(m) for m, _ in dev)
    prior = dict(zip(names, map(float, base_rates(dev, names))))
    past, now = reader(like[:, :cut], dev), reader(like[:, cut:], test)
    whole = whole_text(train, dev, test, names)
    for route, title in ((ONCE, "passed through four agents"), (BOUNCED, "bouncing between them")):
        d, t = {}, {}
        fresh = relay(sizes(test), prior, now, names, route, t)
        relay(sizes(dev), prior, past, names, route, d)
        show(f"Out of the box, {title}", fresh)
        business(fresh)
        after = tuned(d, t, sizes(dev), sizes(test), names)
        after["whole text"] = np.array([(names[int(p.argmax())] == y, p.max(), sum((a - (h == y)) ** 2 for h, a in zip(names, p))) for p, (_, y) in zip(whole, test)], float)
        show(f"After tuning, {title}", after)
        print(*(f(after, "cards", k) for f in (margin, handled_margin) for k in ("multiply", "average", "geometric")), sep="\n")
        business(after)
    known = Trust(known=EVERYONE)
    known.tune(claims(sizes(dev)[:100], prior, past, names))
    r = [(h == y, p) for (h, p), y in ((c.best(known), y) for c, y in claims(sizes(test), prior, now, names))]
    go = [ok for ok, p in r if p >= decide(0.5, harm=3).needed - 1e-12]
    print(f"\nTrust.tune with 100 past conversations: sharpness {known.sharpness:.2f}, {len(go) / len(r):.1%} handled, {1 - sum(go) / len(go):.1%} wrong among those")


if __name__ == "__main__":
    main(sys.argv[1])
