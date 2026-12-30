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

START, SPREAD = (0.0, 1.0, 0.0), (1.0, 0.5, 1.0)  # before any experience a hunch is worth what it says, and it takes evidence to change that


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


def _fit(seen: dict[tuple[int, int], list[int]], start: tuple[float, ...]) -> tuple[float, ...]:
    """Newton's method for a logistic regression that begins at `start` and needs evidence to move away."""
    w = list(start)
    for _ in range(12):
        g = [(m - x) / s ** 2 for x, m, s in zip(w, start, SPREAD)]
        h = [[1 / SPREAD[i] ** 2 if i == j else 0.0 for j in range(3)] for i in range(3)]
        for (z, kind), (right, n) in seen.items():
            x = (1.0, z / 5, float(kind == 1))
            p = 1 / (1 + math.exp(-max(-30.0, min(30.0, sum(a * b for a, b in zip(w, x))))))
            for i in range(3):
                g[i] += x[i] * (right - n * p)
                for j in range(3):
                    h[i][j] += x[i] * x[j] * n * p * (1 - p)
        step = _solve(h, g)
        size = max(map(abs, step))
        w = [a + b * min(1.0, 2 / size if size else 1.0) for a, b in zip(w, step)]
        if size < 1e-10:
            break
    return w[0], max(0.0, w[1]), w[2]  # more confidence never means less


def _only(seen: dict, new: bool) -> dict:
    return {k: v for k, v in seen.items() if (k[1] == 2) == new}


def _size(seen: dict, clear: list[int]) -> int:
    return clear[1] + sum(n for _, n in seen.values())


class Experience:
    def __init__(self, by: str | None = None):
        """`by`: a name for this AI that no other one uses. Without it, one is made up."""
        self.by = by or uuid.uuid4().hex
        self.seen: dict[tuple[int, int], list[int]] = {}  # (confidence in steps, kind): times right, times
        self.clear = [0, 0]  # the same for what people ask for in plain words
        self.others: dict[str, tuple[dict, list[int]]] = {}  # what other AIs have seen, each one apart
        self._update()

    def __len__(self) -> int:
        return _size(self.seen, self.clear)

    def note(self, confidence: float, right: bool, kind: int = 0) -> None:
        """A hunch turned out to be right or wrong. `kind`: 0, the first need of a conversation. 1, when something had already been
        attended. 2, a message that on its own pointed to something new; these are learned apart."""
        c = self.seen.setdefault((math.floor(5 * _logit(confidence) + .5), int(kind)), [0, 0])
        c[0] += right
        c[1] += 1
        self._refit()

    def _refit(self) -> None:
        self.w, self.w_new = (_fit(_only(self.seen, new), s) for new, s in ((False, self.start), (True, self.start_new)))

    def note_clear(self, right: bool) -> None:
        self.clear[0] += right
        self.clear[1] += 1

    def sure(self, confidence: float, kind: int = 0) -> float:
        """How likely a hunch with this confidence is to be right, by what has been seen."""
        w = self.w_new if kind == 2 else self.w
        z = w[0] + w[1] * _logit(confidence) + w[2] * (kind == 1)
        return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))

    def sure_clear(self) -> float:
        """How likely it is that the reader is right when it says that something was asked for clearly. It starts at 95%."""
        return (self.clear[0] + 60 * self.start_clear) / (self.clear[1] + 60)

    def merge(self, other: "Experience") -> "Experience":
        """Learn from another AI. The longest record of each one is kept, so merging again, or through a third one, adds nothing.

        The start is the middle value among the others, so with three or more, a single one that lies cannot move it far.
        """
        for by, (seen, clear) in {other.by: (other.seen, other.clear), **other.others}.items():
            mine = (self.seen, self.clear) if by == self.by else self.others.get(by, ({}, [0, 0]))
            if _size(seen, clear) > _size(*mine):
                copy = ({k: list(v) for k, v in seen.items()}, list(clear))
                if by == self.by:
                    self.seen, self.clear = copy
                else:
                    self.others[by] = copy
        self._update()
        return self

    def _update(self) -> None:
        fits = [[_fit(_only(seen, new), START) for seen, _ in self.others.values()] for new in (False, True)]
        self.start, self.start_new = (tuple(median(x) for x in zip(*f)) if f else START for f in fits)
        self.start_clear = median([(r + 57) / (n + 60) for _, (r, n) in self.others.values()] or [.95])
        self._refit()

    def to_dict(self) -> dict[str, Any]:
        one = lambda seen, clear: {"seen": [[z, kind, *c] for (z, kind), c in sorted(seen.items())], "clear": clear}
        return {"by": self.by, **one(self.seen, self.clear), "others": {k: one(*v) for k, v in sorted(self.others.items())}}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Experience":
        def one(x: dict) -> tuple[dict, list[int]]:
            seen = {}
            for z, kind, right, n in x["seen"]:
                if abs(z) > 23 or kind not in (0, 1, 2) or not count(right, n) or type(z) is not int or type(kind) is not int:
                    raise ValueError("impossible counts")
                seen[z, kind] = [right, n]
            right, n = x["clear"]
            if not count(right, n):
                raise ValueError("impossible counts")
            return seen, [right, n]

        count = lambda right, n: type(right) is int and type(n) is int and 0 <= right <= n <= 10 ** 9
        try:
            e = cls(str(d["by"]))
            e.seen, e.clear = one(d)
            e.others = {str(k): one(v) for k, v in d.get("others", {}).items() if k != e.by}
        except (KeyError, TypeError, ValueError, AttributeError) as x:
            raise CardError(f"this is not an experience: {x}") from None
        e._update()
        return e
