"""The table a GM turn plays on: the active expedition, its party, the hexes and the dice."""

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import cache
from random import Random
from typing import Any

from margrave import campaigns, expedition, journal, loot, town
from margrave.characters import DEAD, Character
from margrave.expedition import Expedition
from margrave.hexmap import Hex
from margrave.repository import Repository
from margrave.srd import SRD_DIR, Srd
from margrave.text import TextPolicy

__all__ = ["Table", "bring_home", "load", "save", "settle"]


def _unreported(action: str, error: Exception) -> None:
    pass


@cache
def srd() -> Srd:
    return Srd.load(SRD_DIR)


@dataclass(frozen=True)
class Table:
    """One GM turn's state. `pcs` holds the players and then the hirelings, `actors`
    the handles whose lines are being answered and their hirelings, `touched` the hexes
    to write back, `ending` set when the party should go home, `policy` the host's rules
    for a player's words, `on_failure` told of an action that raised (it must not raise). `acted` tallies what each actor and foe has spent this turn and
    `hirelings_turn` is set while the round's end plays them; neither is stored."""

    campaign: str
    seed: int
    rng: Random
    now: float
    expedition: Expedition
    pcs: dict[str, Character]
    hexes: dict[Hex, dict[str, Any]]
    actors: frozenset[str]
    policy: TextPolicy
    touched: frozenset[Hex] = frozenset()
    ending: bool = False
    moved: bool = False
    death_saved: frozenset[str] = frozenset()
    acted: dict[tuple[str, str], int] = field(default_factory=dict)
    hirelings_turn: bool = False
    on_failure: Callable[[str, Exception], None] = _unreported


def load(
    repo: Repository,
    campaign: str,
    exp: Expedition,
    rng: Random,
    now: float,
    actors: frozenset[str],
    *,
    policy: TextPolicy,
    on_failure: Callable[[str, Exception], None] = _unreported,
) -> Table:
    """The table for a turn of `exp`, with its party, hirelings and the campaign's hexes
    read from `repo`.

    `rng` rolls the dice, `now` is in seconds since the epoch and `actors` are the
    handles whose lines the turn answers; their hirelings act with them. `on_failure`
    is called with the action's name and the exception when an action raises
    unexpectedly. Raises `LookupError` when there is no such campaign.
    """
    return Table(
        campaign=campaign,
        seed=campaigns.seed(repo, campaign),
        rng=rng,
        now=now,
        expedition=exp,
        pcs=_party(repo, campaign, exp),
        hexes=repo.hexes(campaign),
        actors=actors | expedition.hirelings_of(exp, actors),
        policy=policy,
        on_failure=on_failure,
    )


def _party(repo: Repository, campaign: str, exp: Expedition) -> dict[str, Character]:
    players = {
        handle: item
        for handle, item in repo.campaign_pcs(campaign).items()
        if handle in exp.party
    }
    return {
        key: Character.from_item(item)
        for key, item in {**players, **exp.hirelings}.items()
    }


def _write(
    repo: Repository, campaign: str, exp: Expedition, pcs: dict[str, Character]
) -> bool:
    """Saves the players as PCs and the hirelings inside the expedition."""
    exp = expedition.with_sheets(exp, pcs)
    players = {h: c for h, c in pcs.items() if h not in exp.hirelings}
    return campaigns.save_expedition(repo, campaign, exp, players)


def save(repo: Repository, table: Table) -> bool:
    """Writes the expedition, its party and the touched hexes together; False, writing
    nothing, when the expedition can no longer be saved."""
    with repo.transaction():
        if not _write(repo, table.campaign, table.expedition, table.pcs):
            return False
        for q, r in table.touched:
            repo.put_hex(table.campaign, q, r, table.hexes[(q, r)])
    return True


def stamp(table: Table) -> Table:
    """The table with its expedition marked as having had a party turn now, unpaused."""
    return replace(
        table,
        expedition=replace(table.expedition, last_turn=table.now, paused=False),
    )


def settle(repo: Repository, table: Table, author: str) -> bool:
    """`save`, then `bring_home` with `author` when the turn ended the expedition;
    False, writing nothing, when `save` refuses."""
    if not save(repo, table):
        return False
    if table.ending:
        ended = expedition.with_sheets(table.expedition, table.pcs)
        bring_home(
            repo, table.campaign, ended, table.now, author=author, policy=table.policy
        )
    return True


def contracts(repo: Repository, campaign: str) -> list[town.Contract]:
    """The contracts on the board: sites not cleared and not an open expedition's target."""
    return town.board(
        campaigns.seed(repo, campaign),
        repo.hexes(campaign),
        campaigns.open_targets(repo, campaign),
    )


def _returned(
    exp: Expedition, pcs: dict[str, Character]
) -> tuple[Expedition, dict[str, Character]]:
    """The finished expedition and its party home. A contract is completed, and its bounty
    paid, only when a player comes home alive."""
    survived = any(c.status != DEAD and c.hirer is None for c in pcs.values())
    if not (exp.done and survived):
        return replace(exp, done=False), expedition.returned(srd(), exp, pcs)
    assert exp.target is not None  # only reaching the target sets `done`
    paid = town.bounty(srd(), exp.target)
    exp = expedition.add_xp(exp, paid.xp)
    back = expedition.returned(srd(), exp, pcs)
    return exp, loot.share(back, paid.cp).pcs


def bring_home(
    repo: Repository,
    campaign: str,
    exp: Expedition,
    now: float,
    author: str = "GM",
    *,
    policy: TextPolicy,
) -> bool:
    """Ends the active expedition at `now`: the party, as stored in `repo`, returns to
    town with its share of the xp, and of the bounty when its contract is done, and the
    journal gets a summary written by code under `author`.

    Returns False, writing nothing, when `margrave.campaigns.save_expedition` refuses the
    ended expedition, so a second call for the same expedition pays nothing. Raises
    `ExpeditionError` when `exp` is not active.
    """
    ended = expedition.end(exp, now)
    ended, back = _returned(ended, _party(repo, campaign, ended))
    entry = journal.entry(
        author, expedition.summary(srd(), ended), ended.id, policy=policy
    )
    with repo.transaction():
        if not _write(repo, campaign, ended, back):
            return False
        repo.add_journal(campaign, now, entry)
    return True
