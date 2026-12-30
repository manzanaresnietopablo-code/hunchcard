"""What to do after each message of a person: act, ask, listen or call someone.

It never sees the words. A reader says what each message suggests, and Talk keeps the evidence of each thing
the person may need, decides, and remembers what was asked. `Listener`, in reader.py, puts a language model in
front of it. js/talk.js does exactly the same.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable

from .card import Card, CardError, Claim, Consent, Evidence
from .decide import decide
from .experience import Experience
from .trust import Trust

ELSE = .25  # how likely another need must be to ask about it when the message seems to be about one already attended
STAY = 0.85  # once a need is attended, how likely the next message is still about it. Chosen in experiments/whole_conversations.py
KINDS = ("", "thanks", "bye")


@dataclass
class Reading:
    """What one message suggests.

    parts: for each different thing in the message, how expected the message is under each need (0.01 to 1).
    yes, no: the needs that the person confirms or rejects when they answer the last question.
    clear: the needs that the message asks for in plain words ("let me speak to your boss"). They go before any guess.
    """
    parts: list[dict[str, float]] = field(default_factory=list)
    yes: list[str] = field(default_factory=list)
    no: list[str] = field(default_factory=list)
    kind: str = ""
    clear: list[str] = field(default_factory=list)


@dataclass
class Step:
    """What to do now. More than one thing can happen: act on one need and ask about another."""
    act: list[str] = field(default_factory=list)  # needs to attend now
    ask: list[str] = field(default_factory=list)  # one or two needs to offer: "is it X, Y, both or something else?"
    undo: list[str] = field(default_factory=list)  # needs that the person says were a mistake
    again: str | None = None  # more about a need already attended
    say: str = ""  # "more", "reword", "person", "thanks", "bye" or "ok"


def _flat(like: dict[str, float]) -> bool:
    return min(like.values()) > .35 * max(like.values())


def _load(d: dict[str, Any]) -> Claim:
    c = Claim(**{**d, "evidence": [Evidence(**e) for e in d["evidence"]]})
    Card("person", "agent", claims=[c]).validate()
    return c


def _top(like: dict[str, float]) -> str:
    return max(like, key=like.get)


class Talk:
    def __init__(self, needs: Iterable[str], *, by: str = "agent", channel: str = "", trust: Trust | None = None, usual: dict[str, float] | None = None, harm: float = 3, at_least: float | None = None, experience: Experience | None = None):
        """`harm`: how many times worse a mistake is than a success is good. `at_least` replaces it
        with a bar of yours. `usual`: how often people need each thing, if you know it. `channel`: a name for this conversation, so that its messages are not taken for those of another.
        `experience`: shared by all your conversations, it learns from the answers how often a hunch is right."""
        self.needs = list(dict.fromkeys(needs))
        if len(self.needs) < 2:
            raise CardError("a conversation needs at least two things that the person may need")
        self.by, self.channel, self.trust, self.bar = by, channel, trust or Trust(known={by}), decide(1, harm=harm, at_least=at_least).needed
        w = {k: float((usual or {}).get(k, 1.0 if usual is None else 0)) for k in self.needs}
        if not all(0 < v < float("inf") for v in w.values()):
            raise CardError("`usual` must give every need a number above 0")
        self.usual = {k: v / sum(w.values()) for k, v in w.items()}
        self.experience = experience
        self.bet: list[tuple[str, float | None, bool]] = []  # hunches to be settled by the next message: need, confidence (None if asked for clearly), something was attended before
        self.claim, self.waiting, self.closed = self._fresh(), [], []
        self.done: list[str] = []
        self.last: dict[str, list[str]] = {}
        self.tries = self.blanks = self.n = 0

    def _fresh(self, k: str | None = None) -> Claim:
        """A claim with no evidence yet. Right after a need is attended, people usually go on with it."""
        rest = 1 - self.usual.get(k, 0)
        return Claim("need", {x: v if k is None else STAY if x == k else (1 - STAY) * v / rest for x, v in self.usual.items()})

    def rank(self, claim: Claim | None = None) -> list[tuple[str, float]]:
        return sorted((claim or self.claim).belief(self.trust).items(), key=lambda x: -x[1])

    def _add(self, claim: Claim, id: str, like: dict[str, float], note: str = "-") -> None:
        claim.observe(Evidence(id, self.by, note, like))

    def _sure(self, p: float) -> float:
        return p if self.experience is None else self.experience.sure(p, bool(self.done))

    def _learn(self, yes: list[str], no: list[str], asked: list[str]) -> None:
        """What was asked is settled by the answer. What was done, by a complaint or by its absence."""
        for k, p, later in self.bet:
            if self.experience is not None and (k not in asked or yes or no):
                right = k in yes or (k not in asked and k not in no)
                self.experience.note_clear(right) if p is None else self.experience.note(p, right, later)
        self.bet = []

    def hear(self, r: Reading) -> Step:
        for p in r.parts:
            if set(p) != set(self.needs):
                raise CardError("each part must rate every need, and nothing else")
        if r.kind not in KINDS:
            raise CardError(f"kind must be one of {KINDS}")
        self.n += 1
        id, out, asked, told = f"{self.channel}:{self.n}" if self.channel else f"m{self.n}", Step(), self.last.get("asked", []), self.last.get("told", [])
        # a yes or a no only counts for what was asked or said: a careless reader must not put words in anyone's mouth
        said = [*asked, *told]
        no = [k for k in dict.fromkeys(r.no) if k in said]
        yes = [k for k in dict.fromkeys(r.yes) if k in said and k not in no]

        self._learn(yes, no, asked)
        before = bool(self.done)

        # the person's word goes first
        for k in no:
            if k in told and k in self.done:
                self.done.remove(k)
                out.undo.append(k)
                old = [c for c in self.closed if self.rank(c)[0][0] == k]
                self.closed = [c for c in self.closed if c not in old]
                self.claim = old[-1] if old and old[-1].stated is None else self._fresh()  # the rest of what it knew still counts
        if no:
            self._add(self.claim, id + "-no", {k: .01 if k in no else 1.0 for k in self.needs}, "the person said no")

        def settle(k: str) -> None:
            if k in self.done:
                out.again = out.again or k
            else:
                self.done.append(k)
                out.act.append(k)

        for k in yes:
            self.claim.correct(k, by=self.by)
            settle(k)
            self.closed.append(self.claim)
            self.claim = self._fresh(k)

        # then, what they ask for in plain words: older hints must not bury it
        clear, unsure = {}, []
        for k in dict.fromkeys(r.clear):
            part = next((p for p in r.parts if p.get(k, 0) >= .5), None)
            if part is None or k in yes or k in no:
                continue  # the reader contradicts itself, or this is already settled
            clear[k] = part
            c, known = self._fresh(), dict(self.rank())[k]
            self._add(c, id, part)
            if k in self.done:
                settle(k)
            elif (.95 if self.experience is None else self.experience.sure_clear()) >= self.bar - 1e-9:
                c.correct(k, by=self.by)
                settle(k)
                self.closed.append(c)
                self.bet.append((k, None, before))
                if not self.claim.evidence or known >= .12:  # it settles the doubt there was
                    self.claim = self._fresh(k)
            else:
                unsure.append(k)
                self.bet.append((k, None, before))
                self.waiting += [self.claim] if self.claim.evidence else []
                self.claim = c

        # last, what the message suggests. What only repeats the answer adds nothing
        news = [p for p in r.parts if not _flat(p) and _top(p) not in yes and p not in clear.values()]
        if news:
            top = self.rank()[0][0] if self.claim.evidence else None
            i = next((j for j, p in enumerate(news) if _top(p) == top), 0)
            self._add(self.claim, id, news[i])
            for j, p in enumerate(news):
                if j != i:
                    self.waiting.append(self._fresh())
                    self._add(self.waiting[-1], id, p)
        pending = []
        for c in [self.claim, *self.waiting]:
            k, p = self.rank(c)[0]
            if k in out.undo:  # they have just said that it was a mistake
                continue
            if (p if k in self.done else self._sure(p)) >= self.bar - 1e-9:
                if c.evidence and (news or c is not self.claim):
                    new = k not in self.done
                    if new:
                        self.bet.append((k, p, before))
                    settle(k)
                    if new:
                        self.closed.append(c)
                    # start again, so that what they needed before does not hide what comes next, but keep the hints of something else
                    if c is self.claim and (new or _top(c.evidence[-1].likelihood) == k):
                        self.claim = self._fresh(k)
            elif c is not self.claim or c.evidence:
                pending.append(c)
        self.waiting = [c for c in pending if c is not self.claim]

        # a need waiting to be cleared up goes before one with no clues
        def useful(c: Claim) -> bool:
            k, p = self.rank(c)[0]
            return p >= .25 and not (k in self.done and not news)

        now = next((c for c in pending if useful(c)), None)
        if now is not None and now is not self.claim:
            self.waiting = [c for c in self.waiting if c is not now] + ([self.claim] if self.claim.evidence and useful(self.claim) else [])
            self.claim = now
        if unsure:
            out.ask = [k for k in unsure if k not in self.done][:2]
        elif now is not None and (news or not clear and (no or yes or not r.kind)):
            ranked = self.rank()
            # what is already attended is not asked again
            left = [(k, p) for k, p in ranked if k not in self.done]
            options = [k for i, (k, p) in enumerate(left) if p >= (.12 if i else ELSE if ranked[0][0] in self.done else 0)][:2]  # never three: "both" would be a riddle
            if options:
                out.ask = options
                self.bet.append((options[0], left[0][1], before))
            else:
                out.again = out.again or ranked[0][0]
        hints = [_top(e.likelihood) for e in self.claim.evidence[-3:]]
        if out.again and news and not out.act and not out.ask and len(hints) == 3 and len(set(hints)) == 1 and hints[0] not in self.done:
            out.again, out.ask = None, hints[:1]  # three times in a row it sounded like something else
        if out.act:
            self.tries = 0
        if news or clear:
            self.blanks = 0
        if out.ask:
            self.tries += not out.act
            if self.tries > 3:
                out.ask, out.say = [], "person"
            elif asked and set(out.ask) == set(asked) and not news and not clear:
                out.ask, out.say = [], "reword"
        elif not out.act and not out.again:
            if r.kind:
                out.say = r.kind
            elif self.done and not out.undo:
                out.say = "ok"
            else:
                self.blanks += 1
                out.say = "person" if self.blanks > 4 else "more"
        self.last = {"asked": out.ask, "told": out.act} if out.ask else {"told": out.act} if out.act else {"asked": asked} if out.say == "reword" else {"told": told}
        return out

    def card(self, subject: str, *, agreed: bool = False, context: str = "customer service") -> Card:
        """Everything learned, ready to hand over: a claim for each need, "need", "need-2"... `agreed`: the person agreed to share it."""
        claims = [_load(asdict(c)) for c in [*self.closed, self.claim, *self.waiting] if c.evidence or c.stated is not None]
        for i, c in enumerate(claims):
            c.topic = "need" if not i else f"need-{i + 1}"
        return Card(subject, self.by, context, Consent(agreed, [c.topic for c in claims] if agreed else []), claims).validate()

    def to_dict(self) -> dict[str, Any]:
        """The state between two messages, for servers that keep nothing. It is yours: hand over a card() instead."""
        return {"needs": self.usual, "by": self.by, "channel": self.channel, "bar": self.bar, "claim": asdict(self.claim), "waiting": [asdict(c) for c in self.waiting],
                "closed": [asdict(c) for c in self.closed], "done": self.done, "last": self.last, "tries": self.tries, "blanks": self.blanks, "n": self.n, "bet": [list(b) for b in self.bet]}

    @classmethod
    def from_dict(cls, d: dict[str, Any], *, trust: Trust | None = None, experience: Experience | None = None) -> "Talk":
        try:
            t = cls(d["needs"], usual=d["needs"], by=d["by"], channel=d["channel"], trust=trust, at_least=float(d["bar"]), experience=experience)
            t.claim = _load(d["claim"])
            t.waiting, t.closed = ([_load(c) for c in d[k]] for k in ("waiting", "closed"))
            t.done = [k for k in d["done"] if k in t.needs]
            t.last = {k: [x for x in d["last"].get(k, []) if x in t.needs] for k in ("asked", "told") if k in d["last"]}
            t.bet = [(k, None if p is None else min(1.0, max(0.0, float(p))), bool(later)) for k, p, later in d.get("bet", []) if k in t.needs]
            t.tries, t.blanks, t.n = (int(d[k]) for k in ("tries", "blanks", "n"))
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            raise CardError(f"this is not the state of a conversation: {e}") from None
        if any(set(c.prior) != set(t.needs) for c in [t.claim, *t.waiting]) or not 0 < t.bar <= 1:
            raise CardError("this is not the state of a conversation")
        return t


def step_dict(s: Step) -> dict[str, Any]:
    return {k: v for k, v in asdict(s).items() if v}
