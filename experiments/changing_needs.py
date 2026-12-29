"""Customers change the subject. Should an agent keep adding up what they said before?

    git clone https://github.com/google-research-datasets/dstc8-schema-guided-dialogue sgd
    git clone https://github.com/declare-lab/MELD
    git clone https://github.com/declare-lab/RECCON
    git clone https://github.com/budzianowski/multiwoz
    git clone https://github.com/google-research-datasets/Taskmaster
    python experiments/changing_needs.py sgd MELD/data/MELD RECCON/data/original_annotation abcd/data/abcd_v1.1.json.gz \
        multiwoz/data/MultiWOZ_2.2 Taskmaster/TM-2-2020/data

SGD (Rastogi et al., 2020; CC BY-SA 4.0) has conversations with a simulated customer, written by people, in which most
customers move from one service to another: a restaurant, then a taxi. What each line needs is labelled. Services that
the reader never saw in training are left out. Settings are chosen with the dev part and measured on the test part.

The first idea, "notice changes", worked there and failed in ABCD, where needs do not change. The second one, "leak",
was chosen with the dev parts of both and then frozen at 0.03 (LEAK). MultiWOZ 2.2 (Budzianowski et al., 2018; MIT) and
Taskmaster-2 were not looked at before that. The SGD test part had been used once for the first idea.
"""
import json
import sys
from pathlib import Path

import numpy as np
from common import base_rates
from common import classifiers as six_readers
from customer_service import load as customers
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

LEAK = 0.03  # how likely a need is to change from one message to the next
WEIGHT, CAP = 0.7, 0.95  # what the library gives to one's own agents
NEW = {"INFORM_INTENT", "AFFIRM_INTENT"}


def load(folder, split, known=None):
    talks = []
    for f in sorted([*Path(folder).glob(f"{split}/dialogues_*.json"), *Path(folder).glob(f"{split}_*.json")]):
        for d in json.loads(f.read_text(encoding="utf-8")):
            lines = []
            for t in d["turns"]:
                frames = [f for f in t["frames"] if f["actions"]]
                if t["speaker"] == "USER" and frames:
                    new = [f for f in frames if NEW & {a["act"] for a in f["actions"]}]
                    lines.append((t["utterance"], (new or frames)[-1]["service"].split("_")[0]))
            if len(lines) > 1 and (known is None or all(n in known for _, n in lines)):
                talks.append(lines)
    return talks


def load_multiwoz(folder, split):
    talks = []
    for f in sorted([*Path(folder).glob(f"{split}/dialogues_*.json"), *Path(folder).glob(f"{split}_*.json")]):
        for d in json.loads(f.read_text(encoding="utf-8")):
            lines, before = [], set()
            for t in d["turns"]:
                now = [f["service"] for f in t["frames"] if f.get("state", {}).get("active_intent", "NONE") != "NONE"]
                if t["speaker"] == "USER" and now:
                    lines.append((t["utterance"], ([n for n in now if n not in before] or now)[-1]))
                    before = set(now)
            if len(lines) > 1:
                talks.append(lines)
    return talks


def reader(texts, y, k, everybody, **options):
    v = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, **options)
    m = LogisticRegression(C=2, max_iter=300).fit(v.fit_transform(texts), y)
    assert list(m.classes_) == list(range(k))

    def read(t):
        r = m.predict_proba(v.transform(t)) / everybody
        return np.clip(r / r.max(1, keepdims=True), 0.01, 1)
    return read


def follow(like, prior, how, x):
    """The belief after each message of one person."""
    past, out, b = np.zeros(len(prior)), [], prior
    for l in np.log(like) * WEIGHT:
        if how == "fade":
            past = past * x
        elif how == "notice" and len(out):  # is this message what we would expect if nothing had changed?
            same, changed = (1 - x) * (b * np.exp(l)).sum(), x * (prior * np.exp(l)).sum()
            past = past * same / (same + changed)
        elif how == "filter":  # the exact answer if the need may change at each step; a card cannot store it
            past = np.log((1 - x) * b + x * prior) - np.log(prior)
        elif how == "leak" and len(out):  # shrink the past until the favourite is as likely as the filter says
            top = b.argmax()
            goal, low, high = (1 - x) * b[top] + x * prior[top], 0.0, 1.0
            for _ in range(40 if goal < b[top] else 0):
                mid = (low + high) / 2
                q = prior * np.exp(mid * (past - past.max()))
                low, high = (mid, high) if q[top] / q.sum() < goal else (low, mid)
            past = past * high
        past = past + l
        b = prior * np.exp(past - past.max())
        b = b / b.sum()
        out.append(b)
    return np.array(out)


def cap(b):
    b, top = b.copy(), b.argmax(1)
    p, i = b[np.arange(len(b)), top], np.arange(len(b))
    over = p > CAP
    b[over] *= ((1 - CAP) / (1 - p[over]).clip(1e-12))[:, None]
    b[i[over], top[over]] = CAP
    return b


def run(talks, prior, how, x):
    """talks: (likelihoods, answers). Lines after the first one of each conversation."""
    right, false, loss, scene, moved = [], [], [], [], []
    for i, (like, y) in enumerate(talks):
        b, y = cap(follow(like, prior, how, x))[1:], np.array(y)
        r = b.argmax(1) == y[1:]
        right += list(r)
        false += list((b.max(1) > 0.9) & ~r)
        loss += list(-np.log(np.maximum(b[np.arange(len(b)), y[1:]], 1e-9)))
        scene += [i] * len(b)
        moved += list(y[1:] != y[:-1])
    return dict(right=np.array(right, float), false=np.array(false, float), loss=np.array(loss), scene=np.array(scene), moved=np.array(moved))


def margin(d, scene):
    return 1.96 * (np.bincount(scene, d - d.mean()) ** 2).sum() ** 0.5 / len(d)


GRID = {"fade": [i / 10 for i in range(11)], "notice": [.001, .003, .01, .02, .05, .1, .2, .3, .5, .7, .9], "filter": [.001, .003, .01, .02, .05, .1, .2, .3, .5, .7, .9]}


def study(title, dev, test, prior):
    chosen = {h: min(g, key=lambda x: run(dev, prior, h, x)["loss"].mean()) for h, g in GRID.items()}
    ways = {"add everything up": ("fade", 1), "only the last message": ("fade", 0), f"fade {chosen['fade']}": ("fade", chosen["fade"]),
            f"notice changes, {chosen['notice']}": ("notice", chosen["notice"]), f"exact filter, {chosen['filter']}": ("filter", chosen["filter"])}
    got = {n: run(test, prior, *w) for n, w in ways.items()}
    base, fixed = got["add everything up"], got[f"fade {chosen['fade']}"]
    print(f"\n{title}: {len(base['loss'])} lines, {base['moved'].mean():.0%} right after a change\n{'':28}{'right':>8}{'after a change':>16}{'false certainty':>17}{'surprise':>10}   less than adding   less than fading")
    for n, g in got.items():
        a, b = base["loss"] - g["loss"], fixed["loss"] - g["loss"]
        print(f"{n:28}{g['right'].mean():8.1%}{g['right'][g['moved']].mean():16.1%}{g['false'].mean():17.1%}{g['loss'].mean():10.3f}   {a.mean():+.3f} ±{margin(a, g['scene']):.3f}   {b.mean():+.3f} ±{margin(b, g['scene']):.3f}")
    return chosen


def confirm(title, talks, prior):
    got = {"add everything up": run(talks, prior, "fade", 1), f"leak {LEAK}": run(talks, prior, "leak", LEAK)}
    a, b = got.values()
    d, e = a["loss"] - b["loss"], b["right"] - a["right"]
    print(f"\n{title}: {len(d)} lines, {a['moved'].mean():.0%} right after a change")
    for n, g in got.items():
        print(f"  {n:20} right {g['right'].mean():.1%}, right after a change {g['right'][g['moved']].mean():.1%}, false certainty {g['false'].mean():.1%}, surprise {g['loss'].mean():.3f}")
    print(f"  gain: right {e.mean():+.1%} ±{margin(e, a['scene']):.1%}, surprise {d.mean():+.3f} ±{margin(d, a['scene']):.3f}")


def steady(title, train, test):
    """Conversations with a single need: how much is lost by the end."""
    kinds = sorted({n for _, n in train})
    p, like, at, got = base_rates(train, kinds), six_readers(train, [t for m, _ in test for t in m], kinds, ngram_range=(1, 2))[0], 0, {1: [], 0: []}
    for m, n in test:
        for adding in got:
            b = cap(follow(like[at:at + len(m)], p, *(("fade", 1) if adding else ("leak", LEAK))))[-1]
            got[adding].append((kinds[b.argmax()] == n, b.max() > 0.9 and kinds[b.argmax()] != n, -np.log(max(b[kinds.index(n)], 1e-9))))
        at += len(m)
    a, b = (np.array(got[k], float) for k in (1, 0))
    print(f"\n{title}: {len(a)} conversations with one need, at the end\n  add everything up: right {a[:, 0].mean():.1%}, false certainty {a[:, 1].mean():.1%}, surprise {a[:, 2].mean():.3f}"
          f"\n  leak {LEAK}: right {b[:, 0].mean():.1%}, false certainty {b[:, 1].mean():.1%}, surprise {b[:, 2].mean():.3f}")


def split(read, talks):
    like, at = read([t for lines in talks for t, _ in lines]), np.cumsum([0] + [len(v) for v in talks])
    return [like[at[i]:at[i + 1]] for i in range(len(talks))]


def main(sgd, meld, reccon, abcd, multiwoz, taskmaster):
    train = load(sgd, "train")
    names = sorted({n for t in train for _, n in t})
    dev, test = load(sgd, "dev", names), load(sgd, "test", names)
    y = [names.index(n) for t in train for _, n in t]
    prior = np.bincount(y, minlength=len(names)) / len(y)
    read = reader([s for t in train for s, _ in t], y, len(names), prior)
    pack = lambda talks: list(zip(split(read, talks), [[names.index(n) for _, n in t] for t in talks]))
    need = study("SGD, what the customer needs", pack(dev), pack(test), prior)

    # control: in ABCD the need never changes
    data = customers(abcd)
    kinds = sorted({n for _, n in data["train"]})
    p, like, at = base_rates(data["train"], kinds), six_readers(data["train"], [t for m, _ in data["test"] for t in m], kinds, ngram_range=(1, 2))[0], 0
    right = {}
    for m, n in data["test"]:
        for title, how, x in (("adding everything", "fade", 1), (f"fade {need['fade']}", "fade", need["fade"]), (f"notice changes, {need['notice']}", "notice", need["notice"])):
            right.setdefault(title, []).append(kinds[follow(like[at:at + len(m)], p, how, x)[-1].argmax()] == n)
        at += len(m)
    print("\nABCD, where the need never changes, at the end of the conversation: " + ", ".join(f"{k} {np.mean(v):.1%}" for k, v in right.items()))

    print(f"\n--- the second idea, frozen at {LEAK} ---")
    confirm("SGD", pack(test), prior)
    old = load_multiwoz(multiwoz, "train")
    kinds2 = sorted({n for t in old for _, n in t})
    y2 = [kinds2.index(n) for t in old for _, n in t]
    p2 = np.bincount(y2, minlength=len(kinds2)) / len(y2)
    read2, fresh = reader([s for t in old for s, _ in t], y2, len(kinds2), p2), [t for t in load_multiwoz(multiwoz, "test") if all(n in kinds2 for _, n in t)]
    confirm("MultiWOZ", list(zip(split(read2, fresh), [[kinds2.index(n) for _, n in t] for t in fresh])), p2)
    steady("ABCD", data["train"], data["test"])
    import replication
    learn, _, spoken = replication.load(taskmaster)
    steady("Taskmaster-2", learn, spoken)
    print("\n--- feelings ---")

    # feelings
    from changing_feelings import load_reccon
    from usual_self import load as series
    for title, sets in (("MELD, feelings", [series(meld, s) for s in ("train", "dev", "test")]), ("DailyDialog, feelings", [load_reccon(reccon, f"dailydialog_{s}") for s in ("train", "valid", "test")])):
        y = [r["y"] for r in sets[0]]
        q = np.bincount(y, minlength=7) / len(y)
        look = reader([r["text"] for r in sets[0]], y, 7, q, token_pattern=r"\w+|[!?.]+")
        parts = []
        for rows in sets[1:]:
            talks = {}
            for r in sorted(rows, key=lambda r: (r["talk"], r["n"])):
                talks.setdefault((r["talk"], r["who"]), []).append((r["text"], r["y"]))
            talks = [t for t in talks.values() if len(t) > 1]
            parts.append(list(zip(split(look, talks), [[n for _, n in t] for t in talks])))
        study(title, *parts, q)


if __name__ == "__main__":
    main(*sys.argv[1:])
