import json
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jsonschema
import pytest

from hunchcard import CODES, LANGUAGES, Card, CardError, Claim, Consent, Evidence, Trust, a2a, evidence_id, label, merge_dicts, read_message
from hunchcard.cli import main

H = ["tired", "angry", "fine"]
SCHEMA = json.loads((Path(__file__).parents[1] / "schema" / "card-0.2.json").read_text())
CHECK = jsonschema.Draft202012Validator(SCHEMA)


def ev(i, by="a", **k):
    return Evidence(evidence_id("chat", str(i)), by, "note", {"tired": .6, "angry": .3, "fine": .1, **k})


def card(author="a", evidence=(), share=True, topic="emotion", **k):
    return Card("person-1", author, consent=Consent(share, [topic]),
                claims=[Claim(topic, {h: 1 / 3 for h in H}, list(evidence), expires="2999-01-01T00:00:00+00:00")], **k)


def test_repeating_is_not_evidence():
    a = card(evidence=[ev(1)])
    before = a.claim("emotion").belief()
    for i in range(20):
        a = a.merge(card(f"b{i}", [ev(1)]))  # forwards the reading of "a"
        a = a.merge(card(f"b{i}", [ev(1, by=f"b{i}")]))  # reads it itself and agrees
    assert a.claim("emotion").belief() == pytest.approx(before)


def test_new_evidence_counts():
    a = card(evidence=[ev(1)])
    assert a.merge(card("b", [ev(2, by="b")])).claim("emotion").best()[1] > a.claim("emotion").best()[1]


def test_merge_does_not_depend_on_order():
    rng = random.Random(0)
    for _ in range(200):
        cs = [Claim("x", rng.choice([{"p": .5, "q": .5}, {"p": .3, "q": .7}]),
                    [Evidence(str(i), f"a{j}", "n", {"p": rng.uniform(.05, 1), "q": rng.uniform(.05, 1)}) for i in range(3) if rng.random() < .7],
                    *(("p", f"2026-01-0{j + 1}T00:00:00+00:00", f"a{j}") if rng.random() < .3 else (None, None, None)),
                    f"2999-01-0{j + 1}T00:00:00+00:00") for j in range(3)]
        a, b, c = cs
        assert a.merge(b) == b.merge(a)
        assert a.merge(b).merge(c) == a.merge(b.merge(c))
        assert a.merge(b).merge(b) == a.merge(b)


def test_two_readings_of_one_message_are_averaged():
    one, other = [ev(1, tired=.9, angry=.3, fine=.3)], [ev(1, by="b", tired=.3, angry=.9, fine=.3)]
    b = card(evidence=one).merge(card("b", other)).claim("emotion").belief()
    assert b["tired"] == pytest.approx(b["angry"]) and b["tired"] > b["fine"]


def test_an_agent_cannot_send_two_versions_of_one_reading():
    a, b = card(evidence=[ev(1, tired=1, angry=.01, fine=.01)]), card(evidence=[ev(1, tired=.5, angry=.4, fine=.4)])
    assert a.merge(b).claims == b.merge(a).claims and len(a.merge(b).claim("emotion").evidence) == 1
    assert a.merge(b).claim("emotion").best()[1] < .5


def test_one_stranger_has_a_limit():
    c = Claim("x", {"p": .5, "q": .5}, [Evidence(f"fake{i}", "liar", "n", {"p": 1, "q": .01}) for i in range(500)])
    assert c.best()[1] == pytest.approx(.9)
    assert c.best(Trust(weights={"liar": 0}))[1] == .5
    assert c.best(Trust(known={"liar"}))[1] == pytest.approx(.95)


def test_hearsay_from_a_stranger_is_only_a_hint():
    c = Claim("x", {"p": .5, "q": .5})
    c.correct("p", by="liar")
    assert c.best() == ("p", pytest.approx(.9))
    assert c.best(Trust(known={"liar"})) == ("p", 1.0)
    c.correct("a word nobody expected", by="liar")
    assert c.best()[1] == .5


def test_trust_is_earned_and_lost():
    t = Trust()
    for i in range(30):
        c = Claim("x", {"p": .5, "q": .5}, [Evidence("1", "good", "n", {"p": .9, "q": .1}), Evidence("2", "bad", "n", {"p": .1, "q": .9})])
        t.learn(c, "p")
    assert t.weight("good") > .7 > t.weight("bad") and t.weight("bad") == 0
    assert t.proven("good") and not t.proven("new") and t.weight("new") == .7
    fixed = Trust(weights={"bad": .2})
    fixed.learn(c, "p")
    assert fixed.weight("bad") == .2
    with pytest.raises(ValueError):
        Trust(default=2)


def test_tuning_changes_how_sure_not_what():
    cases = []
    for i in range(100):  # evidence that is weaker than it should be: 60% sure and always right
        c = Claim("x", {"p": .5, "q": .5}, [Evidence("1", "a", "n", {"p": .6, "q": .3})])
        cases.append((c, "p"))
    t = Trust(known={"a"})
    before = c.best(t)
    assert t.tune(cases) > 1.5
    assert c.best(t)[0] == before[0] and c.best(t)[1] > before[1]
    u = Trust(known={"a"})
    u.tune([(c, "p" if i % 2 else "q") for i, (c, _) in enumerate(cases)])  # it means nothing
    assert u.sharpness < 1
    assert Trust().tune([]) == 1.0


def test_tuning_does_not_widen_the_limit_of_strangers():
    c = Claim("x", {"p": .5, "q": .5}, [Evidence(f"f{i}", "liar", "n", {"p": 1, "q": .01}) for i in range(9)])
    assert c.best(Trust(sharpness=4))[1] == pytest.approx(.9)
    with pytest.raises(ValueError):
        Trust(sharpness=9)


def test_nobody_can_speak_from_the_future():
    c = card()
    c.claim("emotion").correct("x", by="a")
    c.claim("emotion").stated_at = "2999-01-01T00:00:00+00:00"
    with pytest.raises(CardError):
        c.validate()


def test_the_person_has_the_last_word():
    a = card(evidence=[ev(i) for i in range(9)])
    a.claim("emotion").correct("bored", by="a")
    assert a.best("emotion") == ("bored", 1.0)
    assert card("b", [ev(20)]).merge(a).best("emotion", Trust(known={"a"})) == ("bored", 1.0)


def test_an_inference_is_never_certain():
    b = card(evidence=[ev(i, tired=1, angry=.01, fine=.01) for i in range(200)]).belief("emotion")
    assert max(b.values()) == pytest.approx(.95) and sum(b.values()) == pytest.approx(1)


def test_nothing_is_shared_without_consent():
    with pytest.raises(CardError):
        card(share=False).for_sharing()
    with pytest.raises(CardError):
        Card("p", "a").for_sharing()


def test_only_agreed_and_current_topics_are_shared():
    a = card()
    a.claims.append(Claim("goal", {"x": .5, "y": .5}))
    assert [c.topic for c in a.for_sharing().claims] == ["emotion"]
    a.claims[0].expires = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    assert a.for_sharing().claims == []


def test_notes_can_stay_at_home():
    a = card(evidence=[ev(1)])
    out = a.for_sharing(notes=False)
    assert out.claim("emotion").evidence[0].note == "(withheld)" and a.claim("emotion").evidence[0].note == "note"
    assert out.belief("emotion") == a.belief("emotion")
    assert "(withheld)" in str(a2a.attach({}, a, notes=False))


def test_merge_dicts_is_a_safe_reducer():
    a, b = card(evidence=[ev(1)]).to_dict(), card(evidence=[ev(2, by="b")]).to_dict()
    assert merge_dicts(None, a) == a == merge_dicts(a, None) and merge_dicts(None, None) is None
    assert merge_dicts(merge_dicts(a, b), a) == merge_dicts(a, b)
    assert merge_dicts(a, b)["claims"] == merge_dicts(b, a)["claims"]


def test_merging_never_widens_consent():
    assert card().merge(card("b", share=False)).consent.share is False


@pytest.mark.parametrize("context", ["workplace", "education"])
def test_no_emotions_at_work_or_school(context):
    with pytest.raises(CardError):
        card(context=context).validate()
    assert card(topic="goal", context=context).validate()


def test_emotions_expire_soon():
    c = Claim("emotion", {"x": .5, "y": .5})
    assert datetime.fromisoformat(c.expires) - datetime.now(timezone.utc) <= timedelta(hours=1)


def test_feelings_fade_and_needs_do_not():
    for topic, first in (("emotion", .1**.3), ("need", .1)):
        c = Claim(topic, {"x": .5, "y": .5})
        c.observe(Evidence("1", "a", "n", {"x": 1, "y": .1}))
        c.observe(Evidence("2", "a", "n", {"x": .5, "y": .5}), change=0)
        c.observe(Evidence("2", "b", "n", {"x": .5, "y": .5}))  # same message, another reader
        c.observe(Evidence("1", "a", "n", {"x": 1, "y": .1}))  # seen before
        assert len(c.evidence) == 3 and math.isclose(c.evidence[0].likelihood["y"], first)


def need(topic="need", n=8, change=None):
    c = Claim(topic, {"taxi": .3, "hotel": .3, "food": .4})
    for i in range(n):
        c.observe(Evidence(f"m{i}", "a", "n", {"taxi": .05, "hotel": .05, "food": 1}), **({} if change is None else {"change": change}))
    return c


def test_a_change_of_subject_is_noticed():
    me = Trust(known={"a"})
    for change, noticed in ((None, True), (0, False)):
        c = need(change=change)
        assert c.best(me)[0] == "food"
        for i in range(3):
            c.observe(Evidence(f"new{i}", "a", "n", {"taxi": 1, "hotel": .05, "food": .05}), **({} if change is None else {"change": change}))
        assert (c.best(me)[0] == "taxi") == noticed


def test_past_messages_cannot_make_anyone_surer_than_a_change_allows():
    c = need(n=60)
    c.observe(Evidence("flat", "a", "n", {"taxi": 1, "hotel": 1, "food": 1}))
    b = c.belief(Trust(known={"a"}, sharpness=1))
    assert abs(b["food"] - .95) < 1e-9 and all(.01 <= v <= 1 for e in c.evidence for v in e.likelihood.values())
    assert Card("p", "a", claims=[c]).validate()


@pytest.mark.parametrize("change", [-.1, 1, float("nan")])
def test_change_has_limits(change):
    with pytest.raises(ValueError):
        need(change=change)


def test_options_are_the_likeliest():
    c = Claim("need", {"a": .2, "b": .5, "c": .3})
    assert c.options() == ["b", "c"] and c.options(most=1) == ["b"]


def test_a_change_of_mood_is_noticed():
    c = Claim("emotion", {"calm": .5, "angry": .5})
    for i in range(6):
        c.observe(Evidence(f"m{i}", "a", "n", {"calm": .9, "angry": .1}))
    c.observe(Evidence("m6", "a", "n", {"calm": .05, "angry": .9}))
    assert c.best(Trust(known={"a"}))[0] == "angry"


def test_fade_survives_a_merge_with_an_older_copy():
    old = Claim("emotion", {"x": .5, "y": .5})
    old.observe(Evidence("1", "a", "n", {"x": 1, "y": .1}))
    new = Claim("emotion", {"x": .5, "y": .5}, list(old.evidence), expires=old.expires)
    new.observe(Evidence("2", "a", "n", {"x": .2, "y": 1}))
    assert old.merge(new).belief() == new.merge(old).belief() == new.belief()


@pytest.mark.parametrize("fade", [-.1, 1.1, float("nan")])
def test_fade_has_limits(fade):
    with pytest.raises(ValueError):
        Claim("x", {"x": .5, "y": .5}).observe(Evidence("1", "a", "n", {"x": 1, "y": .1}), fade=fade)


@pytest.mark.parametrize("change", [
    lambda d: d.update(hunchcard="9"), lambda d: d.update(extra=1), lambda d: d.pop("subject"), lambda d: d.update(subject="ana@example.com"),
    lambda d: d.update(claims=3), lambda d: d.update(consent={"share": "yes"}), lambda d: d["claims"][0].update(prior={"tired": 1}),
    lambda d: d["claims"][0]["prior"].update(tired=float("nan")), lambda d: d["claims"][0]["evidence"][0]["likelihood"].update(tired=0),
    lambda d: d["claims"][0]["evidence"][0]["likelihood"].pop("tired"), lambda d: d["claims"][0].update(expires="soon"),
    lambda d: d["claims"][0].update(evidence=d["claims"][0]["evidence"] * 2), lambda d: d["claims"][0].update(stated="x"),
])
def test_bad_cards_are_refused(change):
    d = json.loads(card(evidence=[ev(1)]).to_json())
    change(d)
    with pytest.raises(CardError):
        Card.from_dict(d)


def test_not_json():
    for s in ("", "{", "[]", "null", "3"):
        with pytest.raises(CardError):
            Card.from_json(s)


def test_round_trip_and_schema():
    a = card(evidence=[ev(1)])
    a.claims.append(Claim("goal", {"x": .5, "y": .5}, stated="x", stated_at="2026-01-01T00:00:00+00:00", stated_by="a"))
    jsonschema.validate(json.loads(a.to_json()), SCHEMA)
    assert Card.from_json(a.to_json()) == a


def test_published_example_is_valid():
    text = (Path(__file__).parents[1] / "examples" / "card.json").read_text(encoding="utf-8")
    jsonschema.validate(json.loads(text), SCHEMA)
    Card.from_json(text)


def test_a2a_carries_only_what_was_agreed():
    a = card(evidence=[ev(1)])
    a.claims.append(Claim("goal", {"x": .5, "y": .5}))
    original = {"parts": [], "metadata": {"other": 1}}
    m = a2a.attach(original, a)
    assert original == {"parts": [], "metadata": {"other": 1}} and m["metadata"]["other"] == 1
    assert [c.topic for c in a2a.read(m).claims] == ["emotion"]
    assert a2a.read({}) is None
    assert a2a.extension()["required"] is False


def test_reader():
    e = read_message("hi", H, lambda p: 'Sure: {"likelihood": {"tired": 2, "angry": 0.2, "fine": 0}, "note": "n"}', by="a")
    assert e.likelihood == {"tired": 1.0, "angry": .2, "fine": .01}
    assert e.id == read_message("hi", H, lambda p: '{"likelihood": {"tired": 1, "angry": 1, "fine": 1}, "note": "n"}', by="b").id
    for bad in ("no", "{}", '{"likelihood": {"tired": 1}, "note": "n"}', '{"likelihood": {"tired": NaN, "angry": 1, "fine": 1}, "note": "n"}'):
        with pytest.raises(CardError):
            read_message("hi", H, lambda p: bad, by="a")


def test_any_language():
    e = read_message("疲れた…", H, lambda p: '{"likelihood": {"tired": 1, "angry": 0.1, "fine": 0.1}, "lang": "ja", "note": "疲れた"}', by="a")
    assert e.lang == "ja"
    c = card(evidence=[e])
    assert Card.from_json(c.to_json()) == c
    # the same text typed on different devices (composed and decomposed accents)
    assert evidence_id("chat", "\u00bfqu\u00e9?") == evidence_id("chat", "\u00bfque\u0301?")
    assert evidence_id("chat", "ok", b"secret") not in (evidence_id("chat", "ok"), evidence_id("chat", "ok", b"other"))
    with pytest.raises(CardError):
        card(evidence=[Evidence("x", "a", "n", e.likelihood, "no language!")]).validate()


def test_labels_are_complete():
    assert label("tired", "es") == "cansancio" and label("tired", "es-MX") == "cansancio"
    assert label("tired", "xx") == "tired" and label("my-own", "es") == "my-own"
    for lang in LANGUAGES:
        for code in CODES:
            assert label(code, lang)


def test_vectors_shared_with_javascript():
    for v in json.loads((Path(__file__).parent / "vectors.json").read_text(encoding="utf-8")):
        if "evidence_id" in v:
            assert evidence_id(*v["evidence_id"]) == v["result"]
        elif "observe" in v:
            c = Claim(v["observe"]["topic"], v["observe"]["prior"])
            for e in v["observe"]["evidence"]:
                c.observe(Evidence(**e))
            assert c.belief(Trust(set(v["known"]))) == pytest.approx(v["result"])
        else:
            a, b = (Claim(**{**c, "evidence": [Evidence(**e) for e in c["evidence"]]}) for c in v["merge"])
            assert a.merge(b).belief(Trust(set(v["known"]), v["weights"], sharpness=v["sharpness"])) == pytest.approx(v["result"])


def test_command_line(tmp_path, capsys):
    f = tmp_path / "c.json"
    f.write_text(card(evidence=[ev(1)]).to_json())
    assert main([str(f)]) == 0 and "%  tired" in capsys.readouterr().out
    f.write_text("{}")
    assert main([str(f)]) == 1


def test_any_input_is_either_a_valid_card_or_a_card_error():
    """Random damage to a good card never causes another kind of error."""
    rng = random.Random(3)
    junk = [None, True, -1, 0, 1e308, float("inf"), "", "x", [], {}, [1], {"a": 1}, "2026-13-45", "\ud800"]

    def damage(x):
        if isinstance(x, dict) and x and rng.random() < .8:
            k = rng.choice(list(x))
            if rng.random() < .15:
                del x[k]
            else:
                x[k] = damage(x[k])
            return x
        if isinstance(x, list) and x and rng.random() < .8:
            i = rng.randrange(len(x))
            x[i] = damage(x[i])
            return x
        return rng.choice(junk)

    good = card(evidence=[ev(1), ev(2)])
    good.claim("emotion").correct("bored", by="a")
    refused = 0
    for _ in range(5000):
        d = damage(json.loads(good.to_json()))
        try:
            c = Card.from_dict(d)
        except CardError:
            refused += 1
            continue
        for k in c.claims:
            assert sum(k.belief().values()) == pytest.approx(1)
        c.merge(c), c.to_json(), CHECK.validate(c.to_dict())
    assert refused > 2500
