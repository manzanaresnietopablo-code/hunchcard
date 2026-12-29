"""What does the customer need? Hunchcard with real customer service conversations.

    pip install scikit-learn
    git clone https://github.com/asappresearch/abcd
    python experiments/customer_service.py abcd/data/abcd_v1.1.json.gz

ABCD (Chen et al., 2021; MIT licence) has chats between two people: one plays a
customer with a given problem and the other is the agent. The agents here only see the
customer's messages and must find which of ten problems it is.
"""
import gzip
import json
import sys
import warnings
from pathlib import Path

import numpy as np

from common import EVERYONE, FAR, FULL, base_rates, classifiers, compare, margin, norm, reader, show, sizes, vec
from hunchcard import Claim, Evidence, Trust, decide

warnings.filterwarnings("ignore")


def load(path):
    with gzip.open(path, "rt") as f:
        raw = json.load(f)
    return {s: [(m, c["scenario"]["flow"]) for c in raw[s]
                if len(m := [t for who, t in c["original"] if who == "customer" and len(t.split()) >= 2]) >= 2] for s in ("train", "dev", "test")}


def whole_text(train, dev, test, names):
    """The strongest rival: one reader that receives everything the customer wrote, tuned on separate data to be as sure as it should."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    v = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    m = LogisticRegression(C=2, max_iter=400).fit(v.fit_transform([" ".join(t) for t, _ in train]), [names.index(y) for _, y in train])
    log = {k: m.predict_log_proba(v.transform([" ".join(t) for t, _ in d])) for k, d in (("dev", dev), ("test", test))}

    def sharpen(x, t):
        x = np.exp(t * (x - x.max(1, keepdims=True)))
        return x / x.sum(1, keepdims=True)

    y = [names.index(k) for _, k in dev]
    best = min(np.arange(0.5, 4, 0.1), key=lambda t: -np.log(sharpen(log["dev"], t)[range(len(y)), y]).sum())
    return sharpen(log["test"], best)


def tuned(dev, test, people_dev, people_test, names):
    """Give every method the same chance: tune how sure it is on separate conversations."""
    def sharpen(p, t):
        p = np.maximum(p, 1e-12) ** t
        return p / p.sum(1, keepdims=True)

    out, y = {}, [names.index(k) for _, k in people_dev]
    for k in dev:
        d, x = np.array(dev[k]), np.array(test[k])
        t = min(np.arange(0.1, 6, 0.1), key=lambda t: -np.log(np.maximum(sharpen(d, t)[range(len(y)), y], 1e-9)).sum())
        q = sharpen(x, t)
        out[k] = np.array([(names[int(p.argmax())] == h, p.max(), sum((a - (n == h)) ** 2 for n, a in zip(names, p))) for p, (_, h) in zip(q, people_test)], float)
    return out


def language_model(test, prior, names, group):
    """Conversations rated blind by a language model (see llm_readings.json)."""
    g = next(g for g in json.loads((Path(__file__).parent / "llm_readings.json").read_text())["groups"] if g["group"] == group)
    assert g["names"] == names
    people = {}
    for digits, (i, j) in zip(g["digits"], g["where"]):
        people.setdefault(i, {})[j] = np.clip([10 ** ((int(c) - 9) / 4.5) for c in digits], 0.01, 1)
    people = [(np.array([v[j] for j in range(len(v))]), test[i][1]) for i, v in sorted(people.items())]
    assert all(len(m) >= 2 for m, _ in people)
    size, read = [(len(m), y) for m, y in people], lambda a, i: people[i][0]
    talk = [compare(size, prior, read, names, seed=s) for s in range(20)]
    return {k: np.concatenate([t[k] for t in talk]) for k in talk[0]}, relay(size, dict(zip(names, map(float, prior))), read, names)


ONCE, BOUNCED = (0, 1, 2, 3), (0, 1, 0, 2, 1, 3, 2, 3)


def relay(people, prior, read, names, route=ONCE, beliefs=None):
    """The customer is passed between four agents. Each one reads its part, and the last to speak decides.

    When the customer bounces back to an agent, it adds what it already thought. The rivals:
      multiply: treat every opinion received as new evidence. Exactly right if nobody speaks twice
      average, geometric: every opinion received weighs the same
    """
    p0, team = vec(prior, names), Trust(known=EVERYONE)
    rows = {k: [] for k in ("last alone", "multiply", "average", "geometric", "cards")}
    for i, (n, y) in enumerate(people):
        like, own = read(0, i), {}
        for a, chunk in enumerate(np.array_split(np.arange(n), 4)):
            c, like = Claim("need", prior, expires=FAR), read(a, i)
            for j in chunk:
                c.observe(Evidence(f"m{j}", f"ai-{a}", "message", dict(zip(names, map(float, like[j])))))
            if len(chunk):
                own[a] = c
        said = [own[a] for a in route if a in own]
        card = said[0]
        for c in said[1:]:
            card = card.merge(c)
        opinions = np.array([vec(c.belief(FULL), names) for c in said])
        logs = np.log(np.maximum(opinions, 1e-12))
        mult = (logs - np.log(p0)).sum(0) + np.log(p0)
        q = {"last alone": opinions[-1], "multiply": norm(np.exp(mult - mult.max())), "average": opinions.mean(0),
             "geometric": norm(np.exp(logs.mean(0))), "cards": vec(card.belief(team), names)}
        for k, x in q.items():
            if beliefs is not None:
                beliefs.setdefault(k, []).append(x)
            rows[k].append((names[int(x.argmax())] == y, x.max(), sum((v - (h == y)) ** 2 for h, v in zip(names, x))))
    return {k: np.array(v, float) for k, v in rows.items()}


def business(results, harm=3):
    print(f"\n{'':12}{'handled without asking':>24}{'wrong among those':>20}{'wrong per 1,000 customers':>28}")
    need = decide(0.5, harm=harm).needed - 1e-12
    for k, r in results.items():
        go = r[:, 1] >= need
        wrong = (go & (r[:, 0] == 0)).mean()
        print(f"{k:12}{go.mean():24.1%}{wrong / max(go.mean(), 1e-9):20.1%}{1000 * wrong:28.0f}")


def handled_margin(results, a, b, harm=3):
    need = decide(0.5, harm=harm).needed - 1e-12
    d = (results[a][:, 1] >= need).astype(float) - (results[b][:, 1] >= need)
    return f"handled, {a} - {b}: {d.mean():+.1%} ± {1.96 * d.std() / len(d) ** 0.5:.1%}"


def main(path):
    data = load(path)
    train, test = data["train"], data["test"]
    names = sorted({y for _, y in train})
    print(f"{len(test)} conversations, {np.mean([len(m) for m, _ in test]):.1f} customer messages each, {len(names)} possible problems")
    dev = data["dev"]
    like = classifiers(train, [t for m, _ in dev + test for t in m], names, ngram_range=(1, 2))
    cut = sum(len(m) for m, _ in dev)
    prior, read, read_dev = base_rates(train, names), reader(like[:, cut:], test), reader(like[:, :cut], dev)
    talk, talk_dev = {}, {}
    r = compare(sizes(test), prior, read, names, beliefs=talk)
    compare(sizes(dev), prior, read_dev, names, beliefs=talk_dev)

    whole = whole_text(train, data["dev"], test, names)
    r["whole text"] = np.array([(names[int(p.argmax())] == y, p.max(), sum((a - (h == y)) ** 2 for h, a in zip(names, p))) for p, (_, y) in zip(whole, test)], float)
    show("A. Six agents, two messages each, five rounds of talk", r)
    print(*(margin(r, "cards", k) for k in ("partial", "average", "geometric", "whole text")), sep="\n")
    business(r)

    r2 = tuned(talk_dev, talk, sizes(dev), sizes(test), names)
    show("A2. The same, after tuning how sure each method is on separate conversations", r2)
    print(*(f(r2, "cards, team", k) for f in (margin, handled_margin) for k in ("partial", "average", "geometric")), sep="\n")
    business(r2)

    p = dict(zip(names, map(float, prior)))
    for letter, route, title in (("B", ONCE, "the customer is passed through four agents"), ("E", BOUNCED, "the customer bounces between the four agents")):
        chain, chain_dev = {}, {}
        b = relay(sizes(test), p, read, names, route, chain)
        relay(sizes(dev), p, read_dev, names, route, chain_dev)
        show(f"{letter}. Relay: {title}", b)
        business(b)
        b2 = tuned(chain_dev, chain, sizes(dev), sizes(test), names)
        show(f"{letter}2. The same, after tuning every method", b2)
        print(*(f(b2, "cards", k) for f in (margin, handled_margin) for k in ("multiply", "average", "geometric")), sep="\n")
        business(b2)

    for group, title in ((4, "30 conversations, without the company's definitions"), (5, "40 other conversations, after reading its definitions")):
        c, d = language_model(test, prior, names, group)
        show(f"C. A language model, {title}. Six agents, 20 runs of talk", c)
        business(c)
        show(f"D. The same {title[:2]} conversations as a relay", d)
        business(d)


if __name__ == "__main__":
    main(sys.argv[1])
