# Adding Hunchcard to your agents

You need three things: a list of hypotheses, a way to rate messages, and a list of agents you trust.

## 1. Choose the hypotheses

Start with what the customer needs, not with how they feel. Needs are easier to check, more useful for routing, and inferring emotions has strict legal limits in the European Union.

Use the categories your team already has, and **give their definitions to the model**. In our test, a language model that had not seen them was wrong in 11% of the relayed customers it handled without asking. After reading them, with other customers, it was wrong in 4%. Both tests were small: 30 and 40 conversations.

## 2. Rate each message

```python
from hunchcard import read_message

evidence = read_message(text, ["refund", "late delivery", "wrong charge"], llm=my_model, by="chatbot", ref=message_id)
card.claim("need").observe(evidence)
```

`my_model` is a function that takes a prompt and returns text. Always pass `ref`, the id of the message, so that two agents that read it count once.

Add messages in the order they were written. If the claim is about `emotion`, each new message weakens the earlier ones, because feelings change as people talk. For another topic that can change that fast, use `observe(evidence, fade=0.3)`. Do not do it with needs: in our test it broke them.

## 3. Say who you trust

```python
from hunchcard import Trust

TEAM = Trust(known={"chatbot", "billing", "shipping"})
card.best("need", TEAM)
```

Keep that list in your code. When a person confirms what they needed, call `TEAM.learn(claim, "refund")`: each agent's weight follows its record.

## 4. Pass the card on

| You use | How |
|---|---|
| LangGraph | `Annotated[dict | None, merge_dicts]` as a state field. See [examples/langgraph_handoff.py](../examples/langgraph_handoff.py), tested with LangGraph 1.3 |
| A2A | `a2a.attach(message, card)` and `a2a.read(message)` |
| MCP | The command `hunchcard-mcp` |
| Anything else | `card.to_json()` and `Card.from_json(text)`. A complete example: [examples/support_handoff.py](../examples/support_handoff.py) |

For another company, use `card.for_sharing(notes=False)`: it leaves out what the person wrote.

## 5. Decide

```python
decide(confidence, harm=3).action  # "act", "ask" or "get_permission"
```

`harm` is how many successes a mistake costs you. With 3, agents act from 93% confidence.

## 6. Tune it when you have data

```python
TEAM.tune([(claim, "refund"), (other_claim, "late delivery")])  # about 100 past cases
```

Each pair is a claim as it was when you had to decide, and what the customer really needed. This changes how sure the agents are, not what they think, and unknown agents keep their limit. In our tests, 100 past conversations raised the customers handled from 63% to 70% on average, with a similar share of mistakes. With fewer than 50 the result varies a lot.

## Before you go live

1. Run it in parallel with what you have, without acting on it.
2. Compare how many customers each option handles and how many it sends to the wrong place.
3. If one agent can read everything the customer wrote, compare against that too. In our tests it did better.
