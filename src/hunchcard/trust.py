"""How far a receiver lets each agent move its beliefs.

Trust belongs to the receiver and never travels in a card.

Every agent starts with a weight of 0.7, because language models tend to rate
evidence too strongly. The weight then follows how often the agent's evidence
pointed to what the person said. Until an agent is known or has a record, there
is also a limit to what it can do on its own.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

START = 0.7
_GRID = [i / 20 for i in range(21)]
_SHARPEST = 4.0
BARS = (0.95, 0.93, 0.9, 0.8, 0.7, 0.5)  # what limit_mistakes chooses from


def worst_error(wrong: int, total: int, doubt: float) -> float:
    """The highest error rate that would still give so few mistakes with probability `doubt` (Clopper-Pearson)."""
    if wrong >= total:
        return 1.0

    def chance(p: float) -> float:  # of `wrong` mistakes or fewer
        logs = [math.lgamma(total + 1) - math.lgamma(k + 1) - math.lgamma(total - k + 1) + k * math.log(p) + (total - k) * math.log1p(-p) for k in range(wrong + 1)]
        return sum(map(math.exp, logs))

    low, high = 0.0, 1.0
    for _ in range(50):
        mid = (low + high) / 2
        low, high = (mid, high) if chance(mid) > doubt else (low, mid)
    return high


@dataclass
class Trust:
    known: set[str] = field(default_factory=set)  # your own agents: their word about what the person said is enough
    weights: dict[str, float] = field(default_factory=dict)  # fixed by you, from 0 (ignored) to 1
    default: float = START
    enough: int = 20  # confirmed cases that make a record
    patience: float = 5.0  # how much it takes to move away from the default
    sharpness: float = 1.0  # how sure to be overall, from tune(). Above 1, surer
    _learned: dict[str, float] = field(default_factory=dict, repr=False)
    _records: dict[str, list] = field(default_factory=dict, repr=False)

    def __post_init__(self):
        if not all(0 <= w <= 1 for w in [self.default, *self.weights.values()]):
            raise ValueError("weights go from 0 to 1")
        if not 0 < self.sharpness <= _SHARPEST:
            raise ValueError(f"sharpness goes from 0 to {_SHARPEST}")

    def weight(self, agent: str | None) -> float:
        if agent in self.weights:
            return self.weights[agent]
        return self._learned.get(agent, self.default)

    def knows(self, agent: str | None) -> bool:
        return agent in self.known and self.weight(agent) > 0

    def proven(self, agent: str | None) -> bool:
        return agent in self.known or len(self._records.get(agent, ())) >= self.enough

    def learn(self, claim, truth: str) -> None:
        """Call it when YOU hear from the person what was true. Updates every agent that took part."""
        if truth not in claim.prior:
            return  # no hypothesis was right, which says little about who read better
        by_agent: dict[str, dict[str, float]] = {}
        for e in claim.evidence:
            logs = by_agent.setdefault(e.by, dict.fromkeys(claim.prior, 0.0))
            for h in logs:
                logs[h] += math.log(e.likelihood[h])
        if claim.stated in claim.prior:
            by_agent.setdefault(claim.stated_by, dict.fromkeys(claim.prior, 0.0))[claim.stated] += math.log(100)
        for agent, logs in by_agent.items():
            record = self._records.setdefault(agent, [])
            record.append((dict(claim.prior), logs, truth))
            del record[:-200]
            self._learned[agent] = max(_GRID, key=lambda w: self._fit(record, w))

    def tune(self, cases) -> float:
        """Learn how sure to be from past cases: pairs of (claim, what it really was).

        Use claims as they were when the decision was taken, about people whose
        answer you know. It changes how sure the agents are, not what they
        think. With few cases it stays close to where it was.
        """
        cases = [(c, truth) for c, truth in cases if truth in c.prior]

        def score(s: float) -> float:
            t = replace(self, sharpness=s)
            t._learned, t._records = self._learned, self._records
            fit = sum(math.log(max(c.belief(t).get(truth, 0.0), 1e-6)) for c, truth in cases)
            return fit - self.patience * math.log(s) ** 2

        self.sharpness = max((i / 20 for i in range(4, int(_SHARPEST * 20) + 1)), key=score)
        return self.sharpness

    def limit_mistakes(self, cases, most: float, sure: float = 0.95) -> float | None:
        """How sure an agent must be to act alone if you accept `most` mistakes among those cases (0.03 = 3%).

        `cases` are pairs of (claim, what it really was), like in tune(), but use
        others: call tune() first, with different conversations. The limit then
        holds with probability `sure`, as long as new people are like the past ones.
        Pass the result to decide(..., at_least=bar). None means that these cases
        cannot support the promise: always ask, or collect more of them.
        """
        if not 0 < most < 1 or not 0 < sure < 1:
            raise ValueError("most and sure go between 0 and 1")
        done = [(p, h == truth) for c, truth in cases for h, p in [c.best(self)]]
        good = None
        for bar in BARS:
            acted = [ok for p, ok in done if p >= bar - 1e-9]
            if acted and worst_error(acted.count(False), len(acted), (1 - sure) / len(BARS)) <= most:
                good = bar
        return good

    def _fit(self, record, w: float) -> float:
        score = -self.patience * (w - self.default) ** 2
        for prior, logs, truth in record:
            z = {h: math.log(prior[h]) + w * logs[h] for h in prior}
            top = max(z.values())
            score += z[truth] - top - math.log(sum(math.exp(v - top) for v in z.values()))
        return score
