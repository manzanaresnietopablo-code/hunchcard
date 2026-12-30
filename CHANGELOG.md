# Changelog

The format of the card and the library have separate versions. This is library 0.12.0, which reads and writes cards 0.2.

## 0.12.0

- **The cheap model learns from the dear one.** Each time the dear one reads a message, what the cheap one would have done is a lesson for its `Experience`. With a better reader at hand, it also has to be surer to act alone, and 2% of the messages that nobody doubts are checked.
- **Checked with 50 new conversations**, read after everything was decided: the result was within 0.03 points of sending everything to Claude, with 25% to 55% of the messages. In MultiWOZ it saves a little less than we had hoped.
- `GET /stats` in `hunchcard serve`: messages, questions, mistakes, and how much the dear model had to read.
- In Spanish: [a page for companies](docs/EMPRESAS.es.md) and [what the research says about helping people](docs/PERSONAS.es.md).

## 0.11.0

- **A cheap model first, and a dear one only when there is doubt:** `Listener(needs, cheap, expert=dear)`. In 70 conversations of ABCD it did as well as Claude alone with 12% to 23% of its readings. In JavaScript and in `hunchcard serve` too.
- **The first test with a real small language model.** SmolLM2, 98 MB, reads backwards: how expected is this message, if that is what they need? With Hunchcard its wrong decisions went from about 100 per 100 customers to 5 or 6. Alone it is still not good enough.
- **`talk` is now based on published research**, in [docs/PEOPLE.md](docs/PEOPLE.md), with what it does not do and why. A weak sign of danger is asked about at once instead of waiting. After a "no", a clear sign still counts. No psychologist has reviewed it.
- `experiments/listen_or_advise.py`: 1,300 support conversations rated by who asked for help. "Always listen before you advise" did not hold, so it is not a rule here.
- A pack can say `how` to attend each need, and `guide` uses it.

## 0.10.0

- **It no longer gets in the way of a strong model.** We compared Claude alone and with Hunchcard for the first time, and Hunchcard 0.9 made it worse: it asked four times more. The model is now asked which needs leave no reasonable doubt, and not only which ones were asked for in plain words. In 50 new conversations it decides as well as alone, and no better. The README now says when not to use it.
- **It learns how far to believe "no doubt".** Each reader's own confidence counts, and not only how often it is right on the whole. With a cheap reader that is too sure of itself, wrong decisions went from 44 to 111 per 100 down to 3 or 4.
- Fixed: `Experience` could go on trusting a reader that was always wrong, when it was more wrong the surer it was.
- `experiments/claude_alone.py`, with the readings, and `experiments/too_sure.py`.
- `Experience` has a simpler format: it cannot load what 0.8 or 0.9 learned about requests in plain words, and starts that part again. In MCP, `asked_for` is now `no_doubt`.

## 0.9.0

- **It misses fewer needs.** Three out of four needs that were missed had been taken for more of the same. Now the hint is kept, and when the person says goodbye it asks about it: "before you go, did you also need...?" Only with `Experience`, which learns if those hints are worth anything. After learning, it solves everything in 83% of SGD instead of 79%, and in 92% of MultiWOZ instead of 86%. It costs more questions, so the points stay the same.
- **It knows when something is for a person.** `to_person`, `urgent`, and fewer questions for someone who is fed up. `note()` tells whoever takes over what is known.
- **`hunchcard serve`** answers over HTTP, for programs in any language.
- **Ready lists of needs** with `pack`: shop, clinic, hotel, phone company, app, and `talk`, for people telling you about their life. An AI wrote them; read them before using them.
- `Experience` counted some questions that had not been asked in the end as if they had been right. Fixed.
- The demo can be a shop, a clinic, a hotel, a phone company, an app or a chat about your life, when Claude reads.
- In JavaScript, everything except the server, the note and the lists. The format of the card does not change.

## 0.8.0

- **What people ask for in plain words goes first.** "I would like to speak to your boss" was buried by older hints, and it asked again about the shoes. It happened to a real person in the demo. A reading now has `clear`, and those needs are attended at once.
- **It learns from the answers.** `Experience` keeps count of how often a hunch was right, from "yes", "no" and complaints. Without any labels, it asks two to four times less after 300 conversations, in four sets of conversations.
- **Several AIs can put their experience together** with `Experience.merge`. Only numbers travel, and each AI is counted once.
- It no longer asks about something that is already attended. In conversations with several needs, about a third of its questions were like that.
- `experiments/a_million.mjs`: a million invented situations to look for mistakes. They found three rare ones, now fixed: attending again what someone had just rejected, asking about something attended in the same step, and repeating a question without end.
- The exam has six new customers, 61 in all. Tuned with past conversations, the result in SGD went down from 0.47 to 0.42 points, and the rest did not change.
- In JavaScript, `js/experience.js`. In MCP, `hear` has `asked_for`. The format of the card does not change.

## 0.7.0

- **Any AI can now hold the whole conversation.** `Listener` puts your language model to rate each message, and `Talk` decides whether to act, ask, listen or call a person. It understands "both", "neither" and "that's not it", and keeps a claim for each need. Until now this only existed inside the demo. It is in JavaScript too (`js/talk.js`, `js/reader.js`), checked with the same conversations.
- **It notices the next need sooner.** After attending one, it starts again with a new claim, and keeps the hints of something else. In the development data the new needs were getting lost.
- `connect` makes a model function for any service with `/chat/completions`, also on your own computer. `guide` puts each step in words. `tune` finds the best settings with past conversations.
- `hunchcard exam`: 55 simulated customers for your model, alone and with Hunchcard. The demo has the same comparison when Claude reads.
- MCP: `hear` and `card_from_conversation`.
- `experiments/whole_conversations.py`: 7,261 conversations with questions and answers. `experiments/several_needs.py`: a yes-or-no claim for each need did not beat a simple rule, so it is not in the library.
- A new demo in `demo/`: write as a customer and watch two agents believe, act and ask.
- The format of the card does not change. The limits of the format now say what happens when someone changes the subject after a statement.

## 0.6.0

- **Customers change the subject, and a card now notices.** Up to 0.5.2, needs were simply added up. In conversations where the customer moves on to something else, the card stayed on the old need, and was sure of it: 18% to 26% false certainty. Now earlier messages can only make anyone as sure as is reasonable if there is a 3% chance of a change between messages. It is right 8 to 9 points more often there, and loses about half a point when the need stays the same.
- `Trust.limit_mistakes` finds how sure to be so that mistakes stay under the limit you choose, or tells you that your past conversations cannot support that promise.
- `Claim.options` gives the two likeliest needs, to ask "is it this or that?".
- All the tests were repeated with the new rule. Most figures move by a point or less. Following a customer from the start, it now acts alone in 85% of the conversations instead of 79%, with 2.5% wrong instead of 2.0%.
- The format of the card does not change.

## 0.5.2

- `hunchcard mcp` starts the MCP server, so assistants can run it without installing anything: `uvx --with "mcp>=2.4" hunchcard mcp`.
- Published on PyPI and in the MCP Registry from GitHub, without passwords.

## 0.5.1

- `tools/try_your_data.py` tells you, with your own conversations and on your own computer, whether Hunchcard would help.
- `experiments/handoff.py`: one handoff between two agents, on 3,000 conversations.
- The library installs on Python 3.10 with its test tools. The MCP server needs 3.11.

## 0.5.0

- **Feelings fade.** Up to 0.4, a card added up everything a person had said in the last hour. In conversations where feelings change, that was worse than looking only at the last message: 50% right against 59%, and 7% false certainty. Now each new message in an `emotion` claim weakens the earlier ones. Needs still add up. The format of the card does not change.
- `experiments/changing_feelings.py`: how we found it, and the same test on other dialogues.
- `experiments/usual_self.py`: learning how each person usually feels did not help, so it is not in the library.
- `experiments/without_asking.py`: how far an agent gets without asking.

## 0.4.0

- `Trust.tune` learns how sure to be from past cases. Strangers keep their limit.
- `experiments/how_much_data.py`: about 100 past conversations give most of the benefit.
- `experiments/replication.py`: the customer service test repeated with other data. It confirmed the lead over averaging, not over counting every opinion.

## 0.3.0

- Tested on customer service conversations, with the rules of 0.2 unchanged and every rival tuned.
- `for_sharing(notes=False)` removes what the person wrote before a card leaves the company.
- `merge_dicts`, a reducer for shared state such as LangGraph's.
- Integration guide, and measures of size, speed and personal data.

## 0.2.0

- Trust belongs to the receiver, starts at 0.7 and is earned. One unknown agent has a limit.
- Several readings of one message are averaged instead of keeping the most cautious one, which a liar could use to erase evidence.
- `stated_by` says who heard the person. Statements dated in the future are refused.
- Message ids can use a shared key, because a plain hash of a short text can be guessed.
- Much stricter validation, found by damaging cards at random.
- Tests in 25 languages, with a language model and with four attacks.

## 0.1.0

- First version. Never published.
