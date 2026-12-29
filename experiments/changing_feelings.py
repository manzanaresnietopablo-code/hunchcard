"""Feelings change while people talk. Should an agent add up everything someone has said?

    git clone https://github.com/declare-lab/MELD
    git clone https://github.com/declare-lab/RECCON
    python experiments/changing_feelings.py MELD/data/MELD RECCON/data/original_annotation abcd/data/abcd_v1.1.json.gz

MELD (Poria et al., 2019): dialogue from a TV series, with the emotion of each line labelled by people. `fade` is
chosen with its dev part and measured once on its test part, on lines of people who had already spoken.
That value is then frozen and tried on DailyDialog (written dialogues) and on 16 acted ones from IEMOCAP, both as
published in RECCON (Poria et al., 2021), and on what customers need in ABCD, which does not change as they talk.
"""
import json
import sys
from pathlib import Path

import numpy as np
from common import FAR, base_rates, classifiers
from customer_service import load as customers
from hunchcard import Claim, Evidence, Trust
from usual_self import E, load, reader

ME = Trust(known={"me"})


def beliefs(rows, probs, everybody, fade):
    """What the card says after each line, adding that person's lines in order. None for their first line."""
    claims, out = {}, []
    prior = dict(zip(E, everybody / everybody.sum()))
    for r, p in zip(rows, probs):
        like = p / everybody
        like = np.clip(like / like.max(), 0.01, 1)
        key = (r["talk"], r["who"])
        first = key not in claims
        claim = claims.setdefault(key, Claim("emotion", prior))
        claim.observe(Evidence(str(r["n"]), "me", "line", dict(zip(E, map(float, like)))), fade=fade)
        out.append(None if first else np.array(list(claim.belief(ME).values())))
    return out


def score(rows, bs):
    kept = [(r, b) for r, b in zip(rows, bs) if b is not None]
    y, b = np.array([r["y"] for r, _ in kept]), np.array([b for _, b in kept])
    right = b.argmax(1) == y
    return dict(right=right * 1.0, wrong90=(b.max(1) > 0.9) & ~right, loss=-np.log(np.maximum(b[range(len(y)), y], 1e-9)), scene=np.unique([r["talk"] for r, _ in kept], return_inverse=True)[1])


def margin(d, scene):
    return 1.96 * (np.bincount(scene, d - d.mean()) ** 2).sum() ** 0.5 / len(d)


SAME = {"happiness": "joy", "happines": "joy", "happy": "joy", "excited": "joy", "surprised": "surprise", "sad": "sadness", "angry": "anger", "frustrated": "anger"}


def load_reccon(folder, name):
    rows = []
    for talk, v in json.loads((Path(folder) / f"{name}.json").read_text(encoding="utf-8")).items():
        for t in v[0] if isinstance(v[0], list) else v:
            rows.append(dict(text=t["utterance"], y=E.index(SAME.get(t["emotion"], t["emotion"])), who=t["speaker"], talk=talk, n=t["turn"]))
    return rows


def compare(title, rows, probs, everybody, fade):
    got = {n: score(rows, beliefs(rows, probs, everybody, f)) for n, f in (("only the last line", 0.0), ("everything counts the same", 1.0), (f"earlier lines fade, {fade}", fade))}
    base = got["everything counts the same"]
    print(f"{title}, {len(base['loss'])} lines\n{'':32}{'right':>8}{'false certainty':>18}{'surprise':>10}   less surprise than adding everything")
    for n, g in got.items():
        d = base["loss"] - g["loss"]
        print(f"{n:32}{g['right'].mean():8.1%}{g['wrong90'].mean():18.1%}{g['loss'].mean():10.3f}   {d.mean():+.3f} ±{margin(d, g['scene']):.3f}")
    a, b = got["only the last line"], got[f"earlier lines fade, {fade}"]
    d, r = a["loss"] - b["loss"], b["right"] - a["right"]
    print(f"fading against only the last line: surprise {d.mean():+.3f} ±{margin(d, a['scene']):.3f}, right {r.mean():+.1%} ±{margin(r, a['scene']):.1%}\n")


def needs(path, fade):
    data = customers(path)
    names = sorted({y for _, y in data["train"]})
    like = classifiers(data["train"], [t for m, _ in data["test"] for t in m], names, ngram_range=(1, 2))[0]
    prior, at = dict(zip(names, map(float, base_rates(data["train"], names)))), 0
    right = {1.0: [], fade: []}
    for messages, y in data["test"]:
        for f in right:
            c = Claim("need", prior, expires=FAR)
            for j in range(len(messages)):
                c.observe(Evidence(f"m{j}", "me", "message", dict(zip(names, map(float, like[at + j])))), fade=f)
            right[f].append(c.best(ME)[0] == y)
        at += len(messages)
    print(f"what the customer needs (ABCD), {len(right[fade])} conversations: right {np.mean(right[1.0]):.1%} adding everything, {np.mean(right[fade]):.1%} with fade {fade}")


def main(folder, reccon, abcd):
    train, dev, test = (sorted(load(folder, s), key=lambda r: (r["talk"], r["n"])) for s in ("train", "dev", "test"))
    everybody = np.bincount([r["y"] for r in train], minlength=7) / len(train)
    read = reader(train)
    p_dev, p_test = read(dev), read(test)
    grid = [i / 10 for i in range(11)]
    dev_loss = {f: score(dev, beliefs(dev, p_dev, everybody, f))["loss"].mean() for f in grid}
    best = min(dev_loss, key=dev_loss.get)
    print("dev, surprise by fade:", "  ".join(f"{f}: {v:.3f}" for f, v in dev_loss.items()), f"\nchosen: {best}\n")
    compare("MELD test", test, p_test, everybody, best)
    dd = load_reccon(reccon, "dailydialog_train")
    dd_everybody = np.bincount([r["y"] for r in dd], minlength=7) / len(dd)
    dd_test = load_reccon(reccon, "dailydialog_test")
    compare("DailyDialog, nothing chosen here", dd_test, reader(dd)(dd_test), dd_everybody, best)
    acted = load_reccon(reccon, "iemocap_test")
    compare("IEMOCAP, 16 dialogues, with the MELD reader", acted, read(acted), everybody, best)
    needs(abcd, best)


if __name__ == "__main__":
    main(*sys.argv[1:])
