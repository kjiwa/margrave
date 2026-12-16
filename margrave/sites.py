"""The site a feature hex holds: a name and three stages, derived from the seed."""

import hashlib
from dataclasses import dataclass
from typing import Any

from margrave import hexmap

__all__ = [
    "ADJECTIVES",
    "KINDS",
    "Site",
    "SiteError",
    "cleared",
    "site",
]

KINDS = ("approach", "challenge", "sanctum")
ADJECTIVES = (
    "Ashen",
    "Hollow",
    "Sunken",
    "Gilded",
    "Broken",
    "Silent",
    "Crooked",
    "Forgotten",
    "Weeping",
    "Iron",
    "Pale",
    "Drowned",
)
"""The first word of a site's name; the second is the hex's feature."""
STAGES = {
    "ruins": ("a tumbled gatehouse", "the guarded hall", "the buried vault"),
    "cave": ("a narrow mouth", "the bone-strewn dark", "the deep chamber"),
    "shrine": ("an overgrown path", "the defiled nave", "the hidden altar"),
    "tower": ("a crumbling stair", "the garrison floor", "the topmost room"),
    "lair": ("a trampled track", "the nesting ground", "the hoard"),
}
SEVERITY_DC = {1: 10, 2: 15, 3: 20}
# SRD 5.1, Traps, Damage Severity by Level: (highest level, dice for setback/dangerous/deadly)
HAZARD_DICE = (
    (4, ("1d10", "2d10", "4d10")),
    (10, ("2d10", "4d10", "10d10")),
    (16, ("4d10", "10d10", "18d10")),
    (20, ("10d10", "18d10", "24d10")),
)


class SiteError(ValueError):
    """A site question the rules cannot answer."""


@dataclass(frozen=True)
class Site:
    """The site a feature hex holds."""

    name: str
    """Its name, such as `Hollow Cave`."""
    stages: tuple[str, str, str]
    """The scene of each stage in `KINDS`."""


def site(seed: int, q: int, r: int) -> Site | None:
    """The site at the hex `(q, r)` of the map `seed` makes, or None when the hex has no
    feature."""
    kind = hexmap.feature(seed, q, r)
    if kind is None:
        return None
    digest = hashlib.blake2b(f"site:{seed}:{q}:{r}".encode(), digest_size=1).digest()
    return Site(
        f"{ADJECTIVES[digest[0] % len(ADJECTIVES)]} {kind.title()}", STAGES[kind]
    )


def cleared(item: dict[str, Any] | None) -> bool:
    """Whether a stored hex item holds a site walked to its end; None is an unseen hex."""
    return item is not None and item["stage"] >= len(KINDS)


def dc(severity: int) -> int:
    return SEVERITY_DC[severity]


def hazard(level: int, severity: int) -> str:
    for highest, dice in HAZARD_DICE:
        if level <= highest:
            return dice[severity - 1]
    raise SiteError(f"no hazard damage for level {level}")
