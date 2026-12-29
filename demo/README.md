# Demo

Write as if you were a customer and watch what two agents believe, when they act and what they ask. In English and Spanish.

```bash
python -m http.server      # from the root of the repository
```

Then open <http://localhost:8000/demo/>. Everything runs in the browser and nothing is sent.

- It uses the real library, [js/hunchcard.js](../js/hunchcard.js). The rules for acting are the ones in the README: 93% sure.
- The reader is a small linear model (161 kB, `train.py`), not a language model. It gets 39 of the 44 test sentences in `phrases.py` right, which we wrote ourselves, and it was unsure in the other five. In a product, your language model does this job with `read_message`.
- When the person confirms what they need, that matter is settled and the next message starts a new claim that begins from there.
