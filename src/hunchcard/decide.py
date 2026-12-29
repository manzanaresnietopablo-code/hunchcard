"""When to act, when to ask, when to stop."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Doubt:
    """Memory of recent misreadings. It rises with errors and settles again.

    This is a running average, not a feeling. Defaults come from
    experiments/doubt_signal.py.
    """

    level: float = 0.3
    rest: float = 0.3
    rate: float = 0.2
    maximum: float = 0.85

    def learn(self, was_wrong: bool) -> None:
        self.level = min(self.maximum, (1 - self.rate) * self.level + self.rate * bool(was_wrong))


@dataclass
class Decision:
    action: str  # "act" | "ask" | "get_permission"
    needed: float  # confidence needed to act
    reason: str


def decide(confidence: float, *, harm: float = 1.0, ask_cost: float = 0.3, irreversible: bool = False,
           doubt: Doubt | None = None, weight: float = 0.5, at_least: float | None = None) -> Decision:
    """Compare the value of acting with the value of asking.

    Being right is worth 1, being wrong costs `harm`, and asking costs `ask_cost`.
    Acting pays off only if  p - (1 - p) * harm  >=  1 - ask_cost.
    `at_least` replaces that calculation with a bar of yours, such as the one from
    Trust.limit_mistakes().
    """
    if not 0 <= confidence <= 1 or harm < 0 or not 0 <= ask_cost <= 1:
        raise ValueError("confidence and ask_cost go from 0 to 1, and harm cannot be negative")
    if irreversible:
        return Decision("get_permission", 1.0, "It cannot be undone, so a person decides, however sure the agent is.")
    needed = (1 - ask_cost + harm) / (1 + harm) if at_least is None else at_least
    if doubt:
        needed += weight * (doubt.level - doubt.rest)
    if confidence >= needed - 1e-9:
        return Decision("act", needed, f"Confidence {confidence:.0%} reaches the {needed:.0%} needed.")
    return Decision("ask", needed, f"Confidence {confidence:.0%} is below the {needed:.0%} needed.")
