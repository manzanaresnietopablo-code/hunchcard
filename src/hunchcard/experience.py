"""Learn from the answers how often a hunch is right, without anyone labelling conversations.

An assistant that asks "is it a refund?" finds out at once if it was right, and one that acts by mistake usually gets a
"no, that's not it". Experience keeps count of both, and Talk uses it to know how much its own confidence is worth.
It only keeps numbers: nothing about any person, need or message. That is why several AIs can put theirs together: a new one
starts from what is usual among the others, and its own answers count more and more.

    experience = Experience()                       # one for all the conversations read by the same model
    Listener(needs, llm, experience=experience)
    json.dumps(experience.to_dict())                # keep it, and load it with Experience.from_dict
    experience.merge(another)                       # from another AI that you trust, as many times as you like
"""
from __future__ import annotations

import math
import uuid
from statistics import median
from typing import Any

from .card import CardError

# Before any experience a hunch is worth what it says, and something that leaves no doubt to the reader is right 95% of the time.
# It takes evidence to change that. What each kind of hunch is worth is learned apart, except 0 and 1, which share a line.
GROUP = (0, 0, 1, 2)
START = ((0.0, 1.0, 0.0), (0.0, 1.0, 0.0), (2.944, 0.0, 0.0))
SPREAD = ((1.0, 0.5, 1.0), (1.0, 0.5, 1.0), (0.6, 0.5, 1.0))


def _logit(p: float) -> float:
    p = min(.99, max(.01, p))
    return math.log(p / (1 - p))


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Three equations with three unknowns, by elimination. The matrix is always positive here."""
    m = [[*r, v] for r, v in zip(a, b)]
    for i in range(3):
        for j in range(i + 1, 3):
            f = m[j][i] / m[i][i]
            m[j] = [x - f * y for x, y in zip(m[j], m[i])]
    out = [0.0] * 3
    for i in (2, 1, 0):
        out[i] = (m[i][3] - sum(m[i][j] * out[j] for j in range(i + 1, 3))) / m[i][i]
    return out


def _fit(seen: dict[tuple[int, int], list[int]], group: int, start: tuple[float, ...], flat: bool = False) -> tuple[float, ...]:
    """Newton's method for a logistic regression that begins at `start` and needs evidence to move away. `flat`: without slope."""
    w, spread = [start[0], 0.0 if flat else start[1], start[2]], SPREAD[group]
    data = [((1.0, z / 5, float(kind == 1)), right, n) for (z, kind), (right, n) in seen.items() if GROUP[kind] == group]
    for _ in range(12 if data else 0):
        g = [(m - x) / s ** 2 for x, m, s in zip(w, start, spread)]
        h = [[1 / spread[i] ** 2 if i == j else 0.0 for j in range(3)] for i in range(3)]
        for x, right, n in data:
            p = 1 / (1 + math.exp(-max(-30.0, min(30.0, sum(a * b for a, b in zip(w, x))))))
            for i in range(3):
                g[i] += x[i] * (right - n * p)
                for j in range(3):
                    h[i][j] += x[i] * x[j] * n * p * (1 - p)
        if flat:
            g[1], h[1] = 0.0, [0.0, 1.0, 0.0]
            h[0][1] = h[2][1] = 0.0
        step = _solve(h, g)
        size = max(map(abs, step))
        w = [a + b * min(1.0, 2 / size if size else 1.0) for a, b in zip(w, step)]
        if size < 1e-10:
            break
    return tuple(w) if w[1] >= 0 else _fit(seen, group, start, True)  # more confidence never means less


def _size(seen: dict) -> int:
    return sum(n for _, n in seen.values())


class Experience:
    def __init__(self, by: str | None = None):
        """`by`: a name for this AI that no other one uses. Without it, one is made up."""
        self.by = by or uuid.uuid4().hex
        self.seen: dict[tuple[int, int], list[int]] = {}  # (confidence in steps, kind): times right, times
        self.others: dict[str, dict[tuple[int, int], list[int]]] = {}  # what other AIs have seen, each one apart
        self._update()

    def __len__(self) -> int:
        return _size(self.seen)

    def note(self, confidence: float, right: bool, kind: int = 0) -> None:
        """A hunch turned out to be right or wrong. `kind`: 0, the first need of a conversation. 1, when something had already been
        attended. 2, a message that on its own pointed to something new. 3, something that left no doubt to the reader."""
        c = self.seen.setdefault((math.floor(5 * _logit(confidence) + .5), int(kind)), [0, 0])
        c[0] += right
        c[1] += 1
        g = GROUP[int(kind)]
        self.w[g] = _fit(self.seen, g, self.start[g])

    def sure(self, confidence: float, kind: int = 0) -> float:
        """How likely a hunch with this confidence is to be right, by what has been seen."""
        w = self.w[GROUP[int(kind)]]
        z = w[0] + w[1] * _logit(confidence) + w[2] * (kind == 1)
        return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))

    def merge(self, other: "Experience") -> "Experience":
        """Learn from another AI. The longest record of each one is kept, so merging again, or through a third one, adds nothing.

        The start is the middle value among the others, so with three or more, a single one that lies cannot move it far.
        """
        for by, seen in {other.by: other.seen, **other.others}.items():
            if _size(seen) > _size(self.seen if by == self.by else self.others.get(by, {})):
                copy = {k: list(v) for k, v in seen.items()}
                if by == self.by:
                    self.seen = copy
                else:
                    self.others[by] = copy
        self._update()
        return self

    def _update(self) -> None:
        self.start = [tuple(median(x) for x in zip(*(_fit(seen, g, START[g]) for seen in self.others.values()))) if self.others else START[g] for g in range(3)]
        self.w = [_fit(self.seen, g, self.start[g]) for g in range(3)]

    def to_dict(self) -> dict[str, Any]:
        one = lambda seen: {"seen": [[z, kind, *c] for (z, kind), c in sorted(seen.items())]}
        return {"by": self.by, **one(self.seen), "others": {k: one(v) for k, v in sorted(self.others.items())}}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Experience":
        def one(x: dict) -> dict:
            seen = {}
            for z, kind, right, n in x["seen"]:
                if not all(type(v) is int for v in (z, kind, right, n)) or abs(z) > 23 or kind not in range(4) or not 0 <= right <= n <= 10 ** 9:
                    raise ValueError("impossible counts")
                seen[z, kind] = [right, n]
            return seen

        try:
            e = cls(str(d["by"]))
            e.seen = one(d)
            e.others = {str(k): one(v) for k, v in d.get("others", {}).items() if k != e.by}
        except (KeyError, TypeError, ValueError, AttributeError) as x:
            raise CardError(f"this is not an experience: {x}") from None
        e._update()
        return e
