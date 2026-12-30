# Demo

**[Try it](https://manzanaresnietopablo-code.github.io/hunchcard/demo/)** · Write as if you were a customer and watch what two agents believe, when they act and what they ask. In English and Spanish.

To run it on your computer, start `python -m http.server` in the root of the repository and open <http://localhost:8000/demo/>.

- It uses the real library, [js/hunchcard.js](../js/hunchcard.js), with the rules in the README: agents act when they are 93% sure. The conversation is [js/talk.js](../js/talk.js), the same that you can use with your AI. How someone seems to feel is a separate claim that fades.
- `talk.js` only adds the mood and the second agent. What the person says goes first: "both", "neither" and "that's not it" count more than any guess, but only about what was asked. It offers two options at most, keeps a claim for each thing they need, and calls a person when it is stuck.
- `reader.js` has two readers. **On the web, a small linear model reads the messages**, inside your browser (`train.py`). It is there so that anyone can try the demo, and it makes mistakes. In the last exam with sentences it had never seen, 60 written as people type, it got 31 right. The first version got 19. Those sentences were then added to the training. For feelings, it gets 67% of the BRIGHTER test texts right, against 39% for always choosing the commonest one.
- **Inside Claude, the same page can use Claude to read them.** That is how it is meant to work: a language model rates the evidence, and Hunchcard decides what to make of it.
- `exam.js` puts it on the ropes: 61 simulated customers who get angry, change their mind, ask for several things or answer "both". The page has a button for it, and it runs on every change. When Claude reads, it takes the exam twice: deciding by itself and with Hunchcard. Any other model can take it with `hunchcard exam`. With the small reader all of them are solved in the end, but we wrote both the customers and the program, so this finds mistakes and does not measure how good it is with real people.
- The first real person who tried it answered "both" to "is it X or Y?" and got stuck. That is why the exam exists. If it fails for you, [tell us](https://github.com/manzanaresnietopablo-code/hunchcard/issues/new?template=results.md).
