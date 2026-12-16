"""The port through which a host stores campaigns: the reads and writes the game needs,
and no rule about them."""

from contextlib import AbstractContextManager
from typing import Any, Protocol

from margrave.expedition import Expedition
from margrave.hexmap import Hex

__all__ = ["Repository"]


class Repository(Protocol):
    """Storage for campaigns, implemented by the host. Items are JSON objects; a campaign
    is addressed by name and a character by its player's handle.

    How a campaign is created is the implementation's own business. The game needs its
    item to hold `seed`, the integer that fixes its map, and may read `idle_s`, the
    seconds an expedition may go without a turn.
    """

    def transaction(self) -> AbstractContextManager[None]:
        """Writes inside commit together, or none do when the block raises; a block
        inside another joins it."""
        ...

    def campaign(self, name: str) -> dict[str, Any]:
        """The campaign's item; empty when there is no such campaign."""
        ...

    def campaign_pcs(self, campaign: str) -> dict[str, dict[str, Any]]:
        """The campaign's PC items keyed by handle."""
        ...

    def pc(self, campaign: str, handle: str) -> dict[str, Any]:
        """The handle's PC item in the campaign; empty when it has none."""
        ...

    def create_pc(self, campaign: str, handle: str, item: dict[str, Any]) -> bool:
        """False, writing nothing, when the handle has a PC in the campaign."""
        ...

    def put_pc(self, campaign: str, handle: str, item: dict[str, Any]) -> None:
        """Writes the handle's PC item, replacing any it has."""
        ...

    def expeditions(self, campaign: str) -> dict[str, Expedition]:
        """The campaign's expeditions keyed by id."""
        ...

    def put_expedition(self, campaign: str, exp: Expedition) -> None:
        """Writes the expedition under its id, replacing any with that id."""
        ...

    def hexes(self, campaign: str) -> dict[Hex, dict[str, Any]]:
        """The discovered hexes keyed by (q, r)."""
        ...

    def put_hex(self, campaign: str, q: int, r: int, item: dict[str, Any]) -> None:
        """Writes the item of the hex at (q, r), replacing any it has."""
        ...

    def journal(self, campaign: str, limit: int) -> list[dict[str, Any]]:
        """Up to `limit` entries, the newest first, each with its `at` time."""
        ...

    def add_journal(self, campaign: str, now: float, entry: dict[str, Any]) -> None:
        """Adds `entry` to the campaign's journal with `now` as its `at` time."""
        ...
