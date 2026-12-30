"""Needs already written for some kinds of service, to start from. Read them and change what does not fit yours.

    Listener(**pack("clinic"), llm=my_model)
"""
from __future__ import annotations

import json
from importlib.resources import files
from typing import Any


def packs() -> dict[str, str]:
    """The names, and what each one is for."""
    return {k: v["about"] for k, v in _all().items()}


def pack(name: str) -> dict[str, Any]:
    """The needs, which ones always go to a person and, in some, `how` to attend each one, which only Listener uses."""
    every = _all()
    if name not in every:
        raise KeyError(f"there is no pack {name!r}. There are: {', '.join(every)}")
    return {k: v for k, v in every[name].items() if k != "about"}


def _all() -> dict[str, Any]:
    return json.loads(files("hunchcard").joinpath("packs.json").read_text(encoding="utf-8"))
