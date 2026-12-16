from zoneinfo import ZoneInfo

import pytest

from margrave import journal
from margrave.tests.support import TEXT


def test_entry_keeps_author_text_and_expedition():
    assert journal.entry("ada", "Found the tower.", "0001", policy=TEXT) == {
        "author": "ada",
        "text": "Found the tower.",
        "expedition": "0001",
    }


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "x" * (journal.MAX_CHARS + 1),
        "caf" + chr(233) + " stop",
        "tab\there",
        "call 555-123-4567 now",
        "mail ada@example.com",
    ],
)
def test_entry_refuses_bad_text(text):
    with pytest.raises(journal.JournalError):
        journal.entry("ada", text, "0001", policy=TEXT)


def test_entry_accepts_the_longest_text():
    assert journal.entry("ada", "x" * journal.MAX_CHARS, None, policy=TEXT)["text"]


def test_line_shows_local_time_author_and_text():
    item = journal.entry("ada", "Found the tower.", "0001", policy=TEXT)
    line = journal.line(item, 1_800_000_000.0, ZoneInfo("UTC"))
    assert line == "01-15 08:00 ada: Found the tower."


def test_an_entry_without_a_policy_names_no_one():
    item = journal.entry("GM", "call 555 123 4567", None)
    assert item["text"] == "call 555 123 4567"
