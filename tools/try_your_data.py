"""Would Hunchcard help with YOUR conversations? Find out on your own computer. Nothing is sent anywhere.

    pip install hunchcard scikit-learn
    python tools/try_your_data.py conversations.csv --harm 3

The file is a CSV in UTF-8 with one row per customer message, in order, and three columns:

    conversation,text,need
    1,"Hi, my parcel has not arrived",late delivery
    1,"It was due on Monday",late delivery
    2,"I was charged twice",wrong charge

`need` is what the customer really needed, as your team recorded it. Remove names and other personal data first,
and check that you are allowed to use the conversations for this.

It simulates a handoff: one agent reads the first half of each conversation and another the second half. It trains a
simple reader on some conversations and measures on others, five times, so every result is about conversations it had
not seen. A language model that knows your categories will usually read better than this reader.
"""
import argparse
import csv
import sys

import numpy as np

from hunchcard import Claim, Evidence, Trust, decide

FAR = "2999-01-01T00:00:00+00:00"
LEAST = 10  # conversations per need


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        if not {"conversation", "text", "need"} <= set(rows.fieldnames or []):
            sys.exit("The first line of the file must be: conversation,text,need")
        talks = {}
        for r in rows:
            if (r["text"] or "").strip() and (r["need"] or "").strip():
                talks.setdefault(r["conversation"], []).append((r["text"].strip(), r["need"].strip()))
    mixed = [k for k, v in talks.items() if len({n for _, n in v}) > 1]
    if mixed:
        sys.exit(f"Each conversation needs one need, the same in all its rows. Check conversation {mixed[0]!r}.")
    data = [([t for t, _ in v], v[0][1]) for v in talks.values() if len(v) >= 2]
    count = {}
    for _, n in data:
        count[n] = count.get(n, 0) + 1
    rare = sorted(n for n, c in count.items() if c < LEAST)
    data = [(m, n) for m, n in data if n not in rare]
    print(f"{len(talks)} conversations. {len(data)} can be used: at least two messages, and a need seen {LEAST} times or more.")
    if rare:
        print("Left out, too few examples: " + ", ".join(rare))
    if len(count) - len(rare) < 2:
        sys.exit(f"At least two different needs with {LEAST} conversations each are necessary.")
    return data


def train(data, names):
    """A simple reader of single messages, and another of whole conversations."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    def fit(texts, y):
        v = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"(?u)\b\w+\b")
        m = LogisticRegression(C=2, max_iter=500).fit(v.fit_transform(texts), y)
        return lambda t: m.predict_proba(v.transform(t))[:, [list(m.classes_).index(n) for n in names]]

    pairs = [(t, n) for m, n in data for t in m]
    one = fit([t for t, _ in pairs], [n for _, n in pairs])
    share = np.array([sum(n == k for _, n in pairs) for k in names]) / len(pairs)
    return lambda t: (r := one(t) / share) / r.max(1, keepdims=True), fit([" ".join(m) for m, _ in data], [n for _, n in data])


def claims(data, read, prior):
    """For each conversation: what the second agent knows alone, with the card of the first, and what the first one knew."""
    out = []
    for messages, need in data:
        like, half, pair = read(messages), len(messages) // 2, []
        for agent, span in (("first", range(half)), ("second", range(half, len(messages)))):
            c = Claim("need", prior, expires=FAR)
            for j in span:
                c.observe(Evidence(f"m{j}", agent, "message", {n: float(min(1, max(.01, p))) for n, p in zip(prior, like[j])}))
            pair.append(c)
        out.append((pair[1], pair[0].merge(pair[1]), need, pair[0]))
    return out


def sharpen(p, t):
    p = np.maximum(p, 1e-12) ** t
    return p / p.sum(1, keepdims=True)


def measure(data, harm, seed=0):
    from sklearn.model_selection import StratifiedKFold
    names = sorted({n for _, n in data})
    bar, y = decide(.5, harm=harm).needed - 1e-12, [n for _, n in data]
    result = {"Second agent, told nothing": [], "Second agent, with a Hunchcard": [], "Second agent, told a guess as a fact": [], "One agent that reads everything": []}
    for a, b in StratifiedKFold(5, shuffle=True, random_state=seed).split(y, y):
        rest, test = [data[i] for i in a], [data[i] for i in b]
        # a part that the reader does not see, to learn how sure to be
        fit, held = next(StratifiedKFold(4, shuffle=True, random_state=seed).split(rest, [n for _, n in rest]))
        fit, held = [rest[i] for i in fit], [rest[i] for i in held]
        read, whole = train(fit, names)
        prior = {n: float(sum(k == n for _, k in fit) / len(fit)) for n in names}
        past, now = claims(held, read, prior), claims(test, read, prior)
        for which, name in enumerate(list(result)[:2]):
            trust = Trust(known={"first", "second"})
            trust.tune([(c[which], c[2]) for c in past])
            result[name] += [(p >= bar, h == c[2], c[2]) for c in now for h, p in [c[which].best(trust)]]
        result["Second agent, told a guess as a fact"] += [(True, c[3].best()[0] == c[2], c[2]) for c in now]
        ph, pt = (whole([" ".join(m) for m, _ in d]) for d in (held, test))
        truth = [names.index(n) for _, n in held]
        t = min(np.arange(.2, 5, .1), key=lambda t: -np.log(sharpen(ph, t)[range(len(held)), truth]).sum())
        result["One agent that reads everything"] += [(p.max() >= bar, names[int(p.argmax())] == n, n) for p, (_, n) in zip(sharpen(pt, t), test)]
    return result


def spread(k, n):
    """Wilson interval, 95%."""
    if not n:
        return 0.0, 1.0
    z, p = 1.96, k / n
    mid, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * (p * (1 - p) / n + z * z / (4 * n * n)) ** .5 / (1 + z * z / n)
    return max(0.0, mid - half), min(1.0, mid + half)


def main(argv=None):
    p = argparse.ArgumentParser(description="Would Hunchcard help with your conversations?")
    p.add_argument("file")
    p.add_argument("--harm", type=float, default=3, help="how many times worse a mistake is than a success is good (3)")
    a = p.parse_args(argv)
    data = load(a.file)
    result = measure(data, a.harm)
    print(f"\nAn agent acts alone when it is at least {decide(.5, harm=a.harm).needed:.0%} sure. Otherwise it asks.\n\n{'':38}{'without asking':>16}{'(95% range)':>14}{'wrong, of those':>18}{'(95% range)':>14}")
    for name, rows in result.items():
        n, done = len(rows), [r for r in rows if r[0]]
        bad = sum(not r[1] for r in done)
        (l1, h1), (l2, h2) = spread(len(done), n), spread(bad, len(done))
        print(f"{name:38}{len(done) / n:16.0%}{f'{l1:.0%}-{h1:.0%}':>14}{f'{bad / len(done):.1%}' if done else '-':>18}{f'{l2:.0%}-{h2:.0%}' if done else '-':>14}")
    alone, card, *_ = result.values()
    more = np.array([int(c[0]) - int(s[0]) for s, c in zip(alone, card)])
    gain, m = more.mean() * 100, 196 * more.std() / len(more) ** .5
    print(f"\nWith the card, {gain:.0f} more of every 100 customers are handled without asking them again than if the second agent is told nothing (95% margin: {m:.0f}).")
    if gain - m <= 0:
        print("That is not a clear gain. With these conversations, this test does not show that Hunchcard helps.")
    if len(data) < 300:
        print("With fewer than 300 conversations, take this as a first impression.")
    print("If one agent can read everything, do that: it is simpler and usually better.")
    worst = sorted(((sum(r[1] for r in card if r[2] == n) / sum(r[2] == n for r in card), n) for n in {r[2] for r in card}))[:3]
    print("Hardest needs to guess: " + ", ".join(f"{n} ({v:.0%} right)" for v, n in worst))


if __name__ == "__main__":
    main()
