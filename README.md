# Hunchcard

**A careful way for any AI to work out what a person needs, and to pass it on without turning guesses into facts.**

**[Try the demo](https://manzanaresnietopablo-code.github.io/hunchcard/demo/)**: write as a customer and watch two agents believe, act and ask.

[Español](https://github.com/manzanaresnietopablo-code/hunchcard/blob/main/README.es.md) · [Other languages](https://github.com/manzanaresnietopablo-code/hunchcard/blob/main/docs/languages) · [Specification](https://github.com/manzanaresnietopablo-code/hunchcard/blob/main/SPEC.md) · Status: 0.12, experimental

A *hunch* is a guess based on small signs. When an agent reads "Never mind, I'll do it myself", it guesses: tired? angry? in a hurry? If it passes that guess on as a fact, the next agent believes it, and the one after that is certain.

A Hunchcard carries the **evidence** instead of the conclusion:

- Whoever receives it recomputes the belief, so repeating something does not make it more true.
- What the person says wins over what any agent inferred, if you know the agent that heard it.
- A stranger has a limit: one unknown agent cannot convince the rest on its own.
- Nothing is shared without the person's agreement, and guesses about emotions expire within an hour by default.

It does not read minds, and it does not make an AI feel anything.

## When it is worth it

**Use it** when

- you want **a cheap model to do most of the work, and a dear one only when it is needed**. In our test, the dear one only had to read 25% to 55% of the messages, and the result was almost the same;
- the reader is **a small model or a classifier**: it learns how far to believe it, and when to ask;
- **several agents** see different parts of a person's story and cannot, or should not, share all of it: different companies, private data, or handoffs between tools;
- **people take over from the AI**, and need to know what is known and how sure it is.

**Do not expect better decisions from it** when a strong model reads the whole conversation. Claude Opus 5.6 decided just as well alone ([below](#does-it-help)). Then it only gives you the note, the count of how often it is right, and a brake if one day it is not.

## Give it to your AI

`Listener` works with any language model. Your model rates what each message suggests, and Hunchcard decides whether to act, ask, listen or call a person. It remembers what was asked, understands "both", "neither" and "that's not it", keeps apart several needs, and notices when they move on to another one.

```bash
pip install hunchcard
```

```python
from hunchcard import Listener, connect

needs = {"refund": "return a product or get their money back",
         "delivery": "know where an order is",
         "invoice": "get or correct an invoice"}
listener = Listener(needs, connect("https://example.com/v1", "name-of-your-model", key))

step = listener.hear("Well, three weeks and still nothing here")
step.act, step.ask       # needs to attend now, needs to ask about
listener.guide(step)     # the same in words, for the model that writes the answer
```

- **Start from a ready list of needs:** `Listener(**pack("clinic"), llm=my_model)`. There are six, for a shop, a clinic, a hotel, a phone company, an app, and `talk`, for people telling you about their life: do they want advice, or to be listened to? Change what does not fit yours. `talk` is based on [published research](https://github.com/manzanaresnietopablo-code/hunchcard/blob/main/docs/PEOPLE.md), and no psychologist has reviewed it yet.
- **From any other program** (a website, n8n, Make, Zapier): `hunchcard serve --needs shop --url ... --model ...` answers over HTTP. Send a message to `/hear` and it says what to do. See the [guide](https://github.com/manzanaresnietopablo-code/hunchcard/blob/main/docs/INTEGRATION.md#from-any-program-over-http).
- **Some things are for a person.** `to_person` are needs that an AI must not handle, and `urgent` those that cannot wait for a question. Someone who is fed up is not asked again and again. Whoever takes over gets a `note()` with what is known and how sure it is, and none of the words.
- **Pay less:** `Listener(needs, cheap_model, expert=dear_model)`. The dear one only reads a message when with the cheap one it would have to ask, or would not be sure enough, and the cheap one learns from it.
- **Another way to call your model:** instead of `connect`, give it any function that takes a prompt and returns text.
- **With MCP:** add the command `uvx --with "mcp>=2.4" hunchcard mcp` to your assistant. Its tool `hear` does the same, and the assistant rates the messages itself. This part needs Python 3.11; the rest works from 3.10.
- **In JavaScript:** [js/reader.js](https://github.com/manzanaresnietopablo-code/hunchcard/blob/main/js/reader.js) and [js/talk.js](https://github.com/manzanaresnietopablo-code/hunchcard/blob/main/js/talk.js). Both languages are checked with the same conversations.
- **Let it learn.** At first it asks more than it needs to. Give all your conversations the same `Experience` and it learns from the answers how much its own hunches are worth. Nobody has to label anything, and it only keeps numbers:

```python
from hunchcard import Experience

experience = Experience()
listener = Listener(needs, llm, experience=experience)   # the same one in every conversation
experience.merge(from_another_ai)                        # and several AIs can put theirs together
```

**Does it make your model better?** Find out with 61 difficult customers, invented for this. The same model takes the exam twice, deciding by itself and with Hunchcard:

```bash
export AI_KEY=...
hunchcard exam --url https://example.com/v1 --model name-of-your-model
```

We have not run it with any model yet: the test with Claude below used other conversations. [Tell us what you get](https://github.com/manzanaresnietopablo-code/hunchcard/issues/new?template=results.md), good or bad.

## Pass on what it learned

```python
from hunchcard import Card, Claim, Consent, Evidence, decide, evidence_id

claim = Claim("emotion", {"tired": 0.4, "angry": 0.2, "fine": 0.4})
card = Card("person-7", "agent-a", consent=Consent(True, ["emotion"]), claims=[claim])

claim.observe(Evidence(evidence_id("chat", "msg-1"), "agent-a", "'I'll do it myself, as always'",
                       {"tired": 0.6, "angry": 0.6, "fine": 0.1}))

guess, confidence = card.best("emotion")   # ("tired", 0.56)
decide(confidence, harm=3).action          # "ask"
claim.correct("worried about a deadline", by="agent-a")
card.best("emotion")                       # ("worried about a deadline", 1.0)
```

The library has no dependencies. More ways in:

- **From a conversation:** `listener.talk.card("customer-7", agreed=True)` turns what was learned into a card, with a claim for each need.
- **LangGraph and others:** see the [integration guide](https://github.com/manzanaresnietopablo-code/hunchcard/blob/main/docs/INTEGRATION.md). To run the examples, clone the repository and try `python examples/two_agents.py`.
- **Other agents:** `hunchcard.a2a` carries cards over the [Agent2Agent protocol](https://a2a-protocol.org), and [js/hunchcard.js](https://github.com/manzanaresnietopablo-code/hunchcard/blob/main/js/hunchcard.js) has the core rules in JavaScript.

## Would it help you?

Try it with your own conversations, on your own computer. Nothing is sent anywhere.

```bash
pip install scikit-learn
python tools/try_your_data.py conversations.csv
```

It needs a CSV file with three columns (`conversation`, `text`, `need`) and tells you how many customers would not have to explain themselves again, how many mistakes there would be, and whether the gain is clear. About 300 conversations give a first answer. If it does not help you, it says so, and we would like to [hear about that too](https://github.com/manzanaresnietopablo-code/hunchcard/issues/new?template=results.md).

## Does it help?

**A cheap model first, and the dear one only when there is doubt.** The cheap model reads every message. When with its reading Hunchcard would have to ask, or would not be sure enough, Claude reads that message, and the cheap one learns from it. These are 50 new conversations, which Claude read without seeing the answers after everything was decided (`experiments/cheap_first.py`).

| Points / messages that Claude had to read | ABCD, 20 | MultiWOZ, 30 |
|---|---|---|
| Only Claude | 0.93 / 100% | 0.88 / 100% |
| **A trained classifier first** | **0.92 / 28%** | **0.91 / 36%** |
| **SmolLM2 first**, a language model of 98 MB with no training | **0.93 / 25%** | **0.93 / 55%** |
| Only the classifier | 0.59 / 0% | 0.28 / 0% |
| Only SmolLM2 | 0.38 / 0% | −0.21 / 0% |

- **This is the clearest use we have found, and it held with new conversations.** The four differences with sending everything to Claude were between −0.03 and +0.03 points, with margins of up to 0.09.
- **It saves less when people need several things.** We had hoped for less than 35% and 50% in MultiWOZ, and it was 36% and 55%.
- In the 90 conversations used to adjust it, the difference went from −0.11 to +0.03, with 21% to 60% of the messages.
- They are few conversations, they start from nothing, and only the customers' answers were simulated. With SmolLM2 it does not know how common each need is, so the points of "only Claude" change a little: 0.91 and 0.97.

**A small language model, alone.** SmolLM2 read 600 conversations of each set (`experiments/small_model.py`). Doing what it says when it is 50% sure, it made 97 to 119 wrong decisions per 100 customers. **With Hunchcard, 5 to 6.** But it does not work miracles: it solved everything in 67% of ABCD, 49% of MultiWOZ and 99.6% of Taskmaster-2, and the points stayed low (0.19, −0.17 and 0.58). A model this small needs someone behind it.

**Claude alone, or with Hunchcard.** Claude Opus 5.6 read 50 real conversations without seeing the answers, twice: deciding by itself, and rating the messages for Hunchcard to decide (`experiments/claude_alone.py`).

| | Everything solved | Wrong per 100 | Questions | Points |
|---|---|---|---|---|
| **Claude alone** | 97.4% | 0.6 | 0.12 | **0.92** |
| With Hunchcard 0.9 | 97.5% | 1.9 | 0.42 | 0.79 |
| **With Hunchcard 0.10** | 97.9% | 0.8 | 0.17 | **0.90** |

- **Hunchcard did not make Claude better.** Until 0.9 it made it worse, by asking for things that were already clear. We saw it in 40 conversations, changed what the model is asked, and checked it with these 50 new ones. Now the difference is −0.01 ±0.02.
- It is a small test with the same model in both roles, and that model helped to write Hunchcard. Only the customers' answers were simulated.

**A cheap reader that is too sure of itself.** A classifier that says "no doubt" too soon, up to 1,000 conversations in five random orders (`experiments/too_sure.py`).

| Wrong decisions per 100 / points | ABCD | MultiWOZ | Taskmaster-2 |
|---|---|---|---|
| Doing what it says | 102.7 / −2.10 | 44.4 / −0.37 | 110.9 / −2.33 |
| **Hunchcard, learning from the answers** | **4.1 / 0.46** | **3.2 / 0.57** | **3.6 / 0.56** |

- **This is what it is for.** It learns from the complaints not to believe the reader, and asks instead: about one question per customer.
- If the reader is only a bit too sure, there is little or nothing to win: with a level of 70% instead of 30%, doing what it says scored 0.61 to 0.72, and Hunchcard 0.48 to 0.65.

**Whole conversations.** 7,261 conversations with messages written by people. The assistant hears them one by one, and can act or ask. Only the customer's answers are simulated: they tell the truth, and one in 20 is misunderstood. All the assistants get the same readings from a simple classifier, understand the answers and are tuned with separate conversations. Points: 1 if everything was solved, −3 for a wrong decision, −0.3 for a question (`experiments/whole_conversations.py`).

| Points per customer | ABCD | SGD | MultiWOZ | Taskmaster-2 |
|---|---|---|---|---|
| Each message on its own | 0.33 | −0.23 | 0.47 | −0.11 |
| Adding up every message | 0.15 | 0.25 | 0.35 | 0.64 |
| Hunchcard, as it comes | 0.53 | 0.17 | 0.24 | 0.59 |
| **Hunchcard, learning from the answers** (after 300) | **0.69** | **0.42** | **0.63** | **0.84** |
| **Hunchcard, tuned** with past conversations | **0.72** | **0.42** | **0.77** | **0.87** |

- **It was the best in the four sets,** tuned or after learning, and the differences with tuned rivals are clear (95% margins). The rivals did not learn from the answers.
- **It learns on its own.** An answer to "is it a refund?" tells it if it was right, and so does a complaint. It started at 0.17 to 0.57 points and reached 0.42 to 0.84 after 300 conversations. If half of its mistakes got no complaint, the result was the same.
- **AIs can learn from each other.** A new one that started with what three others had learned, in other businesses, did better in its first 30 conversations in the four sets: 0.70 against 0.51 points in ABCD, 0.42 against 0.27 in SGD, 0.60 against 0.37 in MultiWOZ and 0.82 against 0.59 in Taskmaster-2. It was just as good when one of the three lied. They all used the same kind of reader; with different models we do not know yet.
- **Without learning or tuning it asks too much:** one to two questions per customer. Outside ABCD, that made it worse than some tuned rival.
- **It still misses needs when there are several.** After learning, it solved everything in 83% of SGD and 92% of MultiWOZ. It was 79% and 86% before it learned to ask, when people say goodbye, about a need that was only hinted at. That costs more questions, so the points did not change. Looking at each message on its own solved more, 85% and 95%, but with about three times more wrong decisions.
- **We found a mistake of ours on the way.** After attending a need, it took too long to notice the next one. We fixed it looking only at the development part of the data, and measured once on the rest. The rivals did not get that much attention from us.
- **What is clear goes first.** Someone who tried the demo said "I would like to speak to your boss" and it asked again about the shoes, because of the older messages. It has its own place in the reading now. These data do not mark such requests, so this is only tested in the exam and in the simulation.
- **A million invented situations** look for mistakes in the rules: people who ignore the question, change their mind or keep quiet when it is wrong, and readers from very good to very bad (`experiments/a_million.mjs`). Version 0.7 ignored a clear request 299,359 times and asked about something already attended 296,437 times. This one, never. In exchange it made slightly more wrong decisions, 5.5 against 5.0 per 100. It compares versions, and says nothing about real people.
- An assistant that acts on its first impression, and never asks, made 0.6 to 5.6 wrong decisions per customer.

**One handoff.** One agent reads the first half of a customer's messages and another reads the second half. 3,000 conversations from [ABCD](https://github.com/asappresearch/abcd), always tested on ones the reader had not seen (`experiments/handoff.py`).

| What the second agent gets | Handled without asking again | Wrong, of those |
|---|---|---|
| Nothing | 11% | 3.7% |
| The first agent's guess, as a fact | 100% | 9.2% |
| **A Hunchcard** | **69%** | **2.3%** |
| Everything the customer wrote | 82% | 1.1% |

In a single clean handoff like this one, passing on well-measured probabilities would do the same as a card. The card makes the difference when several agents repeat what they heard, as in the next test.

**Customer service.** 1,001 conversations between two people, one of them playing a customer with one of ten problems ([ABCD](https://github.com/asappresearch/abcd)). Agents act alone only if they are at least 93% sure, and otherwise they ask. Each cell shows how many customers were handled without asking, and how many of those were wrong. The rules of Hunchcard were fixed before this test.

| | Six agents talking | Passed through four agents | Bouncing between them |
|---|---|---|---|
| **Out of the box** | | | |
| Count every opinion | 97%, 9.6% wrong | 76%, 1.8% wrong | 91%, 3.5% wrong |
| Average, geometric mean | 2% to 5%, 0% wrong | 1% to 2%, 0% wrong | 1% to 2%, 0% wrong |
| **Hunchcard** | **50%, 0.8% wrong** | **62%, 1.5% wrong** | **62%, 1.5% wrong** |
| **After tuning each one with 1,000 past conversations** | | | |
| Count every opinion | 86%, 5.8% wrong | 66%, 1.7% wrong | 66%, 1.7% wrong |
| Geometric mean | 65%, 1.9% wrong | 68%, 1.6% wrong | 68%, 1.6% wrong |
| **Hunchcard** | **69%, 1.6% wrong** | **74%, 1.8% wrong** | **74%, 1.8% wrong** |
| One agent that reads everything | 84%, 0.7% wrong | | |

- **Without your own data to tune with, Hunchcard was the only one that worked in the three situations.** Averaging hardly ever dares to act. Counting every opinion is fine until an agent speaks twice.
- **After tuning, the lead is real but moderate:** 4 to 6 more customers handled out of every 100 than the averages, with similar errors (95% margins of 2 to 3 points).
- **What it saves depends on the price of a mistake.** If the bar for acting follows that price, a tuned Hunchcard was the cheapest of the three when a mistake cost five questions or more, by 2% to 7%. Out of the box, counting every opinion was cheaper when mistakes cost less than fifteen questions or more than twenty, because a Hunchcard never claims more than 95% (`experiments/costs.py`).
- **About 100 past conversations are enough to tune it.** `Trust.tune` then handled 70% on average, and mistakes stayed under 2.2% in every sample (`experiments/how_much_data.py`). With 10 or 25 the result varies a lot.
- **With other data the result was mixed.** We repeated the test, unchanged, with 2,000 spoken conversations from [Taskmaster-2](https://github.com/google-research-datasets/Taskmaster). Out of the box Hunchcard handled 88% with 0.1% wrong, while averaging handled 2% to 5%. After tuning it handled 4 points more than the averages, but tied with counting every opinion, at 98% (`experiments/replication.py`).
- **Most of the time it does not need to ask.** Listening as the customer talks, it was sure of the need in 85% of the conversations (2.5% wrong). If it can act in a way that suits the two likeliest needs, 95% (1.5% wrong). See `experiments/without_asking.py`.
- **If one agent can read everything, do that.** It cost about half as much. Hunchcard is for when it cannot. The shared card had no emails, phones, addresses or order numbers, which appear in the customer's messages in up to a third of the conversations.
- **With a language model** that had read the company's definitions, the relay handled 58% of 40 customers and 4% of those were wrong. Counting every opinion handled 70% with 4% wrong, so with so few cases there is no winner. Without the definitions, 11% were wrong.
- A card without notes takes about 2.7 kB, eleven times more than the customer's text. Merging two takes 0.1 ms.

**When the customer changes the subject.** First a restaurant, then a taxi. We measured each message after the first one, in two sets of conversations where most customers do this, and in two where nobody does (`experiments/changing_needs.py`).

| Right / false certainty | Adding everything (until 0.5.2) | **Hunchcard 0.6** |
|---|---|---|
| Subject changes: [SGD](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue), 27,742 messages | 68.9% / 17.8% | **77.1% / 4.4%** |
| Subject changes: [MultiWOZ](https://github.com/budzianowski/multiwoz), 5,251 messages | 59.0% / 26.0% | **67.6% / 11.4%** |
| One need: ABCD, 1,001 conversations | 94.4% / 1.1% | 93.8% / 0.8% |
| One need: Taskmaster-2, 2,000 conversations | 98.9% / 0.2% | 98.4% / 0.1% |

- **This was another mistake of ours.** The card stayed on the first need, and was sure of it.
- **It still takes two or three messages to follow the change.** In the first message after it, it is right only 23% to 31% of the time, like before. What improves is what comes next, and how sure it is.
- Our first idea worked in SGD and failed in ABCD, where it lost 14 points, so we discarded it. The one that stayed was chosen with separate data and then frozen. MultiWOZ and Taskmaster-2 were only used to check it.
- Language models [have this problem too](https://arxiv.org/abs/2609.32520).
- **Several needs in a single claim are not solved.** `Talk` opens a claim for each need, which works better (above). Before that we tried a yes-or-no claim for each need, and it did not beat a simple rule: write down every need that some message supports with more than 60%. That rule scored 0.88 (F1) in SGD and 0.95 in MultiWOZ, but it invents 10 to 26 needs for every 100 customers (`experiments/several_needs.py`).

**A limit for mistakes.** `Trust.limit_mistakes` takes past conversations and the share of mistakes you accept, and answers how sure to be (`experiments/error_limit.py`).

- **The limit held.** We drew past conversations 2,000 times for each case. The limit was broken in 0.1% of the draws at most, and we allowed 5%. Choosing the bar by eye broke a 2% limit in about half of the draws.
- **It asks for data.** With 1,000 past conversations and a 5% limit, an agent could handle 75% of ABCD alone. With 100 it could almost never promise anything, and it says so.
- **It only holds if new customers are like the past ones.** When only the three hardest needs arrived, a 3% limit ended in 5% of mistakes. Check it again when things change.
- **When it has to ask, two options are enough.** Halfway through a conversation, if the agent was not sure, the right need was one of the two likeliest 97% of the time in ABCD and 99% in Taskmaster-2. `Claim.options` gives them.

**Feelings, in many languages.** Six agents each read up to two messages from a person and then talk in pairs for five rounds. "False certainty" means ending up wrong while more than 90% sure. The rivals are agents that repeat opinions, counting each repetition a quarter as much as the first time (language models do [something like that](https://arxiv.org/abs/2610.06192)), and two cautious ways of averaging. We wrote down what would count as success before measuring.

| | Repeat opinions | Average | Geometric mean | **Hunchcard** |
|---|---|---|---|---|
| **25 languages**, 14,761 texts, simple classifiers: right | 66% | 67% | 67% | **69%** |
| False certainty | 19.6% | 0.0% | 0.1% | **0.2%** |
| **English**, 1,568 people, simple classifiers: right | 74% | 74% | 74% | **76%** |
| False certainty | 19.1% | 0.1% | 0.1% | **0.5%** |
| **A language model**, 120 people, English and Spanish: right | 84% | 81% | 80% | **81%** |
| False certainty | 14.5% | 0.1% | 0.6% | **2.7%** |
| **One of the six lies**, inventing messages: false certainty | not tested | not tested | 12.9% | **2.0%** |

What we take from this:

- Hunchcard avoids most of the false certainty and guesses slightly better than averaging, because it joins several readings of the same message.
- **With a language model and three messages per person, plain averaging was just as good.** The six agents shared one model, so they shared its mistakes.
- With longer conversations Hunchcard moved ahead: with about 7 messages and mistakes that cost three times a success, it scored 0.94 against 0.87 for the geometric mean. Those conversations were made by joining messages from different people who felt the same, so this needs a real test.
- When messages say little, always asking is almost as good as anything else.

**Feelings that change as people talk.** One agent reads a conversation line by line. We chose the setting with one part of [MELD](https://github.com/declare-lab/MELD) (a TV series), measured it once with another part, and repeated it unchanged with DailyDialog (written dialogues, as published in [RECCON](https://github.com/declare-lab/RECCON)).

| Right / false certainty | MELD, 1,864 lines | DailyDialog, 1,955 lines |
|---|---|---|
| Only the last message | 58.7% / 0.1% | 62.6% / 0.1% |
| Add everything up (Hunchcard until 0.4) | 50.3% / 7.3% | 57.7% / 7.8% |
| **Earlier messages fade (Hunchcard 0.5)** | **59.2% / 0.3%** | **63.9% / 0.2%** |

- **Our own card was getting this wrong.** Adding everything up suits a need, which stays the same, and not a feeling. With customer needs it is the other way round: 94% right adding everything, 36% when it fades that much. So only `emotion` fades like this.
- The gain over looking only at the last message is small. What matters is not adding up.
- **Learning how each person usually feels did not help.** We tried it with six people and up to 1,000 lines each. With few lines it made things worse, probably because a handful of lines shows a mood and not a habit (`experiments/usual_self.py`). It is not in the library.
- These dialogues were written or acted, and the readers are simple classifiers. On 16 acted dialogues from IEMOCAP the reader was right only 22% of the time, too little to conclude much, but adding everything up reached 39% false certainty against 2% with fading (`experiments/changing_feelings.py`).

What is missing: more language models, above all the ones that companies use as cheap; more conversations for the two models together; a comparison with handing over a summary written by a language model, which is what most teams do; conversations as they happen, several different language models, and people judging the result. The language model was Claude Opus 5.6, rating shuffled sentences without seeing the answers. Its ratings are in `experiments/llm_readings.json`; it may have seen these public texts before. Texts come from [EmpatheticDialogues](https://github.com/facebookresearch/EmpatheticDialogues) and [BRIGHTER](https://brighter-dataset.github.io) and are not included. Everything can be repeated from `experiments/`, where the full results are too.

## What it does not protect you from

- **A liar among your own agents.** If an agent you marked as known lies, everyone believes it.
- **One liar with many names.** The limit is per agent, so agents need a proven identity, such as A2A authentication.
- **A new liar can still confuse.** It rarely creates false certainty, but it lowers how often the others are right (46% instead of 76% when it invents messages). After 50 cases confirmed by people, its lies stopped working.

## Any language

Cards use neutral codes such as `tired`, and `label("tired", "ja")` gives the word people see. There are labels in 12 languages, and each piece of evidence records the language of the message.

That makes the format work everywhere. It does not make the guesses equally good everywhere: language models read emotions [worse in languages with less data](https://brighter-dataset.github.io). The translations were made by an AI and need native speakers.

## Related work

- [Epistemic Sybil Resistance](https://arxiv.org/abs/2609.01873) and [Copies or Sources?](https://arxiv.org/abs/2610.06192) study the same problem in language models: many reports are not many proofs. The idea is older than both, and robotics and sensor networks call it double counting. Hunchcard does not claim the idea. It is a small open format that applies it to what agents believe about people.
- [A2A-Psychology](https://github.com/safety-quotient-lab/a2a-psychology), [Emotion Engine](https://github.com/pioneerjeff-labs/emotion-engine), [affectus](https://github.com/n-yokomachi/affectus) and [agent-emotion-core](https://github.com/AieatAssam/agent-emotion-core) describe the state of the **agent**. Hunchcard describes what agents believe about the **person**, so they can be used together.
- [Human Context Protocol](https://icml.cc/virtual/2026/poster/67175) proposes a store of preferences that the person owns. It covers what people choose to share about themselves; Hunchcard covers what agents guess.
- [agent-handoff](https://github.com/dabit3/agent-handoff), [chain-thread](https://github.com/eugene001dayne/chain-thread) and [handoff-provenance](https://github.com/MarnieJ75/handoff-provenance) pack and check what one agent hands to another. Hunchcard covers one part of that: how sure to be about the person. It can travel inside them.
- [What Survives Preregistered Testing in Multi-Agent Handoffs?](https://arxiv.org/abs/2612.04274) is worth reading before splitting work between agents. In over 8,000 workflows, one agent with the whole request was the cheapest design for every model, and no form of handoff won consistently.
- [EmotionML](https://www.w3.org/TR/emotionml/) is the W3C format for annotating emotions.

## Do not use it to

- score, rank or watch people;
- infer emotions at work or in education (the library refuses, and EU law bans it with few exceptions);
- diagnose anyone, or make decisions about someone without their knowledge.

The library cannot check that consent is real. Whoever uses it is responsible for that and for the law that applies to them.

## Contributing

See [CONTRIBUTING.md](https://github.com/manzanaresnietopablo-code/hunchcard/blob/main/CONTRIBUTING.md). Licensed under [Apache 2.0](https://github.com/manzanaresnietopablo-code/hunchcard/blob/main/LICENSE). It was written with the help of Claude, an AI by Anthropic.

<!-- mcp-name: io.github.manzanaresnietopablo-code/hunchcard -->
