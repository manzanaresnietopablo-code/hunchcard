"""Train the small readers of the demo: what the customer needs, and how they seem to feel. The result is model.json.

    pip install scikit-learn
    git clone https://github.com/claugrp/malacatronix-tfm
    git clone https://github.com/emotion-analysis-project/SemEval2025-Task11
    cd demo && python train.py ../malacatronix-tfm/data/corpus ../SemEval2025-Task11

Needs: 8,400 customer service sentences in Spanish and English, derived from Bitext (CDLA-Sharing-1.0) and adapted by
the Malacatronix project, and the ones written by hand in phrases.py. Feelings: BRIGHTER (CC BY 4.0), texts that people
wrote, labelled by other people, and a few sentences of customers. The Bitext and BRIGHTER texts are not included here.
"""
import csv
import json
import random
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np
from phrases import CONCEPTS, FEELINGS, FRESH, HARD, OTHER, TEST, TRAIN
from scipy.sparse import diags
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression

SIZE = {"need": 7000, "mood": 3500}  # features kept, so that the page loads fast
GROUPS = {
    "cancel_order": "cancel", "change_order": "change", "change_shipping_address": "address", "get_refund": "refund",
    "track_refund": "refund", "check_refund_policy": "refund", "track_order": "delivery", "delivery_period": "delivery",
    "delivery_options": "delivery", "payment_issue": "payment", "check_payment_methods": "payment", "get_invoice": "invoice",
    "complaint": "complaint", "contact_human_agent": "human",
}
STEMS = [(stem, name) for name, stems in CONCEPTS.items() for stem in stems.split()]
DENIED = re.compile(r"^(no (lo )?(quiero|necesito|busco|es|canceles|anules|cambies)|i dont (want|need)|its not|it is not|not a|dont)\b")
BREAK = re.compile(r"[,.;:!?\n]+|\b(?:solo|sino|pero|but|just)\b")


def clean(text):
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower().replace("'", "").replace("\u2019", "")) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z,.;:!?\n ]+", " ", plain)).strip()


def features(text):
    """Words, pairs of words, pieces of four letters and ideas. What someone says it is NOT gets a mark. index.html does the same."""
    parts = [p.strip() for p in BREAK.split(clean(text)) if p.strip()]
    found = set()
    for part in parts:
        mark = "!" if len(parts) > 1 and DENIED.match(part) else ""
        words, ideas = part.split(), []
        for w in words:
            idea = next((name for stem, name in STEMS if w.startswith(stem)), None)
            ideas += [idea] if idea else []
            found |= {mark + "#" + f"<{w}>"[i:i + 4] for i in range(len(w) - 1)}
        found |= {mark + w for w in words} | {mark + a + " " + b for a, b in zip(words, words[1:])}
        found |= {mark + "@" + i for i in ideas} | {mark + "@" + a + "+" + b for a in ideas for b in ideas if a < b}
    return sorted(found)


def variants(text, rng):
    """The same sentence as people type it: with an opening, and with a slip."""
    yield text
    yield rng.choice(["hola, ", "buenas, ", "oye ", "mira, ", "perdona, ", "a ver, "] if re.search(r"\b(el|la|de|que|no|me|un|es|lo)\b", text) else ["hi, ", "hello, ", "hey ", "sorry, "]) + text
    if len(text) > 8:
        i = rng.randrange(1, len(text) - 2)
        yield text[:i] + rng.choice(["", text[i] * 2, text[i + 1] + text[i]]) + text[i + (2 if rng.random() < .3 else 1):]


def by_hand(source, weight, rng=None):
    rows = []
    for label, block in source.items():
        for t in block.replace("\n", "").split("|"):
            name, t = t.split(":", 1) if label == "@not" else (label, t)
            rows += [(v, name, weight) for v in (variants(t, rng) if rng else [t])]
    return rows


def fit(rows, size, c):
    texts, labels, weights = zip(*rows)
    v = CountVectorizer(analyzer=features, min_df=2, binary=True)
    x = v.fit_transform(texts)
    x = diags(1 / np.sqrt(np.asarray(x.sum(1)).ravel()).clip(1)) @ x
    m = LogisticRegression(C=c, max_iter=800).fit(x, labels, sample_weight=weights)
    names, keep = v.get_feature_names_out(), np.argsort(-np.abs(m.coef_).max(0))[:size]
    return {"k": [str(k) for k in m.classes_], "b": [round(float(b), 3) for b in m.intercept_],
            "w": {names[i]: [int(round(10 * c)) for c in m.coef_[:, i]] for i in keep}}


def needs(folder, hand=(TRAIN, HARD, FRESH, OTHER), weight=4.0, c=3):
    shared, rows = Counter(GROUPS.values()), []
    for lang in ("es", "en"):
        with open(Path(folder) / f"intenciones_{lang}.csv", encoding="utf-8") as f:
            rows += [(r["texto"], GROUPS[r["intencion"]], 1 / shared[GROUPS[r["intencion"]]]) for r in csv.DictReader(f)]
    return fit(rows + [r for part in hand for r in by_hand(part, weight, random.Random(0))], SIZE["need"], c)


def brighter(folder, split):
    rows = []
    for lang in ("esp", "eng"):
        for f in Path(folder).rglob(f"track_a/{split}/{lang}.csv"):
            for r in csv.DictReader(open(f, encoding="utf-8")):
                if not r["joy"]:
                    continue  # the English test part has no labels
                on = {k for k in ("anger", "disgust", "fear", "sadness", "joy") if r.get(k) in ("1", "1.0")}
                label = "upset" if on & {"anger", "disgust"} else "worried" if on & {"fear", "sadness"} else "happy" if on & {"joy"} else "calm"
                rows.append((r["text"], label, 1.0))
    return rows


def read(model, text):
    found = features(text)
    known = [model["w"][f] for f in found if f in model["w"]]
    z = np.array(model["b"]) + np.array(known, float).reshape(-1, len(model["k"])).sum(0) / 10 / np.sqrt(max(1, len(found)))
    p = np.exp(z - z.max())
    return dict(zip(model["k"], p / p.sum()))


if __name__ == "__main__":
    need, feel = needs(sys.argv[1]), brighter(sys.argv[2], "train") + by_hand(FEELINGS, 4.0, random.Random(1))
    mood = fit(feel, SIZE["mood"], 3)
    Path("model.json").write_text(json.dumps({"need": need, "mood": mood, "ideas": STEMS}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    cases = [(t, k) for k, texts in TEST.items() for t in texts.split("|")]
    right = 0
    for t, k in cases:
        p = read(need, t)
        best = max(p, key=p.get)
        right += best == k
        if best != k:
            print(f"  {k} read as {best} ({p[best]:.0%}): {t}")
    print(f"needs: {right} of {len(cases)} test sentences right")
    test = brighter(sys.argv[2], "test")
    print(f"feelings: {np.mean([max(p := read(mood, t), key=p.get) == k for t, k, _ in test]):.0%} of {len(test)} BRIGHTER test texts right, always the commonest {max(Counter(k for _, k, _ in test).values()) / len(test):.0%}")
