"""A customer goes from the chatbot to billing and then to shipping, and never has to start again.

Run: python examples/support_handoff.py
The numbers would come from your own model: see read_message or docs/INTEGRATION.md.
"""
from hunchcard import Card, Claim, Consent, Evidence, Trust, decide

NEEDS = {"refund": 0.25, "late delivery": 0.25, "wrong charge": 0.25, "change address": 0.25}
TEAM = Trust(known={"chatbot", "billing", "shipping"})


def report(who, card):
    guess, p = card.best("need", TEAM)
    d = decide(p, harm=3)  # sending them to the wrong team costs three times what a success earns
    print(f"{who:9} thinks: {guess} ({p:.0%}) -> {d.action}")


def heard(card, who, message, note, **likelihood):
    card.claim("need").observe(Evidence(message, who, note, {k: likelihood.get(k.replace(" ", "_"), 0.1) for k in NEEDS}))


card = Card("customer-83", "chatbot", context="customer service", consent=Consent(True, ["need"]), claims=[Claim("need", dict(NEEDS))])
heard(card, "chatbot", "m1", "'You charged me and I have nothing'", refund=0.5, late_delivery=0.6, wrong_charge=0.7)
report("chatbot", card)

card.author = "billing"
heard(card, "billing", "m2", "The charge matches the order", refund=0.3, late_delivery=0.9, wrong_charge=0.05)
report("billing", card)

# billing asks again about the first message: the same message does not count twice
heard(card, "billing", "m1", "'You charged me and I have nothing'", refund=0.5, late_delivery=0.6, wrong_charge=0.7)
report("billing", card)

card.author = "shipping"
heard(card, "shipping", "m3", "'It has said in transit for nine days'", refund=0.03, late_delivery=0.95, wrong_charge=0.03)
report("shipping", card)

outside = card.for_sharing(notes=False)  # for the courier: what we think, not what the customer wrote
print("\nThe courier receives:", {e.id: e.note for e in outside.claim("need").evidence})
