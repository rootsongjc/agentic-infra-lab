"""The page's texts: the application sends keys and values, the page has the sentences.

The sentences are in static/strings.en.json and static/strings.zh.json, one table per
language with the same keys. What the application reports about a job (a step's text,
a note, a row of the timeline) is a message, not a sentence:

    {"k": "step.sandbox.ready", "v": {"s": "3.1"}}     a key, and the values its sentence takes
    {"raw": "normalize"}                                text that is shown as it is

so the page can show it in either language and switch while a job runs. A value may be
a message itself, a list of messages (joined as clauses) or a list of plain values
(joined as "1, 2 and 3"). Shown as it is, in every language: names of projects and
products, a provider's or a command's own words, the prompt the agent wrote.

`render` is the same filling-in as the page's, for the tests and for anything that
wants a sentence on the server side; it fails on a key or a value that is missing.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

LANGS = ("en", "zh")
STATIC = Path(__file__).parent / "static"
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def K(key: str) -> str:
    """Marks a string as a key of the tables, where it is not the argument of m(): the test finds it by this."""
    return key


def m(key: str, **values) -> dict:
    return {"k": key, "v": values} if values else {"k": key}


def raw(text) -> dict:
    return {"raw": str(text)}


@lru_cache
def table(lang: str) -> dict[str, str]:
    return json.loads((STATIC / f"strings.{lang}.json").read_text(encoding="utf-8"))


def render(message, lang: str = "en") -> str:
    strings = table(lang)

    def show(value) -> str:
        if isinstance(value, dict):
            return render(value, lang)
        if isinstance(value, (list, tuple)):
            parts = [show(item) for item in value]
            if any(isinstance(item, dict) for item in value):
                return strings["list.clause"].join(parts)
            return parts[0] if len(parts) == 1 else strings["list.sep"].join(parts[:-1]) + strings["list.last"] + parts[-1]
        return str(value)

    if message is None:
        return ""
    if isinstance(message, str):
        return message
    if "raw" in message:
        return message["raw"]
    values = message.get("v", {})
    return PLACEHOLDER.sub(lambda found: show(values[found.group(1)]), strings[message["k"]])
