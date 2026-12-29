# Changelog

The format of the card and the library have separate versions. This is library 0.4.0, which reads and writes cards 0.2.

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
