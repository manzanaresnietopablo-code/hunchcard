"""Can an agent read a person better by comparing them with their usual self, or by looking at what just happened?

    git clone https://github.com/declare-lab/MELD
    python experiments/usual_self.py MELD/data/MELD

MELD (Poria et al., 2019) has scripted dialogue from a TV series, with the emotion of each line labelled by people.
Six characters have hundreds of lines each. For each one, the reader is trained WITHOUT that person,
and then sees only their first N lines. The dialogue is not included here.
"""
import csv
import sys
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

E = ["neutral", "joy", "surprise", "anger", "sadness", "disgust", "fear"]
PEOPLE = ["Joey", "Ross", "Rachel", "Phoebe", "Monica", "Chandler"]
STRENGTH = 20  # lines it takes for the personal habit to weigh as much as everybody's


def load(folder, split):
    with open(Path(folder) / f"{split}_sent_emo.csv", encoding="utf-8", errors="replace") as f:
        return [dict(text=r["Utterance"], y=E.index(r["Emotion"]), who=r["Speaker"], talk=f"{split}{r['Dialogue_ID']}", n=int(r["Utterance_ID"])) for r in csv.DictReader(f)]


def reader(rows):
    v = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, token_pattern=r"\w+|[!?.]+")
    m = LogisticRegression(C=2, max_iter=500).fit(v.fit_transform([r["text"] for r in rows]), [r["y"] for r in rows])
    return lambda rs: m.predict_proba(v.transform([r["text"] for r in rs]))


def context(rows, probs):
    """What the reader made of the two previous lines and of this person's last one. Never of later lines."""
    base, at = probs.mean(0), {(r["talk"], r["n"]): i for i, r in enumerate(rows)}
    out = []
    for i, r in enumerate(rows):
        before = [at.get((r["talk"], r["n"] - k)) for k in (1, 2)]
        own = next((j for k in range(1, 12) if (j := at.get((r["talk"], r["n"] - k))) is not None and rows[j]["who"] == r["who"]), None)
        out.append(np.concatenate([np.log(probs[i])] + [np.log(probs[j] if j is not None else base) - np.log(base) for j in (*before, own)]))
    return np.array(out)


def norm(p):
    return p / p.sum(1, keepdims=True)


def main(folder):
    train, later = load(folder, "train"), load(folder, "dev") + load(folder, "test")
    sizes = [0, 10, 30, 100, 300, 1000]
    loss, right, scenes = {}, {}, []

    def note(name, p, y):
        loss.setdefault(name, []).append(-np.log(np.maximum(p[range(len(y)), y], 1e-9)))
        right.setdefault(name, []).append(p.argmax(1) == y)

    for who in PEOPLE:
        others = [r for r in train if r["who"] != who]
        y_o, talks = np.array([r["y"] for r in others]), [r["talk"] for r in others]
        everybody = np.bincount(y_o, minlength=7) / len(y_o)
        held = np.zeros((len(others), 7))  # honest readings of the training lines, for the context model
        for a, b in GroupKFold(5).split(others, groups=talks):
            held[b] = reader([others[i] for i in a])([others[i] for i in b])
        read = reader(others)
        ctx = LogisticRegression(C=0.3, max_iter=1000).fit(context(others, held), y_o)
        p_late = read(later)
        mine = [i for i, r in enumerate(later) if r["who"] == who]
        y = np.array([later[i]["y"] for i in mine])
        scenes += [later[i]["talk"] for i in mine]
        plain, with_ctx = p_late[mine], ctx.predict_proba(context(later, p_late)[mine])
        past = [r for r in train if r["who"] == who]
        p_past, y_past, usual = read(past), np.array([r["y"] for r in past]), held.mean(0)
        note("text only", plain, y)
        note("text + what just happened", with_ctx, y)
        for n in sizes[1:]:
            k = min(n, len(past))
            w = k / (k + STRENGTH)
            style = (p_past[:k].mean(0) / usual) ** w
            habit = (np.bincount(y_past[:k], minlength=7) + STRENGTH * everybody) / (k + STRENGTH) / everybody
            note(f"usual style, {n} lines", norm(plain / style), y)
            note(f"known feelings, {n} lines", norm(plain * habit), y)
            note(f"both, {n} lines", norm(plain / style * habit), y)
            note(f"known feelings + just happened, {n} lines", norm(with_ctx * habit), y)
    loss, right = ({k: np.concatenate(v) for k, v in d.items()} for d in (loss, right))
    scene = np.unique(scenes, return_inverse=True)[1]
    base_l, base_r = loss["text only"], right["text only"].astype(float)
    print(f"{len(base_l)} lines from {len(PEOPLE)} people the reader had never seen\n\n{'':46}{'right':>7}{'gain':>16}{'surprise':>10}{'gain':>17}")
    for k in loss:
        d, e = right[k] - base_r, base_l - loss[k]
        m = lambda x: 1.96 * (np.bincount(scene, x - x.mean()) ** 2).sum() ** 0.5 / len(x)  # whole conversations, not lines
        print(f"{k:46}{right[k].mean():7.1%}{d.mean():+9.1%} ±{m(d):4.1%}{loss[k].mean():10.3f}{e.mean():+9.3f} ±{m(e):5.3f}")


if __name__ == "__main__":
    main(sys.argv[1])
