"""Hunchcard against its rivals with real messages, in English and in every language of BRIGHTER that has enough data.

    pip install scikit-learn
    git clone https://github.com/HLTCHKUST/MoEL
    git clone https://github.com/emotion-analysis-project/SemEval2025-Task11
    python experiments/real_messages.py MoEL/empathetic-dialogue SemEval2025-Task11

The person's sentences are the messages. Six agents read up to two each and then
talk in pairs for five rounds. The texts are not included: check their licences.
In BRIGHTER the answer is what several readers perceived, not what the author said.
"""
import csv
import json
import re
import sys
import warnings
from pathlib import Path

import numpy as np

from common import FEELINGS, base_rates, classifiers, compare, english, margin, reader, show, sizes, summary

warnings.filterwarnings("ignore")
NAMES = ["anger", "fear", "joy", "sadness"]


def parts(text, lang):
    text = re.sub(r"\s+", " ", text).strip()
    for cut in (r"(?<=[.!?。！？।۔؟።])\s*", r"(?<=[,;:，、；،፣])\s*"):
        p = [x.strip() for x in re.split(cut, text) if len(re.sub(r"\W", "", x)) >= 4]
        if len(p) >= 2:
            return p[:8]
    if lang == "chn":
        return [text[:len(text) // 2], text[len(text) // 2:]] if len(text) >= 10 else None
    w = text.split()
    return [" ".join(w[:len(w) // 2]), " ".join(w[len(w) // 2:])] if len(w) >= 6 else None


def brighter(root, lang, split):
    """Texts with exactly one feeling, one of the four that every language has."""
    out = []
    with open(root / split / f"{lang}.csv", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            on = [k for k in [*NAMES, "disgust", "surprise"] if row.get(k) not in (None, "", "0", "0.0")]
            p = parts(row["text"], lang)
            if len(on) == 1 and on[0] in NAMES and p:
                out.append((p, on[0]))
    return out


def main(moel, semeval):
    names = list(FEELINGS)
    train, test = english(moel, "train"), english(moel, "test")
    like = classifiers(train, [t for p, _ in test for t in p], names, ngram_range=(1, 2))
    r = compare(sizes(test), base_rates(train, names), reader(like, test), names)
    show(f"English, {len(test)} people who named their own feeling", r)
    print(*(margin(r, "cards", k) for k in ("partial", "average", "geometric")), sep="\n")

    root, total, table = Path(semeval) / "task-dataset/semeval-2025-task11-dataset/track_a", {}, {}
    for f in sorted((root / "test").glob("*.csv")):
        if not (root / "train" / f.name).exists():
            continue
        train, test = brighter(root, f.stem, "train"), brighter(root, f.stem, "test")
        if len(train) < 200 or len(test) < 100 or min(np.bincount([NAMES.index(y) for _, y in train], minlength=4)) < 8:
            continue
        like = classifiers(train, [t for p, _ in test for t in p], NAMES, analyzer="char_wb", ngram_range=(2, 4), max_features=60000)
        r = compare(sizes(test), base_rates(train, NAMES), reader(like, test), NAMES)
        table[f.stem] = {"n": len(test), **{k: summary(v) for k, v in r.items()}}
        for k, v in r.items():
            total.setdefault(k, []).append(v)
    total = {k: np.concatenate(v) for k, v in total.items()}
    show(f"BRIGHTER, {len(table)} languages, {len(total['cards'])} texts", total)
    print(*(margin(total, "cards", k) for k in ("partial", "average", "geometric")), sep="\n")
    print("\nlang     n  right: average cards | false certainty: partial cards | points, harm 3: average geometric cards")
    for k, v in table.items():
        print(f"{k:5}{v['n']:5}  {v['average']['right']:.2f} {v['cards']['right']:.2f} | {v['partial']['false_certainty']:.3f} {v['cards']['false_certainty']:.3f}"
              f" | {v['average']['points_harm_3']:.3f} {v['geometric']['points_harm_3']:.3f} {v['cards']['points_harm_3']:.3f}")
    return table


if __name__ == "__main__":
    t = main(*sys.argv[1:3])
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(json.dumps(t, indent=1))
