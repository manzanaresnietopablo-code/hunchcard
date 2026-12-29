import pytest

from hunchcard import Doubt, decide


def test_more_harm_needs_more_confidence():
    assert decide(.87, harm=1).action == "act"
    assert decide(.87, harm=5).action == "ask"


def test_irreversible_always_needs_a_person():
    assert decide(1, irreversible=True).action == "get_permission"


def test_recent_errors_raise_the_bar_and_it_settles_again():
    d = Doubt()
    base = decide(.87, doubt=d).needed
    for _ in range(50):
        d.learn(True)
    assert d.level == d.maximum and decide(.87, doubt=d).action == "ask"
    for _ in range(50):
        d.learn(False)
    assert decide(.87, doubt=d).needed <= base


def test_bad_input():
    for k in ({"confidence": 2}, {"confidence": .5, "harm": -1}, {"confidence": .5, "ask_cost": 2}):
        with pytest.raises(ValueError):
            decide(**k)


def test_limit_of_mistakes():
    from hunchcard import Claim, Evidence, Trust, decide
    from hunchcard.trust import worst_error

    def case(p, truth):
        return Claim("need", {"x": .5, "y": .5}, [Evidence("1", "a", "n", {"x": 1, "y": (1 - p) / p})]), truth
    me = Trust(weights={"a": 1}, known={"a"})
    good, poor = [case(.94, "x")] * 300, [case(.91, "x")] * 80 + [case(.91, "y")] * 20
    bar = me.limit_mistakes(good + poor, most=.05)
    assert bar == .93
    assert decide(.94, at_least=bar).action == "act" and decide(.9, at_least=bar).action == "ask"
    assert me.limit_mistakes(good[:50], most=.05) is None  # too few to promise anything
    assert me.limit_mistakes(poor, most=.05) is None
    assert abs(worst_error(0, 100, .05) - (1 - .05 ** .01)) < 1e-9 and worst_error(5, 5, .05) == 1


def test_the_limit_holds():
    import random

    from hunchcard.trust import BARS, worst_error
    rng, broken = random.Random(0), 0
    for _ in range(400):  # a world where being p sure means being right p of the times
        ps = [rng.choice([.96, .92, .85, .72]) for _ in range(400)]
        ok = [rng.random() < p for p in ps]
        good = None
        for bar in BARS:
            acted = [o for p, o in zip(ps, ok) if p >= bar]
            if acted and worst_error(acted.count(False), len(acted), .05 / len(BARS)) <= .1:
                good = bar
        real = {.95: .04, .93: .04, .9: .06, .8: .09, .7: .1375, .5: .1375, None: 0}[good]
        broken += real > .1
    assert broken / 400 <= .05
