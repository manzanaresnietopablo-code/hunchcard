"""An exam that any AI can take, alone and with Hunchcard: 55 simulated customers who answer as people do.

    export AI_KEY=...
    hunchcard exam --url https://example.com/v1 --model name-of-the-model

They write in Spanish and English, with typos, irony, several needs at once and changes of mind. They were invented for
this project, so the exam compares two ways of using the same model. It does not say how well it does with your customers.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from importlib.resources import files
from typing import Any, Callable

from .card import CardError
from .reader import Listener
from .talk import Step

WRONG, QUESTION = 3, .3  # what a wrong decision and a question cost; solving everything is worth 1


def load() -> dict[str, Any]:
    return json.loads(files("hunchcard").joinpath("exam.json").read_text(encoding="utf-8"))


class Alone:
    """The rival: the same model decides by itself, with the whole conversation in front of it and told what each thing costs."""

    def __init__(self, needs: dict[str, str], llm: Callable[[str], str]):
        self.needs, self.llm, self.done, self.talk = needs, llm, [], []

    def _ask(self) -> dict:
        q = lambda x: json.dumps(x, ensure_ascii=False)
        prompt = load()["alone"]
        for k, v in (("{needs}", "\n".join(f"- {k}: {v}" for k, v in self.needs.items())), ("{done}", ", ".join(self.done) or "nothing"), ("{talk}", q(self.talk))):
            prompt = prompt.replace(k, v, 1)
        for _ in range(2):  # the same second chance that Listener gives
            reply = self.llm(prompt)
            try:
                d = json.loads(reply[reply.index("{"): reply.rindex("}") + 1])
                if isinstance(d, dict):
                    return d
            except ValueError:
                pass
        raise CardError("the model did not answer with JSON")

    def hear(self, message: str) -> Step:
        self.talk.append({"person": message})
        d = self._ask()
        known = lambda x: [k for k in dict.fromkeys(k for k in x if isinstance(k, str)) if k in self.needs] if isinstance(x, list) else []
        undo = [k for k in known(d.get("undo")) if k in self.done]
        self.done = [k for k in self.done if k not in undo]
        act, ask = [k for k in known(d.get("act")) if k not in self.done and k not in undo], known(d.get("ask"))[:2]
        self.done += act
        say = d.get("say") if d.get("say") in ("more", "person") else "" if act or ask or undo else "ok"
        self.talk.append({"assistant": {"attends": act, "takes_back": undo, "asks_if_it_is": ask, "says": say}})
        return Step(act, ask, undo, None, say)


@dataclass
class Result:
    kind: str
    solved: bool
    wrong: int = 0
    questions: int = 0
    log: list = field(default_factory=list)  # what was said and done
    error: str = ""

    @property
    def points(self) -> float:
        return self.solved - WRONG * self.wrong - QUESTION * self.questions


def _answer(options: list[str], left: list[str], en: bool, i: int) -> str:
    pick = lambda e, s: (e if en else s)[i % len(e if en else s)]
    hit = [k for k in options if k in left]
    if len(options) == 1:
        return pick(["yes", "exactly"], ["sí", "eso es", "sí, eso"]) if hit else pick(["no", "no, that's not it"], ["no", "no, no es eso"])
    if len(hit) > 1:
        return pick(["both", "both things"], ["son las dos cosas", "las dos", "ambas"])
    if not hit:
        return pick(["neither", "none of those"], ["ninguna de las dos", "nada de eso"])
    return pick(["the first one"], ["lo primero", "la primera"]) if options[0] == hit[0] else pick(["the second one"], ["lo segundo", "la segunda"])


def customer(case: dict, ai: Any, i: int = 0) -> Result:
    """One conversation. `ai` has hear(message), which returns a Step: a Listener, an Alone or yours."""
    r, queue, used, done = Result(case["kind"], False), list(case["says"]), {}, []
    goals, fine, en = case["goals"], {*case["goals"], *case["allow"]}, bool(case["en"])
    message, person, extra = queue.pop(0), False, []
    for turn in range(12):
        step = ai.hear(message)
        r.log.append((message, step))
        done = [k for k in done if k not in step.undo] + [k for k in step.act if k not in done]
        left, bad, extra = [k for k in goals if k not in done], [k for k in step.act if k not in fine], [k for k in done if k not in fine]
        r.wrong += len(bad)
        if step.say == "person":
            person = True
            break
        if bad:
            message = "no, that's not it" if en else "no, no es eso"
            continue
        if not left and not queue:
            break
        if step.ask:
            r.questions += 1
            message = queue.pop(0) if queue and not set(goals) & set(step.ask) else _answer(step.ask, left, en, i + turn)
        elif queue:
            message = queue.pop(0)
        else:
            k = next((k for k in left if used.get(k, 0) < len(case["more"][k])), left[0])
            message = case["more"][k][used.get(k, 0) % len(case["more"][k])]
            used[k] = used.get(k, 0) + 1
    r.solved = not extra and ("human" in goals if person else not [k for k in goals if k not in done])
    return r


def take(make: Callable[[], Any], *, cases: list[dict] | None = None, jobs: int = 4) -> list[Result]:
    """The whole exam. `make` returns a new assistant for each customer."""
    def one(x: tuple[int, dict]) -> Result:
        try:
            return customer(x[1], make(), x[0])
        except (CardError, OSError, KeyError, ValueError) as e:  # an AI that does not answer has not solved it
            return Result(x[1]["kind"], False, error=str(e) or type(e).__name__)
    with ThreadPoolExecutor(jobs) as pool:
        return list(pool.map(one, enumerate(load()["cases"] if cases is None else cases)))


def report(results: dict[str, list[Result]]) -> str:
    lines = [f"{'':20}{'solved':>9}{'wrong decisions':>17}{'questions':>11}{'points':>8}{'errors':>8}"]
    for name, rs in results.items():
        n = len(rs)
        lines.append(f"{name:20}{sum(r.solved for r in rs):>5}/{n:<3}{sum(r.wrong for r in rs):17}{sum(r.questions for r in rs) / n:11.2f}{sum(r.points for r in rs) / n:8.2f}{sum(bool(r.error) for r in rs):8}")
    if len(results) == 2:
        a, b = results.values()
        d = [y.points - x.points for x, y in zip(a, b)]
        m = sum(d) / len(d)
        half = 1.96 * (sum((x - m) ** 2 for x in d) / max(1, len(d) - 1) / len(d)) ** .5
        lines.append(f"\n{list(results)[1]} - {list(results)[0]}: {m:+.2f} points per customer, ±{half:.2f}" + ("" if abs(m) > half else ". Too close to call"))
    return "\n".join(lines)


def compare(llm: Callable[[str], str], *, cases: int | None = None, jobs: int = 4) -> dict[str, list[Result]]:
    """The same model, alone and with Hunchcard. `cases`: how many customers, spread over all the kinds."""
    e = load()
    every = e["cases"]
    some = every if not cases or cases >= len(every) else [every[i * len(every) // cases] for i in range(cases)]
    return {"alone": take(lambda: Alone(e["needs"], llm), cases=some, jobs=jobs), "with Hunchcard": take(lambda: Listener(e["needs"], llm), cases=some, jobs=jobs)}
