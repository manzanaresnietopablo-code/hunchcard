"""Hunchcard: a shared, cautious way for agents to say what they think they know about a person."""
from .card import Card, CardError, Claim, Consent, Evidence, evidence_id, merge_dicts
from .labels import CODES, LANGUAGES, label
from .decide import Decision, Doubt, decide
from .trust import Trust
from .experience import Experience
from .packs import pack, packs
from .practice import tune
from .reader import Listener, connect, guide, read_message
from .talk import Reading, Step, Talk

__all__ = ["CODES", "LANGUAGES", "label", "Card", "CardError", "Claim", "Consent", "Evidence", "evidence_id", "merge_dicts", "Decision", "Doubt", "decide", "read_message", "Trust", "Listener", "connect", "guide", "Reading", "Step", "Talk", "tune", "Experience", "pack", "packs"]
__version__ = "0.11.0"
