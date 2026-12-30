import json
from pathlib import Path

import pytest

from hunchcard import Card, CardError, Experience, Listener, Reading, Talk, connect, tune
from hunchcard import exam
from hunchcard.cli import main
from hunchcard.reader import guide, turn_prompt, turn_reading
from hunchcard.talk import step_dict

VECTORS = json.loads((Path(__file__).parent / "talk_vectors.json").read_text(encoding="utf-8"))
NEEDS = {"refund": "get money back", "delivery": "know where an order is", "invoice": "get an invoice"}


def rate(*ks, no=0.05):
    return {k: 1.0 if k in ks else no for k in NEEDS}


def test_same_steps_as_javascript_and_state_can_travel():
    shared = Experience("a")
    for v in VECTORS["talks"]:
        e = shared if v["shared"] else None
        t = Talk(v["needs"], at_least=v["bar"], usual=v["usual"], experience=e)
        for turn in v["turns"]:
            assert step_dict(t.hear(Reading(**turn["reading"]))) == turn["step"]
            assert t.done == turn["done"]
            assert t.rank()[0][1] == pytest.approx(turn["rank"][1])
            t = Talk.from_dict(json.loads(json.dumps(t.to_dict())), experience=e)
        Card.from_json(t.card("p1").to_json())
    for p in VECTORS["prompt"]:
        assert turn_prompt(p["message"], p["needs"], p["last"], p["before"]) == p["result"]


def test_what_is_asked_for_clearly_goes_first():
    """It happened to a real person: "I would like to speak to your boss" was buried by older hints."""
    needs = ["change", "refund", "complaint", "human"]
    like = lambda **k: {n: k.get(n, .03) for n in needs}
    t = Talk(needs)
    for _ in range(3):
        assert set(t.hear(Reading([like(change=1, refund=.9)])).ask) == {"change", "refund"}
    step = t.hear(Reading([like(complaint=1, human=.95)], clear=["human"]))
    assert step.act == ["human"] and not step.ask
    assert Talk(needs).hear(Reading([like(refund=1)], clear=["human"])).act == []  # the reader contradicts itself
    assert Talk(needs, at_least=.99).hear(Reading([like(human=1)], clear=["human"])).ask == ["human"]


def test_it_does_not_ask_about_what_is_already_attended():
    t = Talk(NEEDS)
    t.hear(Reading([rate("refund")], clear=["refund"]))
    for r in (rate("refund", no=.3), rate("refund", "invoice", no=.3), rate(no=.9)):
        assert "refund" not in t.hear(Reading([r])).ask


def test_experience():
    e = Experience("a")
    assert e.sure(.7) == pytest.approx(.7)
    for _ in range(60):
        e.note(.7, True)
    assert e.sure(.7) > .925 > .8 > e.sure(.2) and len(e) == 60
    t = Talk(NEEDS, experience=e)
    assert t.hear(Reading([rate("refund", no=.1)])).act == ["refund"]
    n = len(e)
    t.hear(Reading(no=["refund"]))
    assert len(e) == n + 1 and sum(r for r, _ in e.seen.values()) == 60  # the complaint counts as a mistake
    bad = Experience("b")
    for _ in range(60):
        bad.note(.9, False)
        bad.note_clear(False)
    assert bad.sure(.9) < .5 and bad.sure_clear() < .6
    new = Experience("c").merge(e)
    once = new.to_dict()
    assert new.merge(e).merge(Experience("d").merge(e)).to_dict() == once and new.sure(.7) > .9 and len(new) == 0
    assert Experience.from_dict(json.loads(json.dumps(once))).w == pytest.approx(new.w)
    for x in ({}, None, {**once, "seen": [[1, 0, 5, 2]]}, {**once, "clear": [3, 1]}, {**once, "seen": [[1, 0, True, 2]]}):
        with pytest.raises(CardError):
            Experience.from_dict(x)


def test_both_neither_and_mistakes():
    t = Talk(NEEDS)
    step = t.hear(Reading([rate("refund", "invoice")]))
    assert sorted(step.ask) == ["invoice", "refund"]
    assert sorted(t.hear(Reading(yes=step.ask)).act) == ["invoice", "refund"]
    t = Talk(NEEDS, at_least=.5)
    assert t.hear(Reading([rate("refund")])).act == ["refund"]
    step = t.hear(Reading(no=["refund"]))
    assert step.undo == ["refund"] and t.done == [] and t.rank()[0][0] != "refund"
    assert Talk(NEEDS).hear(Reading([rate(no=1)], yes=["invoice"])).act == []  # nobody asked about the invoice


def test_a_new_need_is_not_hidden_by_the_old_one():
    t = Talk(NEEDS)
    for _ in range(4):
        t.hear(Reading([rate("refund", no=.01)]))
    assert t.done == ["refund"]
    steps = [t.hear(Reading([rate("invoice", no=.01)])) for _ in range(3)]
    assert any("invoice" in s.ask + s.act for s in steps)


def test_a_card_for_each_need():
    t = Talk(NEEDS, by="ai-1", channel="chat-7")
    t.hear(Reading([rate("refund"), rate("invoice")]))
    card = t.card("customer-1", agreed=True)
    assert [c.topic for c in card.claims] == ["need", "need-2"]
    assert card.claims[0].evidence[0].id == card.claims[1].evidence[0].id == "chat-7:1"
    assert card.for_sharing().claims
    with pytest.raises(CardError):
        t.card("customer-1").for_sharing()


@pytest.mark.parametrize("bad", [{}, {"needs": 3}, None, "x"])
def test_bad_states(bad):
    with pytest.raises(CardError):
        Talk.from_dict(bad)
    good = Talk(NEEDS).to_dict()
    for k, v in {"bar": 7, "claim": {}, "waiting": [3], "tries": "many", "needs": {"a": 1, "b": 1}}.items():
        with pytest.raises(CardError):
            Talk.from_dict({**good, k: v})


def test_bad_readings():
    with pytest.raises(CardError):
        Talk(["one"])
    with pytest.raises(CardError):
        Talk(NEEDS, usual={"refund": 1})
    for r in (Reading([{"refund": 1}]), Reading([{**rate(), "x": 1}]), Reading(kind="hello")):
        with pytest.raises(CardError):
            Talk(NEEDS).hear(r)
    for reply in ("", "sorry", "{}", '{"parts": []}', '{"parts": [{"refund": "a lot"}]}', '{"parts": [3]}', '{"parts": [{"refund": NaN, "delivery": 1, "invoice": 1}]}'):
        with pytest.raises(CardError):
            turn_reading(reply, NEEDS)
    r = turn_reading("Sure! " + json.dumps({"parts": [{"refund": 9, "delivery": -1, "invoice": .5}], "yes": ["nothing", "refund"], "no": "x", "kind": "script"}), NEEDS)
    assert r == Reading([{"refund": 1, "delivery": .01, "invoice": .5}], ["refund"], [], "")


def test_listener_with_any_model():
    replies = iter(["oops", json.dumps({"parts": [rate("refund", "invoice")]}), json.dumps({"parts": [rate(no=1)], "yes": ["refund"]})])
    seen = []
    listener = Listener(NEEDS, lambda p: seen.append(p) or next(replies))
    step = listener.hear("hola")
    assert "both" in listener.guide(step) and len(seen) == 2
    step = listener.hear("the first one")
    assert step.act == ["refund"] and "Attend to" in listener.guide(step)
    assert "asked the person if it was about: refund, invoice" in seen[-1] and "hola" in seen[-1]
    for say in ("more", "reword", "person", "thanks", "bye", "ok"):
        assert guide(type(step)(say=say), NEEDS)


def test_connect_only_with_https():
    with pytest.raises(ValueError):
        connect("http://example.com/v1", "m")
    connect("http://localhost:11434/v1", "m")


class Knows:
    """An AI that understands everything: it acts on the first thing that the customer needs."""
    def __init__(self, goals):
        self.left = list(goals)

    def hear(self, _):
        from hunchcard import Step
        return Step(act=[self.left.pop(0)]) if self.left else Step(say="ok")


def test_exam():
    e = exam.load()
    assert all(set(c["goals"]) <= set(e["needs"]) and set(c["more"]) == set(c["goals"]) for c in e["cases"])
    for c in e["cases"]:
        assert exam.customer(c, Knows(c["goals"])).points == 1
    bad = next(c for c in e["cases"] if c["goals"] == ["delivery"])
    assert exam.customer(bad, Knows(["invoice"])).wrong == 1
    broken = exam.compare(lambda p: "no idea", cases=5)
    assert all(r.error and not r.solved for rs in broken.values() for r in rs)
    fine = exam.compare(lambda p: '{"act": [], "ask": ["refund"], "say": "", "parts": [{%s}]}' % ", ".join(f'"{k}": 0.5' for k in e["needs"]), cases=5)
    assert "points per customer" in exam.report(fine) and not any(r.error for rs in fine.values() for r in rs)


def test_exam_command(capsys):
    assert main(["exam", "--url", "http://example.com", "--model", "m"]) == 1


def test_tune_with_past_conversations():
    cases = [([rate(k, no=.3)] * 3, {k}) for k in NEEDS] * 4
    settings = tune(cases, usual={"refund": 2, "delivery": 1, "invoice": 1})
    assert settings["at_least"] < .925  # this reader is always right, so there is no need to be so careful
    assert Talk(NEEDS, **settings).hear(Reading([rate("delivery", no=.1)])).act == ["delivery"]
    with pytest.raises(CardError):
        tune([])
