import csv
import random
import sys
from pathlib import Path

import pytest

pytest.importorskip("sklearn")
sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
import try_your_data  # noqa: E402

WORDS = {"refund": "money back return refund", "delivery": "parcel late courier delivery", "charge": "card twice charged invoice"}


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["conversation", "text", "need"], *rows])
    return str(path)


def test_it_finds_a_gain_only_when_there_is_one(tmp_path, capsys):
    rng = random.Random(0)
    clear, noise = [], []
    for i in range(150):
        need = rng.choice(list(WORDS))
        for j in range(4):  # the customer explains the problem at the start, and then only says thanks
            text = " ".join(rng.choices(WORDS[need].split(), k=3)) if j < 2 else "ok thanks bye"
            clear.append([i, text, need])
            noise.append([i, "ok thanks bye", need])
    try_your_data.main([write(tmp_path / "a.csv", clear)])
    assert "not a clear gain" not in capsys.readouterr().out
    try_your_data.main([write(tmp_path / "b.csv", noise)])
    assert "not a clear gain" in capsys.readouterr().out


@pytest.mark.parametrize("rows", [[], [[1, "hi", "x"], [1, "there", "y"]], [[1, "hi", "x"], [1, "there", "x"]]])
def test_files_it_cannot_use(tmp_path, rows):
    with pytest.raises(SystemExit):
        try_your_data.main([write(tmp_path / "a.csv", rows)])
