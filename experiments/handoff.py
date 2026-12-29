"""One handoff between two agents, on 3,000 customer service conversations, with tools/try_your_data.py.

    python experiments/handoff.py abcd/data/abcd_v1.1.json.gz

It uses conversations from the train part of ABCD, which the other customer service tests only use for training.
"""
import csv
import random
import sys
import tempfile
from pathlib import Path

from customer_service import load

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
import try_your_data  # noqa: E402

data = load(sys.argv[1])["train"]
random.Random(1).shuffle(data)
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "abcd.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["conversation", "text", "need"])
        w.writerows([i, t, need] for i, (messages, need) in enumerate(data[:3000]) for t in messages)
    try_your_data.main([str(path)])
