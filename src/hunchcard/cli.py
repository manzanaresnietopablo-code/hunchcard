from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .card import Card, CardError
from .talk import step_dict


def exam(argv: list[str]) -> int:
    from .exam import compare, report
    from .reader import connect
    p = argparse.ArgumentParser(prog="hunchcard exam", description="55 simulated customers for your model, alone and with Hunchcard. It makes about 350 calls.")
    p.add_argument("--url", required=True, help="a service with /chat/completions, up to there: https://example.com/v1")
    p.add_argument("--model", required=True)
    p.add_argument("--key-env", default="AI_KEY", help="the environment variable with your key (AI_KEY). Never write the key in the command")
    p.add_argument("--cases", type=int, help="fewer customers, to try it")
    p.add_argument("--jobs", type=int, default=4, help="conversations at the same time")
    p.add_argument("--show", action="store_true", help="show the conversations that went wrong")
    a = p.parse_args(argv)
    try:
        results = compare(connect(a.url, a.model, os.environ.get(a.key_env)), cases=a.cases, jobs=a.jobs)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    for name, rs in results.items() if a.show else ():
        for r in rs:
            if not r.solved or r.wrong:
                print(f"\n[{name}] {r.kind} {r.error}")
                for text, step in r.log:
                    print(f"  > {text}\n    {step_dict(step)}")
    print(f"\n{a.model}\n{report(results)}")
    return int(all(r.error for rs in results.values() for r in rs))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["mcp"]:
        try:
            from .mcp_server import main as serve
        except ImportError:
            print('The MCP server needs Python 3.11 and: pip install "hunchcard[mcp]"', file=sys.stderr)
            return 1
        serve()
        return 0
    if argv[:1] == ["exam"]:
        return exam(argv[1:])
    p = argparse.ArgumentParser(prog="hunchcard", description="Check a card and show what it says.")
    p.add_argument("card", type=Path, help='a card in JSON, "mcp" to start the MCP server, or "exam" to test an AI')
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
