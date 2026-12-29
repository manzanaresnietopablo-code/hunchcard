"""The same test with evidence rated by a language model, and with longer conversations.

    python experiments/language_model.py MoEL/empathetic-dialogue SemEval2025-Task11

All six agents share the same model, so they also share its mistakes.
"""
import json
import random
import sys
from pathlib import Path

import numpy as np

from common import base_rates, compare, english, margin, norm, show
from hunchcard import Trust
from real_messages import brighter


def load(moel, semeval):
    root = Path(semeval) / "task-dataset/semeval-2025-task11-dataset/track_a"
    data = {"english": (english(moel, "train"), english(moel, "test")), "esp": (brighter(root, "esp", "train"), brighter(root, "esp", "test"))}
    for g in json.loads((Path(__file__).parent / "llm_readings.json").read_text())["groups"]:
        if g["data"] not in data:
            continue  # group 4 belongs to customer_service.py
        train, test = data[g["data"]]
        people = {}
        for digits, (i, j) in zip(g["digits"], g["where"]):
            people.setdefault(i, {})[j] = np.clip([10 ** ((int(c) - 9) / 4.5) for c in digits], 0.01, 1)
        assert all(len(v) == len(test[i][0]) for i, v in people.items())
        yield g["group"], g["names"], base_rates(train, g["names"]), [(np.array([v[j] for j in range(len(v))]), test[i][1]) for i, v in sorted(people.items())]


def repeated(people, prior, names, times=20, reads=2):
    runs = [compare([(len(m), y) for m, y in people], prior, lambda a, i: people[i][0], names, seed=s, reads=reads) for s in range(times)]
    return {k: np.concatenate([r[k] for r in runs]) for k in runs[0]}


def longer(people, size, rng):
    """Join the messages of `size` different people who felt the same, as if one person had written them all."""
    out = []
    for y in {y for _, y in people}:
        same = [m for m, z in people if z == y]
        rng.shuffle(same)
        out += [(np.concatenate(same[k:k + size]), y) for k in range(0, len(same) - size + 1, size)]
    return out


if __name__ == "__main__":
    groups = list(load(*sys.argv[1:3]))
    results = []
    for n, names, prior, people in groups:
        r = repeated(people, prior, names)
        show(f"Group {n} ({'used to choose 0.7' if n == 1 else 'new people'}): {len(people)} people, 20 runs each", r)
        if n > 1:
            results.append(r)
    both = {k: np.concatenate([r[k] for r in results]) for k in results[0]}
    show("Groups 2 and 3 together", both)
    _, names, prior, _ = groups[0]
    english_people = groups[0][3] + groups[1][3]
    for size in (2, 4):
        rng = random.Random(1)
        rs = [repeated(longer(english_people, size, rng), prior, names, times=1) for _ in range(40)]
        r = {k: np.concatenate([x[k] for x in rs]) for k in rs[0]}
        show(f"Longer conversations (made up by joining {size} English people): about {round(3.3 * size)} messages, two read by each agent", r)
