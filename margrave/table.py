"""The table actions resolve on: the active expedition, its party, the discovered hexes,
the dice and the clock, and the functions that load, save and settle it."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from random import Random
from typing import Any

from margrave import campaigns, expedition, journal, loot, town
from margrave.characters import DEAD, Character
from margrave.expedition import Expedition
from margrave.hexmap import Hex
from margrave.repository import Repository
from margrave.text import TextPolicy

__all__ = ["Table", "bring_home", "contracts", "load", "save", "settle"]


def _unreported(action: str, error: Exception) -> None:
    pass


@dataclass(frozen=True)
class Table:
    """The state of an expedition while actions resolve on it. `load` reads one from a
    repository, `margrave.actions.call` returns the next, and `save` or `settle` writes
    it."""

    campaign: str
    """The campaign's name."""
    seed: int
    """The campaign's map seed."""
    rng: Random
    """Rolls every die."""
    now: float
    """The time, in seconds since the epoch."""
    expedition: Expedition
    """The expedition being played."""
    pcs: dict[str, Character]
    """The party's characters by handle, then its hirelings by their `hire:` keys."""
    hexes: dict[Hex, dict[str, Any]]
    """The campaign's discovered hexes."""
    actors: frozenset[str]
    """The handles whose turn it is, with their hirelings. Other characters cannot
    attack, cast, rest or explore."""
    policy: TextPolicy = TextPolicy()
    """The host's rules for a player's words."""
    touched: frozenset[Hex] = frozenset()
    """The hexes changed since the table was loaded, which `save` writes."""
    ending: bool = False
    """Set when the party is going home. A table that is `ending` resolves no action."""
    moved: bool = False
    """Set once the party has moved since the table was loaded."""
    death_saved: frozenset[str] = frozenset()
    """The handles that have rolled a death save since the table was loaded or the round
    last ended."""
    acted: dict[tuple[str, str], int] = field(default_factory=dict)
    """What each actor and foe has spent, as a count by (who, kind). Not stored."""
    hirelings_turn: bool = False
    """Set while the end of a round plays the hirelings. Not stored."""
    on_failure: Callable[[str, Exception], None] = _unreported
    """Told the action's name and the exception when an action raises unexpectedly. It
    must not raise."""


def load(
    repo: Repository,
    campaign: str,
    exp: Expedition,
    *,
    rng: Random,
    now: float,
    actors: Iterable[str] | None = None,
    policy: TextPolicy = TextPolicy(),
    on_failure: Callable[[str, Exception], None] = _unreported,
) -> Table:
    """The table for playing `exp`, with its party, hirelings and the campaign's hexes
    read from `repo`.

    `actors` is the whole party by default; their hirelings act with them. The other
    arguments are the fields of `Table` of the same names. Raises `LookupError` when there is no such campaign.
    """
    handles = frozenset(exp.party if actors is None else actors)
    return Table(
        campaign=campaign,
        seed=campaigns.seed(repo, campaign),
        rng=rng,
        now=now,
        expedition=exp,
        pcs=_party(repo, campaign, exp),
        hexes=repo.hexes(campaign),
        actors=handles | expedition.hirelings_of(exp, handles),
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


def settle(repo: Repository, table: Table, *, author: str = "GM") -> bool:
    """`save`, then `bring_home` with `author` when the turn ended the expedition;
    False, writing nothing, when `save` refuses."""
    if not save(repo, table):
        return False
    if table.ending:
        ended = expedition.with_sheets(table.expedition, table.pcs)
        bring_home(
            repo,
            table.campaign,
            ended,
            now=table.now,
            author=author,
            policy=table.policy,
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
        return replace(exp, done=False), expedition.returned(exp, pcs)
    assert exp.target is not None  # only reaching the target sets `done`
    paid = town.bounty(exp.target)
    exp = expedition.add_xp(exp, paid.xp)
    back = expedition.returned(exp, pcs)
    return exp, loot.share(back, paid.cp).pcs


def bring_home(
    repo: Repository,
    campaign: str,
    exp: Expedition,
    *,
    now: float,
    author: str = "GM",
    policy: TextPolicy = TextPolicy(),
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
    entry = journal.entry(author, expedition.summary(ended), ended.id, policy=policy)
    with repo.transaction():
        if not _write(repo, campaign, ended, back):
            return False
        repo.add_journal(campaign, now, entry)
    return True
