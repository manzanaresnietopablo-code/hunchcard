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
