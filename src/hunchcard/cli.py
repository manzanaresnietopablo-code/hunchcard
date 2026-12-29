from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .card import Card, CardError


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="hunchcard", description="Check a card and show what it says.")
    p.add_argument("card", type=Path, help="a card in JSON")
    a = p.parse_args(argv)
    try:
        card = Card.from_json(a.card.read_text(encoding="utf-8"))
    except (CardError, OSError) as e:
        print(f"Invalid: {e}", file=sys.stderr)
        return 1
    print(f"Valid card about {card.subject}, by {card.author}")
    for c in card.claims:
        origin = f"stated by the person, according to {c.stated_by}" if c.stated is not None else f"inferred from {len({e.id for e in c.evidence})} message(s)"
        print(f"\n{c.topic} ({origin}{', expired' if c.expired() else ''})")
        for h, v in sorted(card.belief(c.topic).items(), key=lambda x: -x[1]):
            print(f"  {v:4.0%}  {h}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
