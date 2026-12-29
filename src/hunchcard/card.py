"""The card: what an agent thinks it knows about someone, and why.

A card never carries a bare conclusion. It carries the evidence, so whoever
receives it recomputes the belief instead of trusting the sender.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timedelta, timezone

from .trust import START, Trust

VERSION = "0.2"
MAX_INFERRED = 0.95  # an inference is never presented as a certainty
SENSITIVE = {"emotion"}  # topics refused at work and in education
RESTRICTED_CONTEXTS = {"workplace", "education"}
DEFAULT_TTL = {"emotion": timedelta(hours=1)}
DEFAULT_FADE = {"emotion": 0.3}  # measured in experiments/changing_feelings.py
CHANGE = 0.03  # how likely a need is to change between two messages: experiments/changing_needs.py
LANG = re.compile(r"[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*")
OTHER_TTL = timedelta(days=30)
CLOCK_SKEW = timedelta(minutes=5)
STRANGER_LIMIT = 9.0  # odds: from 1:1, one unproven agent can take you to 90% at most


class CardError(ValueError):
    """The card breaks a rule of the specification."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _time(s: str) -> datetime:
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        raise CardError(f"not a date: {s!r}") from None
    if t.tzinfo is None:
        raise CardError(f"date without a time zone: {s!r}")
    return t


def _number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _text(x, name: str, limit: int = 1000) -> None:
    try:
        ok = isinstance(x, str) and 0 < len(x) <= limit and x.encode("utf-8") is not None
    except UnicodeEncodeError:
        ok = False
    if not ok:
        raise CardError(f"{name} must be a text of 1 to {limit} characters")


def evidence_id(channel: str, message: str, key: bytes | None = None) -> str:
    """Same message, same id, in any language and any library.

    Pass the id of the message if there is one. If you pass its text, also pass a
    `key` shared by your agents: anyone could guess a short text from a plain hash.
    """
    parts = [unicodedata.normalize("NFC", s) for s in (channel, message)]
    text = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    data = text.encode("utf-8")
    digest = hmac.new(key, data, hashlib.sha256) if key else hashlib.sha256(data)
    return digest.hexdigest()[:16]


@dataclass
class Evidence:
    """How one agent reads one message. likelihood[h] = how expected it is if h were true (0-1)."""

    id: str
    by: str
    note: str
    likelihood: dict[str, float]
    lang: str = "und"  # language of the message (BCP 47); "und" = not known

    @property
    def key(self) -> tuple[str, str]:
        return self.id, self.by


@dataclass
class Claim:
    """Competing explanations for one topic, with the evidence for each."""

    topic: str
    prior: dict[str, float]
    evidence: list[Evidence] = field(default_factory=list)
    stated: str | None = None  # what the person said; it wins over any inference
    stated_at: str | None = None
    stated_by: str | None = None  # the agent that heard the person say it
    expires: str = ""

    def __post_init__(self):
        if not self.expires:
            self.expires = _iso(_now() + DEFAULT_TTL.get(self.topic, OTHER_TTL))

    def expired(self, now: datetime | None = None) -> bool:
        return _time(self.expires) <= (now or _now())

    def believed_statement(self, trust: Trust | None = None) -> str | None:
        """What the person said, if the receiver knows the agent that heard it."""
        if self.stated is not None and (trust or Trust()).knows(self.stated_by):
            return self.stated
        return None

    def belief(self, trust: Trust | None = None) -> dict[str, float]:
        """What the evidence supports, for a receiver with this trust in each agent.

        Each message counts once: if several agents read it, their readings are
        averaged, weighted by trust, and it is worth as much as its most trusted
        reader. An agent without a record cannot move the odds by more than
        STRANGER_LIMIT on its own, however many messages it reports.
        """
        trust = trust or Trust()
        said = self.believed_statement(trust)
        if said is not None:
            return {said: 1.0}
        messages: dict[str, list[Evidence]] = {}
        for e in self.evidence:
            messages.setdefault(e.id, []).append(e)
        moves: dict[str, dict[str, float]] = {}  # how far each agent moves the belief
        for readings in messages.values():
            weights = [trust.weight(e.by) for e in readings]
            total = sum(weights)
            for e, w in zip(readings, weights):
                if w > 0:
                    move = moves.setdefault(e.by, dict.fromkeys(self.prior, 0.0))
                    for h in move:
                        move[h] += max(weights) * w / total * math.log(e.likelihood[h])
        if self.stated in self.prior and trust.weight(self.stated_by) > 0:
            # an unknown agent says the person said it: a hint, not a fact
            moves.setdefault(self.stated_by, dict.fromkeys(self.prior, 0.0))[self.stated] += (
                min(1.0, trust.weight(self.stated_by) / START) * math.log(STRANGER_LIMIT))
        # sharpness never applies to strangers: tuning must not widen their limit
        logs = {h: trust.sharpness * math.log(p) for h, p in self.prior.items()}
        for agent, move in moves.items():
            reach = max(move.values()) - min(move.values())
            scale = trust.sharpness if trust.proven(agent) else min(1.0, math.log(STRANGER_LIMIT) / reach) if reach else 1.0
            for h in logs:
                logs[h] += scale * move[h]
        top = max(logs.values())
        raw = {h: math.exp(v - top) for h, v in logs.items()}
        total = sum(raw.values())
        out = {h: v / total for h, v in raw.items()}
        best = max(out, key=out.get)
        if out[best] > MAX_INFERRED:
            rest = 1 - out[best]
            n = len(out) - 1
            out = {h: MAX_INFERRED if h == best else (1 - MAX_INFERRED) * (v / rest if rest > 0 else 1 / n) for h, v in out.items()}
        return out

    def best(self, trust: Trust | None = None) -> tuple[str, float]:
        b = self.belief(trust)
        h = max(b, key=b.get)
        return h, b[h]

    def options(self, trust: Trust | None = None, most: int = 2) -> list[str]:
        """What to offer when asking: "Is it about the refund or the delivery?" Always leave room for another answer.

        In our tests, when the agent was not sure, the right answer was one of the
        two likeliest at least 96% of the times (experiments/error_limit.py).
        """
        b = self.belief(trust)
        return sorted(b, key=b.get, reverse=True)[:most]

    def observe(self, ev: Evidence, fade: float | None = None, change: float = CHANGE) -> None:
        """Add a reading. An agent that reads the same message again adds nothing.

        People change the subject. `change` is how likely that is between two
        messages, and it limits how sure earlier messages can make anyone. Use 0 if
        the claim is about something that stays the same.

        What someone feels can change from one message to the next, so a new message
        weakens the earlier ones: each keeps `fade` of its weight, from 0 (only the
        last message counts) to 1 (all count the same). It replaces `change`, and it
        is 0.3 by default for "emotion". Add messages in the order they were written.
        """
        fade = DEFAULT_FADE.get(self.topic) if fade is None else fade
        if not 0 <= (0 if fade is None else fade) <= 1 or not 0 <= change < 1:
            raise ValueError("fade goes from 0 to 1, and change from 0 to less than 1")
        if any(e.key == ev.key for e in self.evidence):
            return
        new = all(e.id != ev.id for e in self.evidence)
        if new and fade is None:
            fade = self._keep(change)
        if new and fade < 1:
            self.evidence = [replace(e, likelihood={h: v**fade for h, v in e.likelihood.items()}) for e in self.evidence]
        self.evidence.append(ev)

    def _keep(self, change: float) -> float:
        """How much weight the past keeps if the subject may have changed with this probability."""
        moved, readers = dict.fromkeys(self.prior, 0.0), Counter(e.id for e in self.evidence)
        for e in self.evidence:
            for h in moved:
                moved[h] += START * math.log(e.likelihood[h]) / readers[e.id]
        top = max(moved.values())

        def belief(keep: float) -> dict[str, float]:
            raw = {h: p * math.exp(keep * (moved[h] - top)) for h, p in self.prior.items()}
            total = sum(raw.values())
            return {h: v / total for h, v in raw.items()}

        now = belief(1.0)
        best = max(now, key=now.get)
        goal = (1 - change) * now[best] + change * self.prior[best]
        if goal >= now[best]:
            return 1.0
        low, high = 0.0, 1.0
        for _ in range(40):
            mid = (low + high) / 2
            low, high = (mid, high) if belief(mid)[best] < goal else (low, mid)
        return high

    def correct(self, value: str, by: str) -> None:
        """The person says what is true, and agent `by` heard it. Any word they choose is valid."""
        self.stated, self.stated_at, self.stated_by = value, _iso(_now()), by

    def merge(self, other: "Claim") -> "Claim":
        if self.topic != other.topic or set(self.prior) != set(other.prior):
            raise CardError("only claims with the same topic and hypotheses can be merged")
        same = all(math.isclose(self.prior[h], other.prior[h], abs_tol=1e-9) for h in self.prior)
        prior = dict(self.prior) if same else {h: 1 / len(self.prior) for h in self.prior}
        found: dict[tuple[str, str], Evidence] = {}
        for e in [*self.evidence, *other.evidence]:
            old = found.get(e.key)
            # one agent, one message, two versions: keep the more cautious one
            if old is None or _caution(e) < _caution(old):
                found[e.key] = e
        said = max((c for c in (self, other) if c.stated is not None), key=lambda c: (_time(c.stated_at), c.stated, c.stated_by), default=None)
        return Claim(self.topic, prior, [found[k] for k in sorted(found)], said and said.stated, said and said.stated_at,
                     said and said.stated_by, min(self.expires, other.expires, key=_time))


def _caution(e: Evidence):
    v = e.likelihood.values()
    return (round(math.log(max(v) / min(v)), 12), json.dumps(asdict(e), sort_keys=True))


@dataclass
class Consent:
    """What the person agreed to. The default is: nothing leaves this agent."""

    share: bool = False
    topics: list[str] = field(default_factory=list)


@dataclass
class Card:
    subject: str  # a pseudonym, never a name or an email address
    author: str
    context: str = "personal"
    consent: Consent = field(default_factory=Consent)
    claims: list[Claim] = field(default_factory=list)
    hunchcard: str = VERSION

    def claim(self, topic: str) -> Claim | None:
        return next((c for c in self.claims if c.topic == topic), None)

    def belief(self, topic: str, trust: Trust | None = None) -> dict[str, float]:
        """The belief of whoever holds this card. By default it only knows its author."""
        claim = self.claim(topic)
        if claim is None:
            raise CardError(f"the card has no claim about {topic!r}")
        return claim.belief(trust or Trust(known={self.author}))

    def best(self, topic: str, trust: Trust | None = None) -> tuple[str, float]:
        b = self.belief(topic, trust)
        h = max(b, key=b.get)
        return h, b[h]

    def validate(self) -> "Card":
        if self.hunchcard != VERSION:
            raise CardError(f"unsupported version: {self.hunchcard!r}")
        for name in ("subject", "author", "context"):
            _text(getattr(self, name), name)
        if "@" in self.subject:
            raise CardError("subject must be a pseudonym, not an address")
        if self.consent.share is not True and self.consent.share is not False:
            raise CardError("consent.share must be true or false")
        if not isinstance(self.consent.topics, list):
            raise CardError("consent.topics must be a list")
        for t in self.consent.topics:
            _text(t, "a topic")
        for c in self.claims:
            _text(c.topic, "topic")
            if not isinstance(c.prior, dict) or not all(isinstance(e.likelihood, dict) for e in c.evidence):
                raise CardError("prior and likelihood must be objects")
            for h in c.prior:
                _text(h, "a hypothesis")
            for e in c.evidence:
                _text(e.id, "evidence id"), _text(e.by, "evidence by"), _text(e.note, "evidence note")
            for name in ("stated", "stated_by"):
                if getattr(c, name) is not None:
                    _text(getattr(c, name), name)
        if len({c.topic for c in self.claims}) != len(self.claims):
            raise CardError("one claim per topic")
        for c in self.claims:
            if c.topic in SENSITIVE and self.context in RESTRICTED_CONTEXTS:
                raise CardError(f"'{c.topic}' claims are not allowed in the context '{self.context}'")
            if len(c.prior) < 2:
                raise CardError("a claim needs at least two competing hypotheses")
            if not all(_number(p) and 0 < p < 1 for p in c.prior.values()) or not math.isclose(sum(c.prior.values()), 1, abs_tol=1e-6):
                raise CardError("prior must be probabilities that add up to 1")
            if len({e.key for e in c.evidence}) != len(c.evidence):
                raise CardError("the same reading appears twice")
            for e in c.evidence:
                if set(e.likelihood) != set(c.prior):
                    raise CardError("evidence must rate every hypothesis")
                if not all(_number(v) and 0.01 <= v <= 1 for v in e.likelihood.values()):
                    raise CardError("likelihoods must be between 0.01 and 1")
                if not isinstance(e.lang, str) or not LANG.fullmatch(e.lang):
                    raise CardError(f"not a language code: {e.lang!r}")
            if len({x is None for x in (c.stated, c.stated_at, c.stated_by)}) != 1:
                raise CardError("stated, stated_at and stated_by go together")
            if c.stated_at is not None and _time(c.stated_at) > _now() + CLOCK_SKEW:
                raise CardError("a statement cannot come from the future")
            _time(c.expires)
        return self

    def for_sharing(self, notes: bool = True) -> "Card":
        """The only card that may leave this agent: agreed topics, not expired.

        Notes often quote the person. Use notes=False when the card goes to
        another company or to anyone who should not read what the person wrote.
        """
        self.validate()
        if not self.consent.share:
            raise CardError("the person has not agreed to share this card")
        keep = [c for c in self.claims if c.topic in self.consent.topics and not c.expired()]
        if not notes:
            keep = [replace(c, evidence=[replace(e, note="(withheld)") for e in c.evidence]) for c in keep]
        return Card(self.subject, self.author, self.context, self.consent, keep)

    def merge(self, other: "Card") -> "Card":
        self.validate(), other.validate()
        if self.subject != other.subject or self.context != other.context:
            raise CardError("cards describe different people or contexts")
        topics = sorted({c.topic for c in [*self.claims, *other.claims]})
        merged = []
        for t in topics:
            a, b = self.claim(t), other.claim(t)
            merged.append(a.merge(b) if a and b else (a or b))
        # consent can only shrink when cards meet
        both = Consent(self.consent.share and other.consent.share, sorted(set(self.consent.topics) & set(other.consent.topics)))
        return Card(self.subject, self.author, self.context, both, merged)

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    @classmethod
    def from_dict(cls, d: dict) -> "Card":
        """Cards from outside are untrusted: anything malformed raises CardError."""
        try:
            if any(not c.get("expires") for c in d.get("claims", [])):
                raise CardError("a claim from outside needs its expiry date")
            claims = [Claim(**{**c, "evidence": [Evidence(**e) for e in c.get("evidence", [])]}) for c in d.get("claims", [])]
            card = cls(**{**d, "consent": Consent(**d.get("consent", {})), "claims": claims})
            return card.validate()
        except CardError:
            raise
        except (TypeError, AttributeError, KeyError, ValueError, OverflowError) as e:
            raise CardError(f"malformed card: {e}") from None

    @classmethod
    def from_json(cls, s: str) -> "Card":
        try:
            return cls.from_dict(json.loads(s))
        except json.JSONDecodeError as e:
            raise CardError(f"not JSON: {e}") from None


def merge_dicts(a: dict | None, b: dict | None) -> dict | None:
    """Merge two cards stored as plain dictionaries. Either may be None.

    The order does not matter and repeating a card changes nothing, so it can be
    used as the reducer of a shared state, for example in LangGraph.
    """
    if not a or not b:
        return a or b
    return Card.from_dict(a).merge(Card.from_dict(b)).to_dict()
