"""A West Marches campaign engine: SRD 5.1 rules, a hex map and expeditions, with every roll
resolved in code. The modules listed here are the public API; the
[README](https://github.com/kjiwa/margrave#readme) has an example and how they fit together.
"""

from margrave import (
    actions,
    campaigns,
    characters,
    expedition,
    hexmap,
    intent,
    journal,
    memory,
    repository,
    roster,
    rounds,
    sites,
    srd,
    table,
    testing,
    text,
    town,
)
from margrave.memory import MemoryRepository
from margrave.repository import Repository
from margrave.text import TextPolicy

__all__ = [
    "MemoryRepository",
    "Repository",
    "TextPolicy",
    "actions",
    "campaigns",
    "characters",
    "expedition",
    "hexmap",
    "intent",
    "journal",
    "memory",
    "repository",
    "roster",
    "rounds",
    "sites",
    "srd",
    "table",
    "testing",
    "text",
    "town",
]
