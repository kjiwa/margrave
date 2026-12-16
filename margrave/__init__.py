"""West Marches rules: dice, characters, the SRD 5.1 slice, the hex map and expeditions."""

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
