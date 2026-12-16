"""A repository in memory: campaigns that live as long as the object."""

from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from typing import Any

from margrave.expedition import Expedition
from margrave.hexmap import Hex
from margrave.repository import Repository

__all__ = ["MemoryRepository"]


class MemoryRepository(Repository):
    """A `margrave.repository.Repository` held in memory. Items go in and out as copies,
    as they would through a database. A write to a campaign it does not hold raises
    `LookupError`."""

    def __init__(self) -> None:
        self._campaigns: dict[str, dict[str, Any]] = {}
        self._pcs: dict[str, dict[str, dict[str, Any]]] = {}
        self._expeditions: dict[str, dict[str, dict[str, Any]]] = {}
        self._hexes: dict[str, dict[Hex, dict[str, Any]]] = {}
        self._journal: dict[str, list[dict[str, Any]]] = {}
        self._depth = 0

    def create_campaign(
        self, name: str, seed: int, *, idle_s: int | None = None
    ) -> bool:
        """Adds a campaign with its map `seed`, and `idle_s`, the seconds an expedition
        may go without a turn, when given; False, writing nothing, when `name` is
        taken."""
        if name in self._campaigns:
            return False
        item: dict[str, Any] = {"seed": seed}
        if idle_s is not None:
            item["idle_s"] = idle_s
        self._campaigns[name] = item
        self._pcs[name] = {}
        self._expeditions[name] = {}
        self._hexes[name] = {}
        self._journal[name] = []
        return True

    def _held(self, campaign: str) -> None:
        if campaign not in self._campaigns:
            raise LookupError(f"no campaign {campaign!r}")

    @contextmanager
    def transaction(self) -> Iterator[None]:
        if self._depth:
            yield
            return
        before = deepcopy(self._state())
        self._depth = 1
        try:
            yield
        except BaseException:
            self._restore(before)
            raise
        finally:
            self._depth = 0

    def _state(self) -> tuple[dict[Any, Any], ...]:
        return (
            self._campaigns,
            self._pcs,
            self._expeditions,
            self._hexes,
            self._journal,
        )

    def _restore(self, state: tuple[dict[Any, Any], ...]) -> None:
        for held, saved in zip(self._state(), state, strict=True):
            held.clear()
            held.update(saved)

    def campaign(self, name: str) -> dict[str, Any]:
        return deepcopy(self._campaigns.get(name, {}))

    def campaign_pcs(self, campaign: str) -> dict[str, dict[str, Any]]:
        return deepcopy(self._pcs.get(campaign, {}))

    def pc(self, campaign: str, handle: str) -> dict[str, Any]:
        return deepcopy(self._pcs.get(campaign, {}).get(handle, {}))

    def create_pc(self, campaign: str, handle: str, item: dict[str, Any]) -> bool:
        self._held(campaign)
        if handle in self._pcs[campaign]:
            return False
        self._pcs[campaign][handle] = deepcopy(item)
        return True

    def put_pc(self, campaign: str, handle: str, item: dict[str, Any]) -> None:
        self._held(campaign)
        self._pcs[campaign][handle] = deepcopy(item)

    def expeditions(self, campaign: str) -> dict[str, Expedition]:
        return {
            id_: Expedition.from_item(deepcopy(item))
            for id_, item in sorted(self._expeditions.get(campaign, {}).items())
        }

    def put_expedition(self, campaign: str, exp: Expedition) -> None:
        self._held(campaign)
        self._expeditions[campaign][exp.id] = deepcopy(exp.item())

    def hexes(self, campaign: str) -> dict[Hex, dict[str, Any]]:
        return deepcopy(self._hexes.get(campaign, {}))

    def put_hex(self, campaign: str, q: int, r: int, item: dict[str, Any]) -> None:
        self._held(campaign)
        self._hexes[campaign][(q, r)] = deepcopy(item)

    def journal(self, campaign: str, limit: int) -> list[dict[str, Any]]:
        newest = sorted(self._journal.get(campaign, []), key=lambda item: item["at"])
        return deepcopy(newest[::-1][:limit])

    def add_journal(self, campaign: str, now: float, entry: dict[str, Any]) -> None:
        self._held(campaign)
        self._journal[campaign].append({**deepcopy(entry), "at": now})
