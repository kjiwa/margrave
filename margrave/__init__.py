"""A West Marches campaign engine: SRD 5.1 rules, a hex map and expeditions, with every roll
resolved in code. The modules listed here are the public API; the
[README](https://github.com/kjiwa/margrave#readme) has an example and how they fit together.
"""

from margrave import (
    actions,
    campaigns,
    characters,
    expedition,
    memory,
    repository,
    srd,
    table,
    text,
)
from margrave.memory import MemoryRepository
from margrave.repository import Repository
from margrave.srd import SRD_DIR, Srd
from margrave.text import TextPolicy

__all__ = [
    "SRD_DIR",
    "MemoryRepository",
    "Repository",
    "Srd",
    "TextPolicy",
    "actions",
    "campaigns",
    "characters",
    "expedition",
    "memory",
    "repository",
    "srd",
    "table",
    "text",
]
