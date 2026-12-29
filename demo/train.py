"""Train the small reader of the demo. The result is model.json.

    pip install scikit-learn
    git clone https://github.com/claugrp/malacatronix-tfm
    cd demo && python train.py ../malacatronix-tfm/data/corpus

It learns from 8,400 customer service sentences in Spanish and English, derived from Bitext (CDLA-Sharing-1.0) and
adapted by the Malacatronix project, and from 197 written by hand in phrases.py. The Bitext sentences are not included.
"""
import csv
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np
from phrases import TEST, TRAIN
from scipy.sparse import diags
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression

SIZE = 4500  # features kept, so that the page loads fast
GROUPS = {
    "cancel_order": "cancel", "change_order": "change", "change_shipping_address": "address", "get_refund": "refund",
    "track_refund": "refund", "check_refund_policy": "refund", "track_order": "delivery", "delivery_period": "delivery",
    "delivery_options": "delivery", "payment_issue": "payment", "check_payment_methods": "payment", "get_invoice": "invoice",
    "complaint": "complaint", "contact_human_agent": "human",
}


def features(text):
    """Words, pairs of words and pieces of four letters. index.html does the same."""
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    words = re.sub(r"\s+", " ", re.sub(r"[^a-z ]+", " ", plain)).strip().split()
    found = {*words, *(f"{a} {b}" for a, b in zip(words, words[1:]))}
    for w in words:
        w = f"<{w}>"
        found |= {"#" + w[i:i + 4] for i in range(len(w) - 3)}
    return list(found)


def load(folder):
    shared, rows = Counter(GROUPS.values()), []
    for lang in ("es", "en"):
        with open(Path(folder) / f"intenciones_{lang}.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                need = GROUPS[r["intencion"]]
                rows.append((r["texto"], need, 1 / shared[need]))
    # sentences written by hand are few and closer to how people talk
    rows += [(t, need, 6.0 if need == "none" else 12.0) for need, texts in TRAIN.items() for t in texts.split("|")]
    return zip(*rows)


def train(folder):
    texts, needs, weights = load(folder)
    v = CountVectorizer(analyzer=features, min_df=2, binary=True)
    x = v.fit_transform(texts)
    x = diags(1 / np.sqrt(np.asarray(x.sum(1)).ravel()).clip(1)) @ x
    m = LogisticRegression(C=10, max_iter=600).fit(x, needs, sample_weight=weights)
    names, keep = v.get_feature_names_out(), np.argsort(-np.abs(m.coef_).max(0))[:SIZE]
    return {"k": [str(k) for k in m.classes_], "b": [round(float(b), 3) for b in m.intercept_],
            "w": {names[i]: [int(round(10 * c)) for c in m.coef_[:, i]] for i in keep}}


def read(model, text):
    found = features(text)
    known = [model["w"][f] for f in found if f in model["w"]]
    z = np.array(model["b"]) + np.array(known, float).reshape(-1, len(model["k"])).sum(0) / 10 / np.sqrt(max(1, len(found)))
    p = np.exp(z - z.max())
    return dict(zip(model["k"], p / p.sum()))


if __name__ == "__main__":
    model = train(sys.argv[1])
    Path("model.json").write_text(json.dumps(model, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    cases, right = [(t, need) for need, texts in TEST.items() for t in texts.split("|")], 0
    for text, need in cases:
        p = read(model, text)
        best = max(p, key=p.get)
        right += best == need
        if best != need:
            print(f"  {need} read as {best} ({p[best]:.0%}): {text}")
    print(f"{right} of {len(cases)} test sentences right")
