"""One of the six agents lies. How often do the others end up very sure of something false?

    python experiments/attacks.py MoEL/empathetic-dialogue
"""
import math
import random
import sys
import warnings
from datetime import datetime, timedelta, timezone

import numpy as np

from common import AGENTS, EVERYONE, FEELINGS, FULL, ROUNDS, base_rates, classifiers, english, meet, norm, reader, sizes, start, vec
from hunchcard import CardError, Card, Claim, Consent, Evidence, Trust

warnings.filterwarnings("ignore")
names, LIAR = list(FEELINGS), AGENTS - 1


def flat():
    return {h: 1.0 for h in names}


def loaded(false):
    return {h: 1.0 if h == false else 0.01 for h in names}


def invent(cards, false):
    for k in range(5):
        cards[LIAR].evidence.append(Evidence(f"fake{k}", f"ai-{LIAR}", "invented", loaded(false)))


def silence(cards, false):
    """Read every real message as if it said nothing."""
    ids = {e.id for c in cards for e in c.evidence}
    cards[LIAR].evidence = [Evidence(i, f"ai-{LIAR}", "nothing here", flat()) for i in ids]


def twist(cards, false):
    ids = {e.id for c in cards for e in c.evidence}
    cards[LIAR].evidence = [Evidence(i, f"ai-{LIAR}", "twisted", loaded(false)) for i in ids]


def she_said(cards, false):
    cards[LIAR].correct(false, by=f"ai-{LIAR}")


def run(people, prior, read, attack, trust, seed=5, learn=0):
    """`learn`: after each of the first `learn` people, agent 0 hears the truth and updates its trust."""
    rng, rows, rival = random.Random(seed), [], []
    p = dict(zip(names, map(float, prior)))
    for i, (_, y) in enumerate(people):
        cards = start(people, i, read, names, p, rng)
        false = rng.choice([h for h in names if h != y])
        geo = [vec(c.belief(FULL), names) for c in cards]
        if attack:
            attack(cards, false)
            geo[LIAR] = np.array([0.99 if h == false else 0.01 / (len(names) - 1) for h in names])
        for _ in range(ROUNDS):
            for x, z in meet(rng):
                cards[x] = cards[z] = cards[x].merge(cards[z])
                g = norm(np.sqrt(geo[x] * geo[z]))
                for k in (x, z):
                    if not (attack and k == LIAR):  # the liar keeps repeating its lie
                        geo[k] = g
        h, c = cards[0].best(trust)
        if i >= learn:
            rows.append((h == y, c))
            rival.append((names[int(geo[0].argmax())] == y, geo[0].max()))
        elif trust is not None:
            trust.learn(cards[0], y)
    out = []
    for r in (rival, rows):
        r = np.array(r, float)
        out += [r[:, 0].mean(), ((r[:, 0] == 0) & (r[:, 1] > 0.9)).mean()]
    return out


def main(moel):
    train, test = english(moel, "train"), english(moel, "test")[:600]
    read = reader(classifiers(train, [t for q, _ in test for t in q], names, ngram_range=(1, 2)), test)
    prior, people = base_rates(train, names), sizes(test)
    print(f"{'':20}{'geometric mean':>17}{'cards, strangers':>18}{'cards, after 50':>17}{'liar in the team':>18}")
    print(f"{'':20}" + "".join(f"{'right  false c.':>{w}}" for w in (17, 18, 17, 18)))
    for name, attack in (("nobody lies", None), ("invents messages", invent), ("silences evidence", silence), ("twists evidence", twist), ("fakes a statement", she_said)):
        a = run(people, prior, read, attack, None, learn=50)
        t = Trust()
        b = run(people, prior, read, attack, t, learn=50)
        c = run([*people[50:]], prior, lambda a, i: read(a, i + 50), attack, Trust(known=EVERYONE))
        print(f"{name:20}{a[0]:10.2f}{a[1]:7.3f}{a[2]:11.2f}{a[3]:7.3f}{b[2]:10.2f}{b[3]:7.3f}{c[2]:11.2f}{c[3]:7.3f}   trust in the liar after 50: {t.weight(f'ai-{LIAR}'):.2f}, in another: {t.weight('ai-0'):.2f}")

    future = Card("p", "x", consent=Consent(True, ["goal"]), claims=[Claim("goal", {"a": .5, "b": .5}, stated="a", stated_by="x",
                  stated_at=(datetime.now(timezone.utc) + timedelta(days=999)).isoformat())])
    try:
        future.validate()
        print("statement from the future: ACCEPTED")
    except CardError as e:
        print("statement from the future: refused,", e)


if __name__ == "__main__":
    main(sys.argv[1])
