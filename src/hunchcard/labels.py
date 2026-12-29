"""Cards carry language-neutral codes; people see labels in their own language.

The codes are optional: a claim may use any hypotheses. Labels come from
labels.json, and native speakers are welcome to correct them.
"""
import json
from importlib.resources import files

_DATA = json.loads((files(__package__) / "labels.json").read_text(encoding="utf-8"))
LANGUAGES = sorted(_DATA)
CODES = list(_DATA["en"])


def label(code: str, lang: str = "en") -> str:
    """The label for a code, or the code itself when there is no translation."""
    return _DATA.get(lang.split("-")[0].lower(), {}).get(code, code)
