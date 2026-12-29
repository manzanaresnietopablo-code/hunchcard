"""Size, speed and personal data, compared with passing on the conversation.

    python experiments/footprint.py abcd/data/abcd_v1.1.json.gz
"""
import json
import re
import statistics as st
import sys
import time

from common import EVERYONE
from customer_service import load
from hunchcard import Card, Claim, Consent, Evidence, Trust, evidence_id

PERSONAL = {"email": r"[\w.+-]+@[\w-]+\.\w+", "phone": r"\(?\d{3}\)?[ -]\d{3}-\d{4}", "postal address": r"\d{3,5} .+ [A-Z]{2} \d{4,5}", "order number": r"\b\d{10}\b"}
test = load(sys.argv[1])["test"]
names = sorted({y for _, y in test})
team, texts, cards, merges, beliefs = Trust(known=EVERYONE), [], [], [], []
for messages, _ in test:
    made = []
    for a in range(2):
        c = Claim("need", {h: 1 / len(names) for h in names})
        for j, t in enumerate(messages):
            if j % 2 == a:
                c.observe(Evidence(evidence_id("chat", str(j)), f"ai-{a}", t[:80], {h: 0.12 for h in names}))
        made.append(Card("customer-1", f"ai-{a}", consent=Consent(True, ["need"]), claims=[c]))
    t0 = time.perf_counter()
    both = made[0].merge(made[1])
    t1 = time.perf_counter()
    both.belief("need", team)
    merges.append(t1 - t0), beliefs.append(time.perf_counter() - t1)
    texts.append("\n".join(messages))
    cards.append(json.dumps(both.for_sharing(notes=False).to_dict(), separators=(",", ":")))
print(f"{len(test)} conversations, {st.mean(len(m) for m, _ in test):.1f} customer messages each")
print(f"merge and check: {1e3 * st.median(merges):.2f} ms, belief: {1e3 * st.median(beliefs):.2f} ms (median, one core)")
print(f"size: {st.median(map(len, texts)):.0f} bytes of customer text, {st.median(map(len, cards)):.0f} bytes of card without notes")
for k, p in PERSONAL.items():
    print(f"contains {k:15} text: {st.mean(bool(re.search(p, t)) for t in texts):5.1%}   card without notes: {st.mean(bool(re.search(p, t)) for t in cards):5.1%}")
