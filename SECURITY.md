# Security

Please report problems privately with GitHub's "Report a vulnerability" button in the Security tab, not in a public issue.

## What Hunchcard protects against

| Attack | Result in `experiments/attacks.py` |
|---|---|
| An unknown agent invents messages | False certainty 2.0%, against 12.9% for a geometric mean and 98.9% before version 0.2 |
| It reads real messages as if they said nothing | No false certainty |
| It twists real messages | 2.0% |
| It claims "the person said so" | 1.8% |
| A statement from the future, or a damaged card | Refused |

Even so, an unknown liar lowers how often the others are right until people confirm enough cases for the agents to learn.

## What it does not protect against

- **An agent that you marked as known and that lies or has been taken over.** Everyone believes it.
- **One attacker with many names.** Identity must come from the channel, such as A2A authentication. Cards have no signatures yet.
- **Instructions hidden in notes.** Notes are text from outside. Never give them to a model as instructions.
- **False consent.** The library enforces what `consent` says and cannot know if it is true.

Never let a card, a message or a model decide which agents are known: that list belongs in your code.
