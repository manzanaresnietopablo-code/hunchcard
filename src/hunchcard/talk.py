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
SURE = .95  # with a better reader at hand, how sure the usual one must be to act without it
DOUBT = .1  # how likely a need that was only hinted at must be, to have the message read by a better reader
HINT = .4  # how likely a need that was only hinted at must be, to ask about it when they are leaving
STAY = 0.85  # once a need is attended, how likely the next message is still about it. Chosen in experiments/whole_conversations.py
KINDS = ("", "thanks", "bye")


@dataclass
class Reading:
    """What one message suggests.

    parts: for each different thing in the message, how expected the message is under each need (0.01 to 1).
    yes, no: the needs that the person confirms or rejects when they answer the last question.
    clear: the needs that the message leaves no doubt about, so that a careful person would start on them without asking
        ("let me speak to your boss"). They go before any guess.
    """
    parts: list[dict[str, float]] = field(default_factory=list)
    yes: list[str] = field(default_factory=list)
    no: list[str] = field(default_factory=list)
    kind: str = ""
    clear: list[str] = field(default_factory=list)
    upset: bool = False  # clearly angry or fed up with how they are being helped


@dataclass
class Step:
    """What to do now. More than one thing can happen: act on one need and ask about another."""
    act: list[str] = field(default_factory=list)  # needs to attend now
    ask: list[str] = field(default_factory=list)  # one or two needs to offer: "is it X, Y, both or something else?"
    undo: list[str] = field(default_factory=list)  # needs that the person says were a mistake
    again: str | None = None  # more about a need already attended
    say: str = ""  # "more", "reword", "person", "thanks", "bye" or "ok"
    upset: bool = False  # say something about it before anything else
    alarm: bool = False  # it is, or may be, one of the urgent needs: it goes before anything else


def _flat(like: dict[str, float]) -> bool:
    return min(like.values()) > .35 * max(like.values())


def _load(d: dict[str, Any]) -> Claim:
    c = Claim(**{**d, "evidence": [Evidence(**e) for e in d["evidence"]]})
    Card("person", "agent", claims=[c]).validate()
    return c


def _top(like: dict[str, float]) -> str:
    return max(like, key=like.get)


class Talk:
    def __init__(self, needs: Iterable[str], *, by: str = "agent", channel: str = "", trust: Trust | None = None, usual: dict[str, float] | None = None, harm: float = 3, at_least: float | None = None, experience: Experience | None = None,
                 to_person: Iterable[str] = (), urgent: Iterable[str] = (),
                 experts: dict[str, Experience | None] | None = None):
        """`harm`: how many times worse a mistake is than a success is good. `at_least` replaces it
        with a bar of yours. `usual`: how often people need each thing, if you know it. `channel`: a name for this conversation, so that its messages are not taken for those of another.
        `experience`: shared by all your conversations, it learns from the answers how often a hunch is right. `to_person`: needs that
        always go to a person, such as a legal threat. `urgent`: the same,
        and as soon as a message may be about it, without asking first: better a false alarm than a missed emergency.
        `experts`: other readers that may take a message, by name, each one with its own experience."""
        self.needs = list(dict.fromkeys(needs))
        if len(self.needs) < 2:
            raise CardError("a conversation needs at least two things that the person may need")
        self.by, self.channel, self.trust, self.bar = by, channel, trust or Trust(known={by, *(experts or ())}, weights={k: 1.0 for k in experts or ()}), decide(1, harm=harm, at_least=at_least).needed
        w = {k: float((usual or {}).get(k, 1.0 if usual is None else 0)) for k in self.needs}
        if not all(0 < v < float("inf") for v in w.values()):
            raise CardError("`usual` must give every need a number above 0")
        self.usual = {k: v / sum(w.values()) for k, v in w.items()}
        self.experience, self.experts, self.reader = experience, dict(experts or {}), by  # reader: who read the last message
        self.to_person, self.upset = [k for k in self.needs if k in {*to_person, *urgent}], 0
        self.urgent = [k for k in self.needs if k in set(urgent)]
        self.bet: list[tuple[str, float, int]] = []  # hunches to be settled by the next message: need, confidence and kind, as in Experience
        self.claim, self.waiting, self.closed = self._fresh(), [], []
        self.done: list[str] = []
        self.last: dict[str, list[str]] = {}
        self.trial: list[tuple[str, float, int]] = []  # what the usual reader would have bet, if a better one is going to read
        self.denied: list[str] = []
        self.hints: dict[str, float] = {}
        self.tries = self.blanks = self.n = 0

    def _fresh(self, k: str | None = None) -> Claim:
        """A claim with no evidence yet. Right after a need is attended, people usually go on with it."""
        rest = 1 - self.usual.get(k, 0)
        return Claim("need", {x: v if k is None else STAY if x == k else (1 - STAY) * v / rest for x, v in self.usual.items()})

    def rank(self, claim: Claim | None = None) -> list[tuple[str, float]]:
        return sorted((claim or self.claim).belief(self.trust).items(), key=lambda x: -x[1])

    def _add(self, claim: Claim, id: str, like: dict[str, float], note: str = "-") -> None:
        claim.observe(Evidence(id, self.reader, note, like))

    @property
    def _book(self) -> Experience | None:
        """What is known about whoever read the last message."""
        return self.experience if self.reader == self.by else self.experts[self.reader]

    def _sure(self, p: float, kind: int | None = None) -> float:
        if self._book is None:
            return .95 if kind == 3 else p
        return self._book.sure(p, int(bool(self.done)) if kind is None else kind)

    def _alone(self, like: dict[str, float], k: str) -> float:
        """How likely a need is by a single message, without the rest of the conversation."""
        return like[k] * self.usual[k] / sum(like[x] * self.usual[x] for x in self.needs)

    def _taught(self, r: Reading) -> None:
        """A better reader has read what the usual one was going to misread, or not: a lesson for free."""
        sees = {k for k in self.needs if k in r.clear or any(not _flat(p) and self._alone(p, k) >= .8 for p in r.parts)}
        for k, p, kind in self.trial:
            if self.experience is not None and (sees or kind == 2):  # a message that says nothing does not settle what came before it
                self.experience.note(p, k in sees, kind)

    def _learn(self, yes: list[str], no: list[str], asked: list[str]) -> None:
        """What was asked is settled by the answer. What was done, by a complaint or by its absence."""
        for k, p, later in self.bet:
            if self._book is not None and (k not in asked or yes or no):
                right = k in yes or (k not in asked and k not in no)
                self._book.note(p, right, later)
        self.bet = []

    def hear(self, r: Reading, by: str | None = None) -> Step:
        """`by`: the expert that read this message, if it was not the usual reader."""
        if by not in (None, self.by) and by not in self.experts:
            raise CardError(f"{by!r} is not one of the experts")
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

        self._learn(yes, no, asked)  # about what the reader of the message before said
        self.reader = by or self.by
        if by not in (None, self.by):
            self._taught(r)
        self.trial = []
        self.upset += r.upset
        out.upset = bool(r.upset)
        before = bool(self.done)

        # the person's word goes first
        for k in no:
            if k in told and k in self.done:
                self.done.remove(k)
                out.undo.append(k)
                old = [c for c in self.closed if self.rank(c)[0][0] == k]
                self.closed = [c for c in self.closed if c not in old]
                self.claim = old[-1] if old and old[-1].stated is None else self._fresh()  # the rest of what it knew still counts
        self.denied += [k for k in no if k not in self.denied]
        if no:
            self._add(self.claim, id + "-no", {k: .01 if k in no else 1.0 for k in self.needs}, "the person said no")

        def settle(k: str) -> None:
            if k in self.done:
                out.again = out.again or k
            else:
                self.done.append(k)
                out.act.append(k)

        for k in yes:
            self.claim.correct(k, by=self.reader)
            settle(k)
            self.closed.append(self.claim)
            self.claim = self._fresh(k)

        # then, what leaves no doubt to the reader: older hints must not bury it. Experience learns if that can be believed
        clear, unsure = {}, []
        # once they have said that it is not that, it takes a stronger sign to raise the alarm again, but it can be raised
        worry = {k: max((p[k] for p in r.parts if not _flat(p)), default=0) for k in self.urgent}
        alarm = [k for k, p in worry.items() if p >= (.8 if k in self.denied else .5)]
        for k in dict.fromkeys([*alarm, *r.clear]):
            part = next((p for p in r.parts if p.get(k, 0) >= .5), None)
            if part is None or k in yes or k in no:
                continue  # the reader contradicts itself, or this is already settled
            p = self._alone(part, k)
            sure = 1.0 if k in alarm else self._sure(p, 3)
            if sure < .5 and k not in self.done:
                continue  # with this reader it means little: one more hint
            clear[k] = part
            c, known = self._fresh(), dict(self.rank())[k]
            self._add(c, id, part)
            if k in self.done:
                settle(k)
            elif k in alarm or sure >= self.bar - 1e-9 and k not in self.denied:
                c.correct(k, by=self.reader)
                settle(k)
                self.closed.append(c)
                self.bet += [] if k in alarm else [(k, p, 3)]
                if not self.claim.evidence or known >= .12:  # it settles the doubt there was
                    self.claim = self._fresh(k)
            else:
                unsure.append(k)
                self.bet.append((k, p, 3))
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
        # a sign that is not clear is asked about at once: waiting for them to say more is how it gets missed
        doubt = [k for k, p in worry.items() if p >= .25 and k not in self.done and k not in self.denied]
        out.alarm = bool(doubt) or any(k in out.act for k in self.urgent)
        if doubt:
            out.ask = doubt[:1]
        elif unsure:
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
        # taken for more of the same, but the message on its own says something else. It often comes up again by itself, so it is
        # only asked about when they are leaving: "before you go, did you also need...?" And only with experience, which learns if
        # these hints are worth anything: without it, people with a single need got a question for nothing
        if before and news:
            x = _top(news[0])
            self.hints[x] = max(self.hints.get(x, 0), self._alone(news[0], x))
        if self._book is not None and r.kind and not (out.act or out.ask or out.undo or no):
            missed = sorted(((self._sure(p, 2), k, p) for k, p in self.hints.items() if k not in self.done and k not in self.denied), reverse=True)[:1]
            if missed and missed[0][0] >= HINT:
                _, k, p = missed[0]
                out.ask, self.claim = [k], self._fresh()
                self.bet.append((k, p, 2))
        hints = [_top(e.likelihood) for e in self.claim.evidence[-3:]]
        if out.again and news and not out.act and not out.ask and len(hints) == 3 and len(set(hints)) == 1 and hints[0] not in self.done:
            out.again, out.ask = None, hints[:1]  # three times in a row it sounded like something else
        if out.act:
            self.tries = 0
        if news or clear:
            self.blanks = 0
        if out.ask:
            self.tries += not out.act
            if self.tries > (1 if self.upset else 3):  # someone who is fed up does not need a third question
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
                out.say = "person" if self.blanks > (1 if self.upset else 4) else "more"
        if any(k in self.to_person for k in out.act):
            out.ask, out.say = [], "person"
        self.bet = [b for b in self.bet if b[0] in out.ask or b[0] in out.act]  # what was not said in the end cannot be settled
        self.last = {"asked": out.ask, "told": out.act} if out.ask else {"told": out.act} if out.act else {"asked": asked} if out.say == "reword" else {"told": told}
        return out

    def doubts(self, r: Reading) -> bool:
        """Would this reading make it ask, get lost or call a person? Then a better reader is worth its price.

        The conversation does not change. If a better reader takes the message, hear() teaches the usual one with it."""
        t = Talk.from_dict(self.to_dict(), trust=self.trust, experience=self.experience, experts=self.experts)
        t.bet = []  # nothing is learned from a rehearsal
        s = t.hear(r)
        self.trial = [(k, p, kind) for k, p, kind in t.bet] + [(k, p, 2) for k, p in t.hints.items() if p > self.hints.get(k, 0) and k not in t.done]
        if s.ask or s.say in ("more", "reword", "person"):
            return True
        if any(k in s.act and t._sure(p, kind) < SURE for k, p, kind in t.bet):
            return True  # sure enough to act if there was nobody better, but there is
        # taken for more of the same, but with a hint of something else
        return any(k not in t.done and k not in t.denied and p > self.hints.get(k, 0) and t._sure(p, 2) >= DOUBT for k, p in t.hints.items())

    def card(self, subject: str, *, agreed: bool = False, context: str = "customer service") -> Card:
        """Everything learned, ready to hand over: a claim for each need, "need", "need-2"... `agreed`: the person agreed to share it."""
        claims = [_load(asdict(c)) for c in [*self.closed, self.claim, *self.waiting] if c.evidence or c.stated is not None]
        for i, c in enumerate(claims):
            c.topic = "need" if not i else f"need-{i + 1}"
        return Card(subject, self.by, context, Consent(agreed, [c.topic for c in claims] if agreed else []), claims).validate()

    def note(self) -> str:
        """What a person needs to know to take over, without a word of what was said."""
        said = {c.stated for c in self.closed if c.stated is not None}
        lines = [f"Needs: {k} ({'they said so' if k in said else 'inferred, and they did not deny it'})." for k in self.done]
        k, p = self.rank()[0]
        if self.claim.evidence and k not in self.done and p >= .25:
            lines.append(f"Maybe also: {k} ({p:.0%}, not confirmed).")
        if rejected := [k for k in self.denied if k not in self.done]:
            lines.append(f"They said it is not about: {', '.join(rejected)}.")
        if self.upset:
            lines.append("They are upset with how they were helped.")
        return " ".join(lines) or "Nothing is clear yet."

    def to_dict(self) -> dict[str, Any]:
        """The state between two messages, for servers that keep nothing. It is yours: hand over a card() instead."""
        return {"needs": self.usual, "by": self.by, "channel": self.channel, "bar": self.bar, "claim": asdict(self.claim), "waiting": [asdict(c) for c in self.waiting],
                "closed": [asdict(c) for c in self.closed], "done": self.done, "last": self.last, "tries": self.tries, "blanks": self.blanks, "n": self.n, "bet": [list(b) for b in self.bet], "denied": self.denied, "hints": self.hints, "to_person": self.to_person, "urgent": self.urgent, "upset": self.upset, "reader": self.reader, "experts": list(self.experts)}

    @classmethod
    def from_dict(cls, d: dict[str, Any], *, trust: Trust | None = None, experience: Experience | None = None, experts: dict[str, Experience | None] | None = None) -> "Talk":
        try:
            t = cls(d["needs"], usual=d["needs"], by=d["by"], channel=d["channel"], trust=trust, at_least=float(d["bar"]), experience=experience, to_person=d.get("to_person", ()), urgent=d.get("urgent", ()),
                    experts=experts or dict.fromkeys(d.get("experts", ())))
            t.upset = int(d.get("upset", 0))
            t.reader = d["reader"] if d.get("reader") in t.experts else t.by
            t.claim = _load(d["claim"])
            t.waiting, t.closed = ([_load(c) for c in d[k]] for k in ("waiting", "closed"))
            t.done = [k for k in d["done"] if k in t.needs]
            t.last = {k: [x for x in d["last"].get(k, []) if x in t.needs] for k in ("asked", "told") if k in d["last"]}
            t.bet = [(k, min(1.0, max(0.0, float(p))), min(3, max(0, int(later)))) for k, p, later in d.get("bet", []) if k in t.needs]
            t.denied = [k for k in d.get("denied", []) if k in t.needs]
            t.hints = {k: min(1.0, max(0.0, float(p))) for k, p in d.get("hints", {}).items() if k in t.needs}
            t.tries, t.blanks, t.n = (int(d[k]) for k in ("tries", "blanks", "n"))
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            raise CardError(f"this is not the state of a conversation: {e}") from None
        if any(set(c.prior) != set(t.needs) for c in [t.claim, *t.waiting]) or not 0 < t.bar <= 1:
            raise CardError("this is not the state of a conversation")
        return t


def step_dict(s: Step) -> dict[str, Any]:
    return {k: v for k, v in asdict(s).items() if v}
