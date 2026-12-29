"""Two agents talk about how to help Marta. Run: python examples/two_agents.py"""
from hunchcard import Card, Claim, Consent, Evidence, Trust, a2a, decide, evidence_id

H = {"tired": 0.4, "angry": 0.2, "fine": 0.4}


def show(title, card, trust=None):
    print(f"\n{title}")
    for h, p in sorted(card.belief("emotion", trust).items(), key=lambda x: -x[1]):
        print(f"  {p:4.0%} {h}")


# Agent A reads a message from Marta
a = Card("person-7", "agent-a", consent=Consent(True, ["emotion"]), claims=[Claim("emotion", dict(H))])
a.claim("emotion").observe(Evidence(evidence_id("chat", "msg-1"), "agent-a", "'Never mind, I'll do it myself, as always.'",
                                    {"tired": 0.6, "angry": 0.6, "fine": 0.1}))
show("Agent A, after one message", a)

# A sends the card to B over A2A, and B sends it back. Repeating something does not make it more true
message = a2a.attach({"role": "ROLE_AGENT", "parts": [{"text": "Can you help Marta with the report?"}]}, a)
b = a2a.read(message)
b.author = "agent-b"
a = a.merge(a2a.read(a2a.attach({}, b)))
show("After B repeats it back (nothing changes)", a)

# B saw a different message: that is new evidence
b.claim("emotion").observe(Evidence(evidence_id("chat", "msg-2"), "agent-b", "Wrote at 2 a.m. that she had not slept.",
                                    {"tired": 0.8, "angry": 0.2, "fine": 0.1}))
a = a.merge(b)
show("After B adds something it saw", a)

guess, p = a.best("emotion")
d = decide(p, harm=3)
print(f"\nDecision: {d.action}. {d.reason}")

# Marta answers B. A stranger's word would only be a hint; A knows B, so Marta's answer settles it
b.claim("emotion").correct("worried about a deadline", by="agent-b")
a = a.merge(b)
show("Marta told B, if A did not know B", a)
show("Marta told B, and A knows B", a, Trust(known={"agent-a", "agent-b"}))
