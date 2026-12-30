"""When does advice help someone who is having a hard time? Real support conversations, rated by the person who asked for help.

    git clone https://github.com/thu-coai/Emotional-Support-Conversation
    python experiments/listen_or_advise.py Emotional-Support-Conversation

ESConv (Liu et al., 2021; for research use only, so nothing of it is included or used to train anything): 1,300 chats in English
between two people who were paid to take part, one with a real problem and one trained to help, and 196 that went badly. The
person with the problem gave from 1 to 5 stars after every couple of answers. The kind of each answer is labelled.

The hypotheses were written before looking at the stars. Stars are compared with the average of the same conversation, so that
generous people do not count more. Half of the conversations were for looking and the other half for checking.
"""
import json
import sys
from pathlib import Path

import numpy as np

HEARD = {"Reflection of feelings", "Restatement or Paraphrasing", "Affirmation and Reassurance"}
ADVICE = "Providing Suggestions"
SAD, WORRIED = {"anger", "sadness", "depression", "disgust"}, {"anxiety", "fear", "nervousness"}


def ratings(d, i):
    """One row for each time they gave stars: what the helper had just done, where, and what had been done before."""
    rows, now, before, n = [], [], [], len(d["dialog"])
    for at, t in enumerate(d["dialog"]):
        if t["speaker"] == "supporter":
            now.append(t["annotation"].get("strategy", "Others"))
        elif "feedback" in t["annotation"]:
            if now:
                rows.append(dict(talk=i, stars=float(t["annotation"]["feedback"]), at=at / n, now=set(now), heard=sum(s in HEARD for s in before), feeling=d["emotion_type"]))
            before, now = before + now, []
    mean = np.mean([r["stars"] for r in rows]) if rows else 0
    return [{**r, "more": r["stars"] - mean} for r in rows]


def gap(rows, a, b, seed=0, draws=4000):
    """Average of a minus average of b, with a margin that takes whole conversations at random."""
    ids = sorted({r["talk"] for r in rows})
    at = {t: k for k, t in enumerate(ids)}
    s = np.zeros((len(ids), 4))
    for r in rows:
        for j, f in ((0, a), (2, b)):
            if f(r):
                s[at[r["talk"]], j] += r["more"]
                s[at[r["talk"]], j + 1] += 1
    pick = np.random.default_rng(seed).integers(0, len(ids), (draws, len(ids)))
    d = np.array([(x := s[p].sum(0))[0] / x[1] - x[2] / x[3] for p in pick])
    t = s.sum(0)
    return f"{t[0] / t[1]:+.3f} against {t[2] / t[3]:+.3f}: {t[0] / t[1] - t[2] / t[3]:+.3f} [{np.quantile(d, .025):+.3f}, {np.quantile(d, .975):+.3f}]  ({t[1]:.0f} and {t[3]:.0f} ratings)"


advice, early = (lambda r: ADVICE in r["now"]), (lambda r: r["at"] < 1 / 3)
TESTS = {
    "H1a early: advice against anything else": (lambda r: advice(r) and early(r), lambda r: not advice(r) and early(r)),
    "H1b later: advice against anything else": (lambda r: advice(r) and not early(r), lambda r: not advice(r) and not early(r)),
    "H2 advice after being heard twice, against before": (lambda r: advice(r) and r["heard"] >= 2, lambda r: advice(r) and r["heard"] < 2),
    "H2b the same moment (second third)": (lambda r: advice(r) and r["heard"] >= 2 and 1 / 3 <= r["at"] < 2 / 3, lambda r: advice(r) and r["heard"] < 2 and 1 / 3 <= r["at"] < 2 / 3),
    "H3 early: only questions against advice": (lambda r: r["now"] == {"Question"} and early(r), lambda r: advice(r) and early(r)),
    "H4a angry or sad: advice against the rest": (lambda r: advice(r) and r["feeling"] in SAD, lambda r: not advice(r) and r["feeling"] in SAD),
    "H4b worried: advice against the rest": (lambda r: advice(r) and r["feeling"] in WORRIED, lambda r: not advice(r) and r["feeling"] in WORRIED),
}


def same_moment(rows):
    """Written after looking: is it being heard, or only that the conversation is further on? Tenth by tenth, all the conversations."""
    middle = lambda r: 1 / 3 <= r["at"] < 2 / 3
    print("\nBeing heard at least twice before, in the second third of the conversation (all 1,300; this was not planned)")
    print(f"  {'advice':52}{gap(rows, lambda r: advice(r) and middle(r) and r['heard'] >= 2, lambda r: advice(r) and middle(r) and r['heard'] < 2)}")
    print(f"  {'anything else':52}{gap(rows, lambda r: not advice(r) and middle(r) and r['heard'] >= 2, lambda r: not advice(r) and middle(r) and r['heard'] < 2)}")


def whole(good, bad):
    """Whole conversations: how much better they felt, by how they were helped. Only a correlation."""
    kinds = lambda d: [t["annotation"].get("strategy", "Others") for t in d["dialog"] if t["speaker"] in ("supporter", "listener")]
    print("\nWhole conversations               went well   went badly")
    for name, f in (("answers that are advice", lambda k: np.mean([s == ADVICE for s in k])), ("answers that show listening", lambda k: np.mean([s in HEARD for s in k])),
                    ("answers that are questions", lambda k: np.mean([s.startswith("Question") for s in k])), ("first advice, answer number", lambda k: k.index(ADVICE) + 1 if ADVICE in k else np.nan)):
        a, b = ([f(k) for d in x if (k := kinds(d))] for x in (good, bad))
        print(f"  {name:32}{np.nanmean(a):8.2f}{np.nanmean(b):13.2f}")


def main(folder):
    good, bad = (json.loads((Path(folder) / f).read_text(encoding="utf-8")) for f in ("ESConv.json", "FailedESConv.json"))
    order = np.random.default_rng(1).permutation(len(good))
    for title, part in (("Looking", order[:650]), ("Checking", order[650:])):
        rows = [r for i in part for r in ratings(good[i], int(i))]
        print(f"\n{title}: {len(part)} conversations, {len(rows)} ratings, {np.mean([r['stars'] for r in rows]):.2f} stars on average")
        for name, (a, b) in TESTS.items():
            print(f"  {name:52}{gap(rows, a, b)}")
        if title == "Looking":
            for s in sorted({s for r in rows for s in r["now"]}):
                print(f"    {s:30}" + "".join(f"{np.mean([r['more'] for r in rows if s in r['now'] and lo <= r['at'] < hi] or [0]):+8.3f}" for lo, hi in ((0, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 1.1))) + "   beginning, middle, end")
    same_moment([r for i, d in enumerate(good) for r in ratings(d, i)])
    whole(good, bad)


if __name__ == "__main__":
    main(*sys.argv[1:])
