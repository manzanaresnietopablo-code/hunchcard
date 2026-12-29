"""How many past conversations does it take to tune Hunchcard?

    python experiments/how_much_data.py abcd/data/abcd_v1.1.json.gz

It tunes with conversations from the validation split and tests on the test split.
Customers bounce between four agents. Each size is repeated with 20 random samples.
"""
import random
import statistics as st
import sys

import numpy as np

from common import EVERYONE, FAR, base_rates, classifiers, reader, sizes
from customer_service import BOUNCED, load
from hunchcard import Claim, Evidence, Trust, decide


def claims(people, prior, read, names):
    out = []
    for i, (n, y) in enumerate(people):
        own = {}
        for a, chunk in enumerate(np.array_split(np.arange(n), 4)):
            c, like = Claim("need", prior, expires=FAR), read(a, i)
            for j in chunk:
                c.observe(Evidence(f"m{j}", f"ai-{a}", "message", dict(zip(names, map(float, like[j])))))
            own[a] = c
        card = own[0]
        for a in BOUNCED[1:]:
            card = card.merge(own[a])
        out.append((card, y))
    return out


def main(path):
    data = load(path)
    train, dev, test = data["train"], data["dev"], data["test"]
    names = sorted({y for _, y in train})
    like = classifiers(train, [t for m, _ in dev + test for t in m], names, ngram_range=(1, 2))
    cut = sum(len(m) for m, _ in dev)
    prior = dict(zip(names, map(float, base_rates(train, names))))
    past, new = claims(sizes(dev), prior, reader(like[:, :cut], dev), names), claims(sizes(test), prior, reader(like[:, cut:], test), names)
    need = decide(0.5, harm=3).needed - 1e-12
    done = {}

    def score(sharpness):
        if sharpness not in done:
            t = Trust(known=EVERYONE, sharpness=sharpness)
            r = [(h == y, p) for (h, p), y in ((c.best(t), y) for c, y in new)]
            go = [ok for ok, p in r if p >= need]
            done[sharpness] = (len(go) / len(r), 1 - sum(go) / len(go))
        return done[sharpness]

    print("past conversations   sharpness          handled without asking   wrong among those")
    rng = random.Random(1)
    for n in (0, 10, 25, 50, 100, 200, 500, len(past)):
        s = [Trust(known=EVERYONE).tune(rng.sample(past, n)) for _ in range(20 if 0 < n < len(past) else 1)]
        h, w = zip(*map(score, s))
        print(f"{n:18}   {st.mean(s):4.2f} ({min(s):.2f}-{max(s):.2f})   {st.mean(h):6.1%} ({min(h):.0%}-{max(h):.0%})          {st.mean(w):5.1%} (at most {max(w):.1%})")


if __name__ == "__main__":
    main(sys.argv[1])
