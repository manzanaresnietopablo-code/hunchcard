import json
from pathlib import Path

import pytest

from hunchcard import Card, CardError, Experience, Listener, Reading, Talk, connect, pack, packs, tune
from hunchcard import exam
from hunchcard.cli import main
from hunchcard.reader import guide, turn_prompt, turn_reading
from hunchcard.talk import step_dict

VECTORS = json.loads((Path(__file__).parent / "talk_vectors.json").read_text(encoding="utf-8"))
NEEDS = {"refund": "get money back", "delivery": "know where an order is", "invoice": "get an invoice"}


def rate(*ks, no=0.05):
    return {k: 1.0 if k in ks else no for k in NEEDS}


def test_same_steps_as_javascript_and_state_can_travel():
    shared, other = Experience("a"), Experience("x")
    for v in VECTORS["talks"]:
        e = shared if v["shared"] else None
        t = Talk(v["needs"], at_least=v["bar"], usual=v["usual"], experience=e, to_person=v["to_person"], urgent=v["urgent"], experts={"expert": other})
        for turn in v["turns"]:
            assert t.doubts(Reading(**turn["reading"])) == turn["doubt"]
            assert step_dict(t.hear(Reading(**turn["reading"]), turn["by"])) == turn["step"]
            assert t.done == turn["done"]
            assert t.rank()[0][1] == pytest.approx(turn["rank"][1])
            t = Talk.from_dict(json.loads(json.dumps(t.to_dict())), experience=e, experts={"expert": other})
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


def test_a_reader_that_is_too_sure_is_not_believed_for_long():
    e, wrong = Experience("a"), []
    for _ in range(60):
        t = Talk(NEEDS, experience=e)
        step = t.hear(Reading([rate("refund", no=.3)], clear=["refund"]))
        wrong.append(bool(step.act))
        t.hear(Reading(no=["refund"]) if step.act or step.ask else Reading(kind="bye"))
    assert wrong[0] and not any(wrong[20:])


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
        bad.note(.9, False, 3)
    assert bad.sure(.9) < .5 and bad.sure(.9, 3) < .5
    new = Experience("c").merge(e)
    once = new.to_dict()
    assert new.merge(e).merge(Experience("d").merge(e)).to_dict() == once and new.sure(.7) > .9 and len(new) == 0
    assert Experience.from_dict(json.loads(json.dumps(once))).w == new.w
    for x in ({}, None, {**once, "seen": [[1, 0, 5, 2]]}, {**once, "seen": [[1, 9, 1, 2]]}, {**once, "seen": [[1, 0, True, 2]]}):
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


def test_a_missed_need_is_asked_about_when_they_leave():
    t = Talk(NEEDS, experience=Experience())
    t.hear(Reading([rate("refund")], clear=["refund"]))
    assert not t.hear(Reading([rate("invoice", no=.3)])).ask  # one weak hint is not enough to interrupt
    assert t.hear(Reading(kind="thanks")).ask == ["invoice"]
    assert t.hear(Reading(no=["invoice"], kind="thanks")).ask == []
    assert t.hear(Reading(kind="thanks")).say == "thanks"  # and it does not insist


def test_urgent_things_do_not_wait_for_a_question():
    p = pack("clinic")
    like = lambda **k: {n: k.get(n, .02) for n in p["needs"]}
    t = Talk(**p)
    step = t.hear(Reading([like(symptoms=1, urgent=.6)]))
    assert step.act == ["urgent"] and step.say == "person" and not step.ask
    step = Talk(**p).hear(Reading([like(results=1)], clear=["results"]))
    assert step.act == ["results"] and step.say == ""
    assert Talk(**p).hear(Reading([like(symptoms=1)], clear=["symptoms"])).say == "person"
    assert Talk(**p).hear(Reading([like()])).act == []
    for name in packs():
        d = pack(name)
        assert {*d["to_person"], *d["urgent"]} <= set(d["needs"]) and 5 < len(d["needs"]) < 13
    assert pack("shop")["needs"] == exam.load()["needs"]


def test_someone_fed_up_is_not_asked_again_and_again():
    def questions(upset):
        t, n = Talk(NEEDS), 0
        while t.hear(Reading([rate("refund", "invoice", no=.2)] if n % 2 else [rate("delivery", "invoice", no=.2)], upset=upset)).say != "person":
            n += 1
        return n
    assert questions(True) == 1 < questions(False)


def test_note_for_whoever_takes_over():
    t = Talk(NEEDS)
    assert t.note() == "Nothing is clear yet."
    t.hear(Reading([rate("refund", "delivery")]))
    t.hear(Reading(yes=["refund"], no=["delivery"], upset=True))
    assert t.note() == "Needs: refund (they said so). They said it is not about: delivery. They are upset with how they were helped."


def test_server(tmp_path):
    import threading
    import urllib.error
    import urllib.request
    from hunchcard.server import Desk, serve
    seen, file = [], tmp_path / "learned.json"

    def llm(prompt):
        seen.append(prompt)
        if "boom" in prompt.split("Last message")[1].split("\n")[0]:
            raise OSError("no network")
        yes = '["refund"]' if "asked the person" in prompt else "[]"
        return '{"parts": [%s], "yes": %s}' % (json.dumps(rate("refund", no=.2) if yes == "[]" else rate(no=1)), yes)

    desk = Desk(NEEDS, llm, file=file)
    server = serve(desk, port=0, token="secret")
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def post(path, body, token="secret", kind="application/json"):
        r = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", body if isinstance(body, bytes) else json.dumps(body).encode(), {"Authorization": f"Bearer {token}", "Content-Type": kind})
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=5) as x:
                return x.status, json.load(x)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)
    try:
        code, one = post("/hear", {"conversation": "a", "message": "it is broken"})
        assert code == 200 and "refund" in one["ask"] and one["act"] == [] and "You are not sure" in one["guide"]
        code, two = post("/hear", {"conversation": "a", "message": "yes"})
        assert two["act"] == ["refund"] and two["note"].startswith("Needs: refund (they said so).")
        assert post("/hear", {"conversation": "b", "message": "hi"})[1]["attended"] == []  # conversations do not mix
        assert len(Experience.from_dict(json.loads(file.read_text()))) == 1 and "broken" not in file.read_text()
        assert post("/end", {"conversation": "a"})[1]["attended"] == ["refund"] and post("/end", {"conversation": "a"})[1]["attended"] == []
        assert post("/hear", {"conversation": "a", "message": "boom"})[0] == 502
        assert post("/hear", {"conversation": "a", "message": "x"}, token="other")[0] == 401
        assert post("/hear", {"conversation": "a", "message": "x"}, kind="text/plain")[0] == 415
        assert [post("/hear", b)[0] for b in (b"{", [], {"conversation": 3, "message": "x"}, {"conversation": "a"}, {"conversation": "a", "message": "x" * 9000})] == [400] * 5
        assert desk.stats == {"messages": 3, "read_by_the_expert": 0, "questions": desk.stats["questions"], "attended": 1, "taken_back": 0, "passed_to_a_person": 0}
        assert post("/other", {"conversation": "a", "message": "x"})[0] == 404
    finally:
        server.shutdown()
        server.server_close()
    with pytest.raises(ValueError):
        serve(Desk(NEEDS, llm), host="0.0.0.0", port=0)


def test_serve_command(tmp_path, capsys):
    bad = tmp_path / "needs.json"
    bad.write_text('{"only": "one"}')
    assert main(["serve", "--needs", str(bad), "--url", "http://localhost:1/v1", "--model", "m"]) == 1
    assert main(["serve", "--needs", "shop", "--url", "http://localhost:1/v1", "--model", "m", "--host", "0.0.0.0", "--port", "0"]) == 1


def test_the_dear_model_only_reads_when_the_cheap_one_is_not_enough():
    asked = []
    dear = lambda p: asked.append(p) or json.dumps({"parts": [rate("refund", no=.02)], "clear": ["refund"]})
    cheap = lambda like, clear=(): lambda p: json.dumps({"parts": [like], "clear": list(clear)})
    e = Experience("cheap")
    new = Listener(NEEDS, cheap(rate("refund", no=.02), ["refund"]), expert=dear, experience=e, audit=0)
    assert new.hear("x").act == ["refund"] and len(asked) == 1 and e.seen  # at first the expert checks it, and the cheap one learns
    for _ in range(60):
        e.note(.95, True, 3)
    asked.clear()
    n = len(e)
    sure = Listener(NEEDS, cheap(rate("invoice", no=.02), ["invoice"]), expert=dear, experience=e, audit=0)
    assert sure.hear("x").act == ["invoice"] and not asked
    lost = Listener(NEEDS, cheap(rate("invoice", "refund", no=.2)), expert=dear, experience=e, audit=0, expert_experience=Experience("dear"))
    assert lost.hear("x").act == ["refund"] and lost.consulted == len(asked) == 1
    assert lost.talk.closed[0].stated_by == "expert" and len(e) == n + 1
    lost.hear("thanks")
    assert len(e) == n + 1 and len(lost.talk.experts["expert"]) == 1  # what is learned goes to whoever read the message
    with pytest.raises(CardError):
        Talk(NEEDS).hear(Reading(), "someone")


def test_a_doubtful_sign_of_danger_is_asked_about_at_once():
    p = pack("talk")
    like = lambda **k: {n: k.get(n, .02) for n in p["needs"]}
    listener = Listener(**p, llm=lambda _: json.dumps({"parts": [like(listen=1, danger=.3)], "clear": ["listen"]}))
    step = listener.hear("some days I do not see the point")
    assert step.alarm and step.ask == ["danger"] and "Do not wait" in listener.guide(step)
    talk = listener.talk
    assert not talk.hear(Reading([like(listen=1, danger=.3)], no=["danger"])).ask  # they said no, and it is not asked again for the same
    step = talk.hear(Reading([like(danger=1, listen=.5)]))  # but a clear sign counts, whatever they said before
    assert step.act == ["danger"] and step.say == "person" and "what makes it hard" in listener.guide(step)
    assert "No solutions yet" in listener.guide(Talk(p["needs"]).hear(Reading([like(listen=1)], clear=["listen"])))
