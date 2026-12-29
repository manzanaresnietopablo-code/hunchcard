"""Carry cards over the Agent2Agent (A2A) protocol as a data-only extension."""
from __future__ import annotations

from .card import Card

URI = "https://github.com/manzanaresnietopablo-code/hunchcard/v0.2"
KEY = URI + "/card"
HEADERS = {"A2A-Extensions": URI}


def extension() -> dict:
    """Entry for `capabilities.extensions` in an A2A Agent Card."""
    return {"uri": URI, "description": "Shares cautious, evidence-based and consented claims about a person.", "required": False}


def attach(message: dict, card: Card, notes: bool = True) -> dict:
    """Return a copy of an A2A message that carries the shareable part of the card."""
    return {**message, "metadata": {**message.get("metadata", {}), KEY: card.for_sharing(notes).to_dict()}}


def read(message: dict) -> Card | None:
    """The card in a message, validated, or None if it has none."""
    data = message.get("metadata", {}).get(KEY)
    return None if data is None else Card.from_dict(data)
