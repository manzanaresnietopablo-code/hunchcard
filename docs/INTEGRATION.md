# Adding Hunchcard to your agents

## The short way: Listener

If your AI talks to people, start here. Give it your needs and your model, and do what each step says.

```python
from hunchcard import Listener

listener = Listener(NEEDS, my_model, channel=conversation_id)   # my_model takes a prompt and returns text
step = listener.hear(text)
```

| In the step | What to do |
|---|---|
| `act` | Attend these needs now |
| `ask` | Ask "is it X or Y, both, or something else?" |
| `undo` | The person says that these were a mistake: take them back |
| `again` | More about a need already attended |
| `say` | `more`: ask for more details. `reword`: ask them to say it in other words. `person`: hand over to a person. `thanks`, `bye`, `ok` |

`listener.guide(step)` puts the same in words, to add to the instructions of the model that writes the answer.

- **Good definitions matter.** `NEEDS` is a dictionary with a short name and what it means. Say what does not count too: "lodge a complaint; being annoyed is not enough". Add one for anything else.
- **Between two messages,** keep `listener.talk.to_dict()` and `listener.before`, and load the first with `Talk.from_dict`. That state is yours; to hand over, use `listener.talk.card(...)`.
- **Without a language model,** use `Talk` alone and give it a `Reading` from your own classifier. In JavaScript it is the same: `js/talk.js` and `js/reader.js`.
- **Let it learn.** Make one `Experience` for each model and pass it to every `Listener`. It learns from each answer and each complaint, and needs no labels. With it, when someone says goodbye it also asks about a need that was only hinted at. Keep `experience.to_dict()` between sessions; it only has counts. If several of your assistants use the same model, `merge` what they learned: each one is counted once, however many times you merge. Only merge from AIs that you trust.
- **Or tune it** with past conversations, if you have them labelled, read by the same model. In our tests 30 were enough, and it made a big difference:

```python
settings = tune(cases, usual={"refund": 30, "delivery": 70})   # cases: [(readings of each message, what they needed)]
listener = Listener(NEEDS, my_model, **settings)
```

### A cheap model first

```python
listener = Listener(NEEDS, cheap_model, expert=dear_model, experience=cheap_learned, expert_experience=dear_learned)
listener.consulted   # how many messages the dear one has read in this conversation
```

Each model has its own `Experience`: do not mix them. The cheap one learns each time the dear one reads: at first it is checked often, and then less. The dear one also reads 2% of the messages that nobody doubts (`audit`), to find mistakes that would go unseen. If your cheap reader is a classifier, or a model that gives probabilities, use `Talk` directly: `talk.doubts(reading)` says if the message deserves a better reader, and `talk.hear(better, "expert")` takes it. In `hunchcard serve`, add `--expert-model`.

### When to call a person

```python
listener = Listener(NEEDS, my_model, to_person=["legal threat"], urgent=["emergency"])
if step.say == "person":
    hand_over(listener.note())   # "Needs: refund (they said so). They said it is not about: delivery."
```

- `to_person`: when one of these is clear, a person takes over. `urgent`: the same as soon as a message is probably about it, and if the sign is weak, it asks at once. Expect false alarms there; that is the price of not missing one.
- For people talking about their lives, read [what the research says](PEOPLE.md) first.
- It also calls a person when it is stuck, and sooner if they are fed up. A [field experiment at Taobao](https://tuck.dartmouth.edu/news/articles/even-with-humans-in-the-loop-agentic-ai-systems-struggle) found that people who took over once the customer was already frustrated could rarely fix it. We have no data of our own on this rule.
- **It is not a safety system.** It depends on your model noticing. For health or people at risk, add your own checks, and always show how to reach a person and the emergency number.

### From any program, over HTTP

```bash
pip install hunchcard
export AI_KEY=...
hunchcard serve --needs shop --url https://example.com/v1 --model name-of-your-model --experience learned.json
```

```bash
curl http://127.0.0.1:8080/hear -H "Content-Type: application/json" \
  -d '{"conversation": "chat-7", "message": "three weeks and still nothing here"}'
```

The answer has `act`, `ask`, `say`, `attended`, a `guide` in words to add to the instructions of the model that writes, and a `note` for a person. `GET /stats` counts messages, questions, mistakes that people complained about and messages that the dear model had to read. When the conversation ends, `POST /end` with its id returns the last note and forgets it. It also forgets after an hour without messages.

- `--needs` takes one of the ready lists or a JSON file: `{"needs": {"name": "what it means"}, "to_person": [], "urgent": []}`.
- It only listens on your own computer. To open it, use `--host`, set `HUNCHCARD_TOKEN`, send it as `Authorization: Bearer ...`, and put HTTPS in front.
- Conversations are kept in memory, so use a single process. The messages go to the model that you choose, and nowhere else.

The rest of this guide is for working with cards yourself. You need three things: a list of hypotheses, a way to rate messages, and a list of agents you trust.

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

For needs, the card already allows for a change of subject. If yours cannot change during a conversation, use `observe(evidence, change=0)`.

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

Each pair is a claim as it was when you had to decide, and what the customer really needed. This changes how sure the agents are, not what they think, and unknown agents keep their limit. In our tests, 100 past conversations raised the customers handled from 62% to 70% on average, with a similar share of mistakes. With fewer than 50 the result varies a lot.

## 7. Set a limit for mistakes, and ask well

```python
from hunchcard import decide

bar = TEAM.limit_mistakes(past_cases, most=0.05)   # pairs of (claim, what it really was)
need, confidence = card.best("need", TEAM)
if bar is not None and decide(confidence, at_least=bar).action == "act":
    ...
else:
    first, second = card.claim("need").options(TEAM)   # "Is it about X or Y, or something else?"
```

`limit_mistakes` returns `None` when your past conversations cannot support the promise. Use conversations that you did not use for `tune`, and repeat it when your customers change.

## Before you go live

1. Run it in parallel with what you have, without acting on it.
2. Compare how many customers each option handles and how many it sends to the wrong place.
3. If one agent can read everything the customer wrote, compare against that too. In our tests it did better.
