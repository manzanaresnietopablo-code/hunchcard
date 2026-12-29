"""Shared by the tests with real messages: rivals, measures and safe loading of the data."""
import json
import math
import pickle
import random
import re
from pathlib import Path

import numpy as np

from hunchcard import Claim, Evidence, Trust, decide

AGENTS, ROUNDS, READS = 6, 5, 2
EVERYONE = {f"ai-{a}" for a in range(AGENTS)}
FULL = Trust(known=EVERYONE, default=1.0)
FAR = "2999-01-01T00:00:00+00:00"
FEELINGS = {"happy": "joyful excited grateful proud impressed content", "sad": "sad devastated lonely disappointed",
            "angry": "angry furious annoyed", "afraid": "afraid terrified anxious apprehensive", "guilty": "guilty ashamed embarrassed"}


def norm(p):
    return p / p.sum()


def vec(belief, names):
    return np.array([belief.get(h, 0.0) for h in names])


def meet(rng, n=AGENTS):
    order = list(range(n))
    rng.shuffle(order)
    return zip(order[::2], order[1::2])


def start(people, i, read, names, prior, rng, reads=READS):
    """Each agent reads a few messages of person i, never all of them."""
    n, agents = people[i][0], []
    for a in range(AGENTS):
        c, like = Claim("goal", prior, expires=FAR), read(a, i)
        for j in rng.sample(range(n), min(reads, max(1, n - 1))):
            c.observe(Evidence(f"m{j}", f"ai-{a}", "message", dict(zip(names, map(float, like[j])))))
        agents.append(c)
    return agents


def compare(people, prior, read, names, seed=3, reads=READS, beliefs=None):
    """people: list of (number of messages, right answer). Returns rows of (right, confidence, brier) per method.
    Pass a dictionary as `beliefs` to keep the whole distributions too.

    The rivals start from each agent's full-strength opinion, which suits them best.
      repeat:     every opinion heard is new evidence
      partial:    an opinion counts fully the first time and 0.25 when it is repeated, which is
                  within what arXiv:2610.06192 measured in language models (0.06-0.42)
      average:    arithmetic mean of both opinions
      geometric:  geometric mean, the standard cautious way to join estimates that may overlap
    """
    rng, prior = random.Random(seed), dict(zip(names, map(float, prior)))
    p0 = vec(prior, names)
    rows = {k: [] for k in ("repeat", "partial", "average", "geometric", "cards", "cards, team")}
    team = Trust(known=EVERYONE)  # the agents know each other, so there is no limit
    for i, (_, y) in enumerate(people):
        cards = start(people, i, read, names, prior, rng, reads)
        first = [vec(c.belief(FULL), names) for c in cards]
        rep, par, avg, geo = ([p.copy() for p in first] for _ in range(4))
        met = [{a} for a in range(AGENTS)]
        for _ in range(ROUNDS):
            for x, z in meet(rng):
                cards[x] = cards[z] = cards[x].merge(cards[z])
                rep[x] = rep[z] = norm(np.maximum(rep[x] * rep[z] / p0, 1e-12))
                a, b = par[x], par[z]
                wx, wz = (0.25 if met[z] <= met[x] else 1), (0.25 if met[x] <= met[z] else 1)
                par[x], par[z] = norm(np.maximum(a * (b / p0) ** wx, 1e-12)), norm(np.maximum(b * (a / p0) ** wz, 1e-12))
                met[x] = met[z] = met[x] | met[z]
                avg[x] = avg[z] = (avg[x] + avg[z]) / 2
                geo[x] = geo[z] = norm(np.sqrt(geo[x] * geo[z]))
        for k, p in (("repeat", rep[0]), ("partial", par[0]), ("average", avg[0]), ("geometric", geo[0]), ("cards", vec(cards[0].belief(), names)),
                     ("cards, team", vec(cards[0].belief(team), names))):
            if beliefs is not None:
                beliefs.setdefault(k, []).append(p)
            rows[k].append((names[int(p.argmax())] == y, p.max(), sum((v - (h == y)) ** 2 for h, v in zip(names, p))))
    return {k: np.array(v, float) for k, v in rows.items()}


def points(rows, harm):
    """1 for a right action, -harm for a wrong one, 0.7 for asking first."""
    need = decide(0.5, harm=harm).needed - 1e-12
    return np.where(rows[:, 1] >= need, np.where(rows[:, 0] > 0, 1.0, -harm), 0.7)


def summary(rows):
    right, sure = rows[:, 0], rows[:, 1]
    bins = np.minimum((sure * 10).astype(int), 9)
    gap = sum(abs(right[bins == b].mean() - sure[bins == b].mean()) * (bins == b).mean() for b in set(bins))
    r = {"right": right.mean(), "claimed": sure.mean(), "false_certainty": ((right == 0) & (sure > 0.9)).mean(),
         "calibration_error": gap, "points_harm_1": points(rows, 1).mean(), "points_harm_3": points(rows, 3).mean(), "points_harm_5": points(rows, 5).mean()}
    return {k: round(float(v), 3) for k, v in r.items()}


def show(title, results):
    print(f"\n{title}\n{'':12}{'right':>7}{'claimed':>9}{'false certainty':>17}{'calibr. error':>15}{'harm 1':>8}{'harm 3':>8}{'harm 5':>8}")
    for k, rows in results.items():
        s = list(summary(rows).values())
        print(f"{k:12}{s[0]:7.3f}{s[1]:9.3f}{s[2]:17.3f}{s[3]:15.3f}{s[4]:8.3f}{s[5]:8.3f}{s[6]:8.3f}")


def margin(results, a, b, harm=3):
    d = points(results[a], harm) - points(results[b], harm)
    return f"{a} - {b}, harm {harm}: {d.mean():+.3f} ± {1.96 * d.std() / len(d) ** 0.5:.3f}"


# --- data ---------------------------------------------------------------------

class TextOnly(pickle.Unpickler):
    """The English files are pickles, which can run code. This only lets arrays of text through."""

    def find_class(self, module, name):
        if name == "_reconstruct" and module in ("numpy.core.multiarray", "numpy._core.multiarray"):
            return np._core.multiarray._reconstruct
        if module == "numpy" and name in ("ndarray", "dtype"):
            return getattr(np, name)
        if (module, name) == ("_codecs", "encode"):
            return lambda text, _="latin1": text.encode("latin1")
        raise pickle.UnpicklingError(f"blocked: {module}.{name}")


def _load(path):
    with open(path, "rb") as f:
        version = np.lib.format.read_magic(f)
        reader = np.lib.format.read_array_header_1_0 if version == (1, 0) else np.lib.format.read_array_header_2_0
        shape, _, dtype = reader(f)
        return TextOnly(f, encoding="latin1").load() if dtype.hasobject else np.frombuffer(f.read(), dtype=dtype).reshape(shape)


def english(folder, split):
    """EmpatheticDialogues (Rashkin et al., 2019; CC BY-NC 4.0), from github.com/HLTCHKUST/MoEL, folder empathetic-dialogue."""
    group = {e: g for g, es in FEELINGS.items() for e in es.split()}
    dialogs, feelings = (_load(Path(folder) / f"sys_{k}_texts.{split}.npy") for k in ("dialog", "emotion"))
    whole = []
    for turns, feeling in zip(dialogs, feelings):
        turns = [str(t) for t in turns]
        if whole and len(turns) > len(whole[-1][0]) and turns[:len(whole[-1][0])] == whole[-1][0]:
            whole[-1] = (turns, str(feeling))
        else:
            whole.append((turns, str(feeling)))
    out = []
    for turns, feeling in whole:
        if feeling in group:
            own = turns[::2]  # the person speaks first; the rest is the listener
            parts = [s.strip() for t in own for s in re.split(r"(?<=[.!?])\s+", t.replace("_comma_", ",")) if len(s.split()) >= 3]
            if len(parts) >= 2:
                out.append((parts[:8], group[feeling]))
    return out


def classifiers(train, sentences, names, seed=0, **options):
    """Six simple readers, each trained on a different random half of the training sentences."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    pairs, pick, out = [(t, names.index(y)) for parts, y in train for t in parts], np.random.default_rng(seed), []
    for _ in range(AGENTS):
        half = pick.choice(len(pairs), len(pairs) // 2, replace=False)
        y = np.array([pairs[i][1] for i in half])
        v = TfidfVectorizer(min_df=2, sublinear_tf=True, **options)
        m = LogisticRegression(C=2, max_iter=400).fit(v.fit_transform([pairs[i][0] for i in half]), y)
        ratio = np.zeros((len(sentences), len(names)))
        ratio[:, m.classes_] = m.predict_proba(v.transform(sentences)) / (np.bincount(y, minlength=len(names))[m.classes_] / len(y))
        out.append(np.clip(ratio / ratio.max(1, keepdims=True), 0.01, 1))
    return np.array(out)


def base_rates(data, names):
    return norm(np.bincount([names.index(y) for _, y in data], minlength=len(names)) + 1.0)


def reader(likelihoods, data):
    at = np.cumsum([0] + [len(p) for p, _ in data])
    return lambda a, i: likelihoods[a, at[i]:at[i + 1]]


def sizes(data):
    return [(len(p), y) for p, y in data]
