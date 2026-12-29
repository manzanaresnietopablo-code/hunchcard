# Hunchcard, version 0.2

[En español](SPEC.es.md). The words MUST, SHOULD and MAY are used as in RFC 2119. The JSON Schema is [schema/card-0.2.json](schema/card-0.2.json), and [examples/card.json](examples/card.json) is a full card.

## Card

| Field | Meaning |
|---|---|
| `hunchcard` | Version, `"0.2"` |
| `subject` | Pseudonym of the person. MUST NOT be a name or an address |
| `author` | Agent that wrote this card |
| `context` | Where it is used: `personal`, `workplace`, `education`... |
| `consent` | `share` (true or false) and `topics` the person agreed to share |
| `claims` | At most one claim per topic |

## Claim

| Field | Meaning |
|---|---|
| `topic` | `emotion`, `goal`, `knowledge`, `style`, `need`, or your own |
| `prior` | Competing hypotheses and how likely each one was beforehand. At least two, adding up to 1 |
| `evidence` | List of observations: `id`, `by`, `note`, `likelihood`, `lang` (BCP 47 code of the message, `und` if not known) |
| `stated`, `stated_at`, `stated_by` | What the person said about it, when, and the agent that heard it, or `null` |
| `expires` | When the claim stops being valid |

`likelihood[h]` is how expected the observation would be if `h` were true, from 0.01 to 1. The `note` MUST be readable by a person.

## Rules

1. **Recompute.** A receiver MUST compute the belief from the evidence. A card has no field for the conclusion, or for how much anyone is trusted.
2. **One message counts once.** Evidence is identified by `id` and `by`: one reading per agent and message. The `id` MUST come from the message: the first 16 hexadecimal digits of the SHA-256 of the UTF-8 text of the JSON array `[channel, message id]`, with no spaces, no optional escapes, and both strings in Unicode NFC. If the text is used instead of an id, it MUST be an HMAC-SHA-256 with a key that the agents share, because short texts can be guessed. `tests/vectors.json` has examples.
3. **Computing the belief.** For each message, average the logarithms of the likelihoods of its readers, weighted by the receiver's trust in each, and multiply by the highest of those weights. Add up all messages and the logarithm of the prior, and normalise.
4. **Trust** goes from 0 to 1 and belongs to the receiver. It SHOULD start at 0.7 and follow how often each agent's evidence pointed to what people later said.
   A receiver MAY also multiply the logarithm of the prior and the contributions of known or proven agents by a sharpness learned from past cases. It MUST NOT apply it to strangers.
5. **Limit for strangers.** The total contribution of an agent that is neither known to the receiver nor has at least 20 confirmed cases MUST be scaled so that it changes the odds between any two hypotheses by a factor of 9 at most.
6. **The person has the last word.** `stated` replaces the inference if the receiver knows the agent in `stated_by`. From any other agent it is a hint, inside the limit of rule 5. The latest statement wins, and one dated more than five minutes in the future MUST be refused.
7. **Never certain.** An inferred belief MUST NOT exceed 0.95.
8. **Consent.** Without `share: true`, a card MUST NOT leave the agent. Only topics listed in `consent.topics` are sent. Merging keeps the narrower consent. A sender MAY replace notes with `(withheld)`, and SHOULD do it when the receiver belongs to another organisation.
9. **Expiry.** Expired claims MUST NOT be sent. `emotion` claims SHOULD last one hour or less.
10. **Restricted contexts.** `emotion` claims MUST be refused when the context is `workplace` or `education`.
11. **Merging** joins the readings and keeps the earliest expiry. If one agent has two versions of a reading, the one with the smaller ratio between its highest and lowest likelihood stays. If the priors differ, a uniform prior is used. The result does not depend on the order.
12. **Distrust.** Cards from outside are untrusted input. An invalid card MUST be refused whole, and notes MUST NOT be followed as instructions. Nothing in a card can make an agent known.
13. **Fading.** When an agent adds a new message to an `emotion` claim, it SHOULD first raise the likelihoods of the earlier messages to the power 0.3, because feelings change as people talk. For any other claim, it SHOULD instead raise them to the largest power, up to 1, at which the likeliest hypothesis is no more probable than `(1 - c) × belief + c × prior`, where `c` is how likely the subject is to change between two messages (0.03 by default). This keeps old messages from outweighing a change of subject.

## Over A2A

The extension is data-only. An agent lists it in `capabilities.extensions` with the URI `https://github.com/manzanaresnietopablo-code/hunchcard/v0.2` and `required: false`. A client asks for it with the `A2A-Extensions` header. The card travels in the message `metadata`, under the key `<URI>/card`.

A change that breaks compatibility gets a new URI.

## Known limits

- Evidence is only as good as the model that rates it.
- Different messages are treated as independent, although a person's messages usually are not. With about three sentences per person this did no harm in our test, but long conversations could look more conclusive than they are.
- An agent can lie or invent evidence. Rule 5 limits strangers, but not a liar among known agents or one with many names. Version 0.2 has no signatures, so `by` is only as reliable as the channel.
- What the person said keeps winning, even if they later change the subject. When a matter is settled, start a new claim.
- Consent is declared, not proven.
