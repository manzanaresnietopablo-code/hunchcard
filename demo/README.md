# Demo

**[Try it](https://manzanaresnietopablo-code.github.io/hunchcard/demo/)** · Write as if you were a customer and watch what two agents believe, when they act and what they ask. In English and Spanish.

To run it on your computer, start `python -m http.server` in the root of the repository and open <http://localhost:8000/demo/>.

- It uses the real library, [js/hunchcard.js](../js/hunchcard.js), with the rules in the README: agents act when they are 93% sure. How someone seems to feel is a separate claim that fades.
- **On the web, a small linear model reads the messages**, inside your browser (`train.py`, 366 kB). It is there so that anyone can try the demo, and it makes mistakes. In the last exam, 60 sentences written as people type and never seen before, it got 31 right. The first version got 19. Those sentences were then added to the training. For feelings, it gets 67% of the BRIGHTER test texts right, against 39% for always choosing the commonest one.
- **Inside Claude, the same page can use Claude to read them.** That is how it is meant to work: a language model rates the evidence, and Hunchcard decides what to make of it. We have not measured that version yet.
- When the person confirms what they need, that matter is settled and the next message starts a new claim that begins from there.
