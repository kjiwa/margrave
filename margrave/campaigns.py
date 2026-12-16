"""The rules every repository shares for a campaign's expeditions: who may be in which."""

from collections.abc import Mapping
from dataclasses import replace

from margrave.characters import Character
from margrave.expedition import ACTIVE, DONE, Expedition
from margrave.hexmap import Hex
from margrave.repository import Repository

__all__ = ["create_expedition", "open_expedition", "save_expedition", "seed"]


def seed(repo: Repository, campaign: str) -> int:
    """The campaign's map seed. Raises `LookupError` when there is no such campaign."""
    item = repo.campaign(campaign)
    if not item:
        raise LookupError(f"no campaign {campaign!r}")
    seed: int = item["seed"]
    return seed


def open_targets(repo: Repository, campaign: str) -> set[Hex]:
    """The target hexes of the proposed and active expeditions."""
    return {
        e.target
        for e in repo.expeditions(campaign).values()
        if e.status != DONE and e.target is not None
    }


def open_expedition(repo: Repository, campaign: str, handle: str) -> Expedition | None:
    """The proposed or active expedition in `campaign` whose party holds `handle`, or
    None."""
    return next(
        (
            e
            for e in repo.expeditions(campaign).values()
            if e.status != DONE and handle in e.party
        ),
        None,
    )


def create_expedition(repo: Repository, campaign: str, exp: Expedition) -> Expedition:
    """Writes the expedition under the campaign's next id and returns it with that id."""
    with repo.transaction():
        ids = repo.expeditions(campaign)
        numbered = replace(exp, id=f"{max(map(int, ids), default=0) + 1:04d}")
        repo.put_expedition(campaign, numbered)
    return numbered


def save_expedition(
    repo: Repository, campaign: str, exp: Expedition, pcs: Mapping[str, Character]
) -> bool:
    """Writes the expedition and its PCs together; False, writing nothing, when the
    stored expedition is done, or when it would be a second active expedition or seat
    a handle in two open ones."""
    with repo.transaction():
        stored = repo.expeditions(campaign)
        kept = stored.pop(exp.id, None)
        if kept is not None and kept.status == DONE:
            return False
        others = stored.values()
        if exp.status == ACTIVE and any(e.status == ACTIVE for e in others):
            return False
        if exp.status != DONE and any(
            e.status != DONE and set(e.party) & set(exp.party) for e in others
        ):
            return False
        repo.put_expedition(campaign, exp)
        for handle, character in pcs.items():
            repo.put_pc(campaign, handle, character.item())
    return True
