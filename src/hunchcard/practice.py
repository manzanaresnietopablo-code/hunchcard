"""Practice with past conversations before talking to anyone: how sure to be before acting, and how much to believe the reader.

    cases = [([{"refund": 1, "delivery": 0.1}, ...], {"refund"}), ...]     # what the reader said of each message, and what they needed
    settings = tune(cases, usual={"refund": 30, "delivery": 70})
    Listener(needs, llm, **settings)
"""
from __future__ import annotations

import random
from typing import Any, Iterable

from .card import CardError
from .talk import Reading, Talk
from .trust import Trust

BARS, WEIGHTS = (.5, .6, .7, .8, .875, .925, .95, .98), (.4, .7, 1)


def rehearse(ai: Any, messages: list[dict[str, float]], goals: Iterable[str], rng: random.Random, misheard: float = .05, quiet: float = 0) -> tuple[bool, int, int, int, bool]:
    """One past conversation again, now with questions. The customer says the messages in order, answers the truth when asked, and
    complains if the wrong thing is attended. A share of the answers, `misheard`, is understood the wrong way round, and a share of
    the mistakes, `quiet`, gets no complaint.

    Returns: everything solved, wrong decisions, questions, messages said, a person was called.
    """
    goals, queue, over = set(goals), list(messages), False
    left, wrong, asks, called, turn, told = set(goals), 0, 0, False, Reading([queue.pop(0)]), 1
    for _ in range(60):
        step = ai.hear(turn)
        bad = [k for k in step.act if k not in goals]
        left -= set(step.act)
        wrong += len(bad)
        if step.say == "person":
            called = True
            break
        if bad and quiet and rng.random() < quiet:
            bad = []
        turn = Reading(no=bad)
        if step.ask:
            asks += 1
            yes, no = [k for k in step.ask if k in goals], [k for k in step.ask if k not in goals]
            if rng.random() < misheard:
                yes, no = no, yes
            turn.yes, turn.no = yes, [*no, *(k for k in bad if k not in no and k not in yes)]
        if not turn.yes and not turn.no:
            if over:
                break
            over = not queue  # when there is nothing left to say, they thank and leave
            turn = Reading([queue.pop(0)]) if queue else Reading(kind="thanks")
            told += not over
    return not left, wrong, asks, told, called


def tune(cases: list[tuple[list[dict[str, float]], Iterable[str]]], *, usual: dict[str, float] | None = None, harm: float = 3, question: float = .3,
         by: str = "agent") -> dict[str, Any]:
    """The options for Talk or Listener that would have worked best. Solving everything is worth 1, a wrong decision costs `harm` and a question `question`.

    Use conversations that are like the ones to come, read by the same reader. With few of them the result is a rough guess.
    """
    cases = [(m, set(g)) for m, g in cases if m]
    if not cases:
        raise CardError("tune needs past conversations")
    needs = list(cases[0][0][0])

    def points(x: tuple[float, float]) -> float:
        rng, total = random.Random(5), 0.0
        for messages, goals in cases:
            solved, wrong, asks, *_ = rehearse(Talk(needs, **options(x)), messages, goals, rng)
            total += solved - harm * wrong - question * asks
        return total

    def options(x: tuple[float, float]) -> dict[str, Any]:
        return {"at_least": x[0], "trust": Trust(known={by}, weights={by: x[1]}), "usual": usual, "by": by}

    return options(max(((b, w) for b in BARS for w in WEIGHTS), key=points))
