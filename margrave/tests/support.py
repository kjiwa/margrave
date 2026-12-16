"""What the tests share: a campaign name, a text policy and the SRD slice."""

import re

from margrave.memory import MemoryRepository
from margrave.srd import bundled
from margrave.text import TextPolicy

SRD = bundled()
CAMPAIGN = "west"
_IDENTIFIER = re.compile(r"@|\d[\d -]{6,}\d")


def _typed(noun: str, verb: str = "", *values: object) -> str:
    return " ".join(str(p) for p in (noun, verb, *values) if p != "")


TEXT = TextPolicy(lambda text: _IDENTIFIER.search(text) is not None, _typed)


def memory_repository():
    """An in-memory repository holding a campaign named `CAMPAIGN`."""
    repo = MemoryRepository()
    assert repo.create_campaign(CAMPAIGN, 7)
    return repo
