"""What a host decides about the words players type: which name someone, and how a
command is spelled."""

from collections.abc import Callable
from typing import NamedTuple

__all__ = ["TextPolicy"]


def _names_no_one(text: str) -> bool:
    return False


def _words(noun: str, verb: str = "", *values: object) -> str:
    return " ".join(str(word) for word in (noun, verb, *values) if word != "")


class TextPolicy(NamedTuple):
    """The host's rules for a player's words, passed to any function that stores or
    echoes them."""

    names_someone: Callable[[str], bool] = _names_no_one
    """True when the text carries a personal identifier, which keeps it out of what is
    stored. By default nothing does."""
    command: Callable[..., str] = _words
    """`command(noun, verb, *values)` is the command as a player types it, for messages
    that tell a player what to type. By default its non-empty words joined by spaces."""

    def __repr__(self) -> str:
        # The default is in the signature of every function that takes a policy.
        if self == TextPolicy():
            return "TextPolicy()"
        return f"TextPolicy(names_someone={self.names_someone!r}, command={self.command!r})"


def printable(text: str) -> bool:
    """Whether every character of `text` is printable ASCII (space to `~`)."""
    return all(" " <= c <= "~" for c in text)
