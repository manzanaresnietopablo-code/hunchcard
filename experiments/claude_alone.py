"""Does a strong language model decide better with Hunchcard? No: it only stops being worse.

    python experiments/claude_alone.py abcd/data/abcd_v1.1.json.gz multiwoz/data/MultiWOZ_2.2

Claude Opus 5.6 read real conversations without seeing the answers, in two passes: what it would do by itself after each
message, knowing what each thing costs, and how expected the message is under each need, for Hunchcard to decide. The
readings are in claude_readings.json. It is the same model in both passes, it knew how Hunchcard works, and there are few
conversations, so take it as a first answer. The customer's answers are simulated, as in whole_conversations.py.

First: 40 conversations of ABCD, with `clear` meaning "asked for in plain words" (until 0.9). Hunchcard asked too much.
Second: 50 new ones, 30 of ABCD and 20 of MultiWOZ, to check the new meaning, "no reasonable doubt", chosen with the first.
"""
import json
import random
import sys
from pathlib import Path

import numpy as np
from changing_needs import load_multiwoz
from customer_service import load as customers

from hunchcard import Reading, Step, Talk
from hunchcard.practice import rehearse

ABCD = dict(zip("AMOPDSIWBT", "account_access manage_account order_issue product_defect purchase_dispute shipping_issue single_item_query storewide_query subscription_inquiry troubleshoot_site".split()))
WOZ = dict(zip("azhprxn", "attraction hospital hotel police restaurant taxi train".split()))


class Alone:
    def __init__(self, text, names, _):
        self.do = {int(x.split()[0]): (x.split()[1], [names[c] for c in x.split()[2:]]) for x in text.split(";")}
        self.done, self.no = [], set()

    def hear(self, r):
        out, self.no = Step(), self.no | set(r.no)
        self.done = [k for k in self.done if k not in r.no]
        what, ks = self.do.get(r.parts[0]["at"], ("", [])) if r.parts else ("", [])
        ks = [k for k in ks if k not in self.done and k not in self.no]
        out.act = [k for k in r.yes if k not in self.done] + (ks if what == "act" else [])
        out.ask = ks if what == "ask" else []
        self.done += out.act
        return out


class With:
    def __init__(self, text, names, marks):
        self.talk, self.read, self.flat = Talk(names.values()), {}, dict.fromkeys(names.values(), .5)
        for x in text.split(";"):
            at, *words = x.split()
            rate, rest, clear = {}, .02, []
            for w in words:
                if w[0] in "*!":
                    clear += [names[w[1]]] if w[0] in marks else []
                elif w[0] == "." or w[0] == "r" and names is ABCD:
                    rest = float(w.lstrip("r"))
                else:
                    rate[names[w[0]]] = float(w[1:])
            self.read[int(at)] = {k: max(.01, rate.get(k, rest)) for k in names.values()}, clear

    def hear(self, r):
        if r.parts:
            like, clear = self.read.get(r.parts[0]["at"], (self.flat, []))
            r = Reading([like], clear=clear)
        return self.talk.hear(r)


def measure(talks, make):
    return np.array([np.mean([rehearse(make(n), [{"at": j} for j in range(size)], goals, random.Random(1000 * n + k)) for k in range(200)], 0) for n, (size, goals, _) in enumerate(talks)])


def table(title, talks, reads, ways):
    points = lambda r: r[:, 0] - 3 * r[:, 1] - .3 * r[:, 2]
    got = {name: measure(talks, lambda n: way(reads["reader" if way is With else "alone"][str(n)], talks[n][2], marks)) for name, way, marks in ways}
    print(f"\n{title}\n{'':38}{'solved':>8}{'wrong per 100':>15}{'questions':>11}{'points':>8}   against Claude alone")
    for name, r in got.items():
        d = points(r) - points(got["Claude alone"])
        print(f"{name:38}{r[:, 0].mean():8.1%}{100 * r[:, 1].mean():15.1f}{r[:, 2].mean():11.2f}{points(r).mean():8.2f}   {d.mean():+.2f} ±{1.96 * d.std() / len(d) ** .5:.2f}")


def main(abcd, multiwoz):
    d = json.loads((Path(__file__).parent / "claude_readings.json").read_text(encoding="utf-8"))
    test, woz = customers(abcd)["test"], load_multiwoz(multiwoz, "test")
    one = lambda i: (len(test[i][0]), {test[i][1]}, ABCD)
    old, new = ("with Hunchcard, asked in plain words", With, "*"), ("with Hunchcard, no reasonable doubt", With, "*!")
    alone = ("Claude alone", Alone, "")
    table("First, 40 conversations", [one(i) for i in d["first"]["abcd"]], d["first"], (alone, old))
    table("Second, 50 new conversations", [one(i) for i in d["second"]["abcd"]] + [(len(woz[i]), {n for _, n in woz[i]}, WOZ) for i in d["second"]["multiwoz"]], d["second"], (alone, old, new))


if __name__ == "__main__":
    main(*sys.argv[1:])
