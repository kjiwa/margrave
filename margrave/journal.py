"""Campaign journal entries: validated text and its display line."""

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from margrave.text import TextPolicy, printable

__all__ = [
    "JournalError",
    "entry",
    "line",
]

MAX_CHARS = 300


class JournalError(ValueError):
    """A journal entry cannot be written as asked."""


def entry(
    author: str,
    text: str,
    expedition: str | None,
    author_handle: str = "",
    *,
    policy: TextPolicy = TextPolicy(),
) -> dict[str, Any]:
    """The journal item for `text`, written by `author` during `expedition` (an id, or
    None) and, when given, by the player `author_handle`.

    Raises `JournalError` when `text` is empty, over 300 characters, not printable ASCII
    or names someone under `policy`.
    """
    if not text.strip():
        raise JournalError("journal text is empty")
    if len(text) > MAX_CHARS:
        raise JournalError(f"journal text is over {MAX_CHARS} characters")
    if not printable(text):
        raise JournalError("journal text must be printable ASCII")
    if policy.names_someone(text):
        raise JournalError("journal text carries a personal identifier")
    item = {"author": author, "text": text, "expedition": expedition}
    if author_handle:
        item["author_handle"] = author_handle
    return item


def line(item: dict[str, Any], ts: float, tz: ZoneInfo) -> str:
    """The entry as one line, `MM-DD HH:MM author: text`, with the time `ts` (seconds
    since the epoch) shown in `tz`."""
    when = datetime.fromtimestamp(ts, tz).strftime("%m-%d %H:%M")
    return f"{when} {item['author']}: {item['text']}"
