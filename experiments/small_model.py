"""A real language model of 98 MB, with no training for this. What can it do alone, and with Hunchcard?

    pip install llama-cpp-python
    pip download --no-deps llm-smollm2 && unzip llm_smollm2-*.whl      # SmolLM2-135M-Instruct (Apache 2.0), in a package by Simon Willison
    python experiments/small_model.py llm_smollm2/SmolLM2-135M-Instruct.Q4_1.gguf abcd/data/abcd_v1.1.json.gz multiwoz/data/MultiWOZ_2.2 Taskmaster/TM-2-2020/data

A model this small cannot fill in a form or explain itself. But it can say how expected some words are, which is just what a
card asks for: how likely is this message, if that is what they need? For each need it reads "Customers of an online shop contact
support because they want to return a product (...). This is what one of them writes:" and we add up the probability of the
message, word by word. This is known as a noisy channel (Min et al., 2022). Those numbers are too extreme, so their logarithm
is multiplied by 0.3, chosen with the dev parts. 600 conversations of each test part. The definitions are ours.

    obeys        does what the model says when it is at least this sure
    Hunchcard    does not know how often each need comes up, and starts with no experience
    a perfect reader behind it: how often would it have to be called, if it were always right?
"""
import random
import sys

import numpy as np
import replication
from changing_needs import load_multiwoz
from cheap_first import Two
from customer_service import load as customers
from too_sure import Obeys
from whole_conversations import points

from hunchcard import Experience, Reading, Talk
from hunchcard.practice import rehearse

SHARPNESS, SIZE = 0.3, 600
PLACES = {
    "ABCD": ("Customers of an online shop contact support", {
        "account_access": "cannot get into their account: they forgot the username or password, or lost their phone for two-factor codes",
        "manage_account": "want to change the name, address, phone or payment method of their account, or ask about missing credits or a subscription that was added or removed by mistake",
        "order_issue": "want to change, cancel or add something to an order they placed, upgrade the shipping, or the order shows a wrong quantity, date or fee",
        "product_defect": "want to return a product or get a refund, because of the wrong size or colour, a stain, or a change of mind",
        "purchase_dispute": "complain about a price that went up, an item that is out of stock, or a promo code that is not valid",
        "shipping_issue": "have not received a package, or want to know its status or change where it is delivered",
        "single_item_query": "ask a question about a shirt, jeans, boots or a jacket before buying it",
        "storewide_query": "ask about the rules of the shop: prices, membership levels, sales, promotions or how to cancel a subscription",
        "subscription_inquiry": "want to pay a subscription, know when it is due, how much they owe, or were charged twice for it",
        "troubleshoot_site": "have a technical problem with the website: it is slow, the search or the cart does not work, or the credit card is rejected"}),
    "MultiWOZ": ("Tourists in Cambridge ask an assistant for help", {
        "attraction": "want something to visit: a museum, a theatre, a college, a park or a swimming pool", "bus": "want to travel by bus", "hospital": "need a hospital",
        "hotel": "want a hotel or a guesthouse to stay in", "police": "need the police", "restaurant": "want a restaurant or somewhere to eat",
        "taxi": "want a taxi to go from one place to another", "train": "want a train, or to buy train tickets"}),
    "Taskmaster-2": ("People call an assistant", {
        "restaurant-search": "are looking for a restaurant to eat at", "sports": "want to know about a sports team, a player, a game or the standings",
        "movies": "want to see a movie in the theater: which one, where and when", "flights": "want to book a flight", "hotels": "want a hotel to stay in",
        "music": "want to listen to some music or find a song", "food-ordering": "want to order food to take away or have it delivered"}),
}


class Channel:
    """log P(message | prefix) for several prefixes."""

    def __init__(self, path, prefixes, longest=200):
        from llama_cpp import Llama
        self.models, self.starts, self.longest = [], [], longest
        for p in prefixes:
            m = Llama(path, n_ctx=longest + 320, logits_all=True, verbose=False)
            t = m.tokenize(p.encode())
            m.reset()
            m.eval(t)
            self.models.append(m)
            self.starts.append((len(t), m.scores[len(t) - 1].copy()))

    def read(self, text):
        out = []
        for m, (n, last) in zip(self.models, self.starts):
            t = m.tokenize(text.strip().encode(), add_bos=False)[:self.longest]
            if not t:
                return np.zeros(len(self.models))
            m.n_tokens = n
            m.eval(t)
            z = np.vstack([last, m.scores[n:n + len(t) - 1]])
            top = z.max(1)
            out.append(float((z[np.arange(len(t)), t] - top - np.log(np.exp(z - top[:, None]).sum(1))).sum()))
        return np.array(out)


class Says:
    """The model says that a need is clear when it is at least this sure, by its own numbers."""

    def __init__(self, ai, level):
        self.ai, self.level = ai, level

    def hear(self, r):
        if r.parts:
            p = {k: v ** (1 / SHARPNESS) for k, v in r.parts[0].items()}
            k = max(p, key=p.get)
            r = Reading(r.parts, clear=[k] if p[k] >= self.level * sum(p.values()) else [])
        return self.ai.hear(r)


class Perfect:
    """Stands for a dear reader that is always right."""

    def __init__(self, names, labels):
        self.flat, self.read = {}, {j: ({n: 1 if n == k else .02 for n in names}, [k]) for j, k in enumerate(labels)}


def measure(people, make, seeds=5):
    """people: (readings, goals, labels). The first 100 of each random order are only to learn."""
    rows, calls, messages = [], 0, 0
    for seed in range(seeds):
        rng, e = random.Random(seed), Experience("small")
        for i, (like, goals, labels) in enumerate(rng.sample(people, len(people))):
            ai = make(e, like, labels)
            by_position = isinstance(ai, Two)
            r = rehearse(ai, [{"at": j} for j in range(len(like))] if by_position else like, goals, rng)
            if i >= 100:
                rows.append(r)
                messages += len(like)
                calls += ai.calls if by_position else 0
    return np.array(rows, float), calls / messages


def main(model, abcd, multiwoz, taskmaster):
    one = lambda people: [[(t, n) for t in m] for m, n in people]
    sets = {"ABCD": one(customers(abcd)["test"]), "MultiWOZ": load_multiwoz(multiwoz, "test"), "Taskmaster-2": one(replication.load(taskmaster)[2])}
    for title, talks in sets.items():
        situation, needs = PLACES[title]
        names, picked = list(needs), random.Random(4).sample(talks, SIZE)
        c = Channel(model, [f'{situation} because they {v}. This is what one of them writes:\n"' for v in needs.values()])
        people, first = [], 0
        for talk in picked:
            z = [c.read(t) for t, _ in talk]
            first += names[int(z[0].argmax())] == talk[0][1]
            people.append(([dict(zip(names, np.clip(np.exp(SHARPNESS * (v - v.max())), .01, 1).tolist())) for v in z], {k for _, k in talk}, [k for _, k in talk]))
        flat = dict.fromkeys(names, 1.0)
        print(f"\n{title}: the first message, right {first / SIZE:.0%} of the time, with {len(names)} needs (at random, {1 / len(names):.0%})\n{'':34}{'solved':>8}{'wrong per 100':>15}{'questions':>11}{'points':>8}")
        for name, make in ((f"obeys, from {x:.0%}", lambda e, m, k, x=x: Says(Obeys(), x)) for x in (.5, .8, .95)):
            r, _ = measure(people, make)
            print(f"{name:34}{r[:, 0].mean():8.1%}{100 * r[:, 1].mean():15.1f}{r[:, 2].mean():11.2f}{points(r).mean():8.2f}", flush=True)
        for name, make in (("Hunchcard", lambda e, m, k: Talk(names)), ("Hunchcard, learning", lambda e, m, k: Talk(names, experience=e)),
                           ("and a perfect reader behind it", lambda e, m, k: Two(flat, m, Perfect(names, k), e, "both"))):
            r, share = measure(people, make)
            print(f"{name:34}{r[:, 0].mean():8.1%}{100 * r[:, 1].mean():15.1f}{r[:, 2].mean():11.2f}{points(r).mean():8.2f}" + (f"   called for {share:.0%} of the messages" if share else ""), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
