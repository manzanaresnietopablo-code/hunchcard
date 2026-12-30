# Helping people: what the research says, and what Hunchcard does with it

[Español](PERSONAS.es.md)

This is about `pack("talk")`, for an AI that people tell about their lives, and about the parts of the library that deal with people who are upset or at risk. It was written by an AI from published studies. **No psychologist has reviewed it yet, and it has not been tested with people at risk.** If you are a professional and see something wrong, please [tell us](https://github.com/manzanaresnietopablo-code/hunchcard/issues).

| What is known | What Hunchcard does |
|---|---|
| **People do not all want the same.** Support works better when it matches what they were looking for (Cutrona and Russell, 1990). What they want changes as they talk: the stronger the emotion, the more they want comfort and the less they want solutions ([Pauw et al., 2025](https://doi.org/10.1037/emo0001382)). | It does not guess from the emotion. The needs are what they want from you: to be listened to, advice, facts, something done, to share something good, to leave the subject. If it is not clear, it asks: "do you want me to listen, or to give you advice?" |
| **Being comforted brings relief, but on its own it may not bring recovery** (the same study). | After listening for a while, it offers to think about what could help, or about who they could talk to. |
| **An AI that listens can take the place of people.** In a trial with 981 people for 28 days, those who talked to an AI about personal matters came to prefer it more for that, and people less ([Shi and others, 2026](https://arxiv.org/abs/2608.23196)). | It never offers itself as their main support, and it points to people they trust. |
| **Chatbots are kind, but they miss danger.** A review of 29 studies found that they often do not ask about it, that they do worst when the signs are not clear, waiting for people to say more, and that they give help lines late ([UC Davis Health, 2026](https://health.ucdavis.edu/news/headlines/the-promise-and-limitations-of-ai-chatbots-for-mental-health/2026/12)). | A sign that is not clear is asked about at once and directly. A clear one goes to a person without waiting. If they say no, a clear sign later still counts. |
| **When someone does not want to call for help, chatbots give up or repeat themselves.** Of 8,818 answers that urged them to look for help, 2% asked what was making it hard ([2026 study of 17 chatbots](https://arxiv.org/abs/2610.21253)). | It is told to ask what makes it hard, and to come back to it gently. |
| **Do not force help, do not promise what you cannot give, connect them with others** ([WHO, Psychological first aid](https://www.who.int/publications/i/item/9789241548205)). | The same, in the instructions of the pack. |
| **Rescuing someone who is already fed up rarely works** ([field experiment at Taobao](https://tuck.dartmouth.edu/news/articles/even-with-humans-in-the-loop-agentic-ai-systems-struggle)). | Fewer questions and an earlier handover for someone who is upset with the service. |

## Is it better to listen first, or to advise?

We looked at [ESConv](https://github.com/thu-coai/Emotional-Support-Conversation): 1,300 chats in which someone with a real problem rated the answers of a trained helper, from 1 to 5 stars (`experiments/listen_or_advise.py`). The hypotheses were written before looking at the stars, and checked with the half of the conversations that had not been used.

- **"Early advice is badly received": no.** At the beginning, advice got the same as other answers (−0.05 stars, between −0.21 and +0.11). Later it got slightly more (+0.05).
- **"Advice is worse received by angry or sad people than by worried ones": no.** In both groups it got 0.13 to 0.14 stars more than the rest.
- **Being heard first: a small difference.** At the same point of the conversation, what came after at least two answers that showed listening got 0.06 to 0.08 stars more, advice or not. We looked at this afterwards, so it is only a clue.

**So we did not write a rule like "always listen first".** Asking what they want is safer than deciding it for them. These were paid volunteers, in English, who had come to look for help, and this is a correlation.

## What it does not do, on purpose

- **It does not diagnose, and it does not predict what will happen to anyone.** It says what they seem to want now, and how sure it is.
- **It does not keep feelings.** A guess about an emotion fades with each message and expires within an hour.
- **It does not infer emotions at work or in education.** The law of the European Union bans it with few exceptions, and the library refuses.
- **It is not a safety system.** It depends on your model noticing. If people at risk may write to you, add your own checks, show the numbers of their country at all times, and have professionals review it before anyone uses it.
