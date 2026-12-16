"""The campaign hex map: axial coordinates, town at 0,0, terrain and features hashed from the seed."""

import hashlib
import re
from collections.abc import Mapping
from math import sqrt
from typing import Any

__all__ = [
    "DIRECTIONS",
    "FEATURES",
    "TERRAIN",
    "TERRAIN_NAMES",
    "TOWN_HEX",
    "Hex",
    "HexError",
    "bearing",
    "direction",
    "distance",
    "explored",
    "hex_item",
    "neighbours",
    "summary",
    "way_home",
]

TERRAIN = "PFHMSW"
TERRAIN_NAMES = {
    "P": "plains",
    "F": "forest",
    "H": "hills",
    "M": "mountains",
    "S": "swamp",
    "W": "wastes",
}
FEATURES = ("ruins", "cave", "shrine", "tower", "lair")
FEATURE_ONE_IN = 6
DIRECTIONS = {
    "e": (1, 0),
    "ne": (1, -1),
    "nw": (0, -1),
    "w": (-1, 0),
    "sw": (-1, 1),
    "se": (0, 1),
}
HEADINGS = {
    "e": "e",
    "east": "e",
    "ne": "ne",
    "northeast": "ne",
    "nw": "nw",
    "northwest": "nw",
    "w": "w",
    "west": "w",
    "sw": "sw",
    "southwest": "sw",
    "se": "se",
    "southeast": "se",
}
Hex = tuple[int, int]
TOWN_HEX: Hex = (0, 0)
RING_TIERS = ((2, 1), (4, 2))
DEEP_TIER = 3


class HexError(ValueError):
    """A hex question the map cannot answer."""


def distance(a: Hex, b: Hex = TOWN_HEX) -> int:
    """The steps between two hexes; from the town, the ring a hex lies in."""
    dq, dr = a[0] - b[0], a[1] - b[1]
    steps: int = (abs(dq) + abs(dq + dr) + abs(dr)) // 2
    return steps


def max_cr(ring: int) -> int:
    """The highest monster CR in a ring; the SRD slice's monsters stop at CR 3."""
    if ring < 1:
        raise HexError("the town has no danger tier")
    for last_ring, cr in RING_TIERS:
        if ring <= last_ring:
            return cr
    return DEEP_TIER


def heading(word: str) -> str | None:
    """The hex direction a compass word names, or None; due north and south name none."""
    return HEADINGS.get(re.sub(r"[\s-]+", "", word.lower()))


def neighbours(q: int, r: int) -> dict[str, Hex]:
    """The six hexes around `(q, r)`, by the names in `DIRECTIONS`."""
    return {name: (q + dq, r + dr) for name, (dq, dr) in DIRECTIONS.items()}


def _plane(q: int, r: int) -> tuple[float, float]:
    return sqrt(3) * (q + r / 2), 1.5 * r


def direction(origin: Hex, target: Hex) -> str:
    """The compass name of the hex direction closest to the line from origin to target."""
    x, y = _plane(target[0] - origin[0], target[1] - origin[1])

    def alignment(name: str) -> float:
        dx, dy = _plane(*DIRECTIONS[name])
        return dx * x + dy * y

    return max(DIRECTIONS, key=alignment)


def bearing(target: Hex, origin: Hex = TOWN_HEX) -> str:
    """How far and which way `target` lies from `origin`."""
    n = distance(target, origin)
    if n == 0:
        return "here"
    return f"{n} {'hex' if n == 1 else 'hexes'} {direction(origin, target)}"


def way_home(here: Hex) -> str:
    """Where town lies from `here`, a hex other than the town."""
    return f"town {bearing(TOWN_HEX, here)}"


def _digest(seed: int, q: int, r: int) -> bytes:
    return hashlib.blake2b(f"{seed}:{q}:{r}".encode(), digest_size=4).digest()


def terrain(seed: int, q: int, r: int) -> str:
    return TERRAIN[_digest(seed, q, r)[0] % len(TERRAIN)]


def feature(seed: int, q: int, r: int) -> str | None:
    if (q, r) == TOWN_HEX:
        return None
    digest = _digest(seed, q, r)
    if digest[1] % FEATURE_ONE_IN:
        return None
    return FEATURES[digest[2] % len(FEATURES)]


def _neighbour_label(discovered: Mapping[Hex, dict[str, Any]], coord: Hex) -> str:
    if coord == TOWN_HEX:
        return "town"
    if coord in discovered:
        return TERRAIN_NAMES[discovered[coord]["terrain"]]
    return "-"


def explored(count: int) -> str:
    """`count` hexes explored as a phrase, such as `1 hex explored`."""
    return f"{count} {'hex' if count == 1 else 'hexes'} explored"


def summary(
    discovered: Mapping[Hex, dict[str, Any]], here: Hex | None, town_name: str = "town"
) -> list[str]:
    """Two lines on the map around `here`, or around the town when `here` is None: where
    the party stands and what lies in each direction. `town_name` is what the town is
    called."""
    tally = explored(len(discovered))
    if here is None or here == TOWN_HEX:
        pos = TOWN_HEX
        head = f"At {town_name} (0,0), ring 0. {tally}."
    else:
        pos = here
        q, r = here
        info = discovered.get(here)
        place = TERRAIN_NAMES[info["terrain"]] if info else "unexplored"
        if info and info.get("feature"):
            place = f"{place} ({info['feature']})"
        head = f"Party at {q},{r}: {place}, ring {distance(here)}; {way_home(here)}. {tally}."
    around = ", ".join(
        f"{heading} {_neighbour_label(discovered, coord)}"
        for heading, coord in neighbours(*pos).items()
    )
    return [head, f"Around: {around} (- unexplored)"]


def hex_item(seed: int, q: int, r: int, date: str, expedition: str) -> dict[str, Any]:
    """The item of the hex `(q, r)` as a repository stores it: its terrain and feature
    from `seed`, the `date` it was found (`YYYY-MM-DD`) and the id of the `expedition`
    that found it, with no notes and its site at stage 0."""
    return {
        "q": q,
        "r": r,
        "terrain": terrain(seed, q, r),
        "feature": feature(seed, q, r),
        "date": date,
        "expedition": expedition,
        "notes": [],
        "stage": 0,
    }
