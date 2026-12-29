"""Hunchcard: a shared, cautious way for agents to say what they think they know about a person."""
from .card import Card, CardError, Claim, Consent, Evidence, evidence_id, merge_dicts
from .labels import CODES, LANGUAGES, label
from .decide import Decision, Doubt, decide
from .trust import Trust
from .reader import read_message

__all__ = ["CODES", "LANGUAGES", "label", "Card", "CardError", "Claim", "Consent", "Evidence", "evidence_id", "merge_dicts", "Decision", "Doubt", "decide", "read_message", "Trust"]
__version__ = "0.5.0"
