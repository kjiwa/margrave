"""What players and the clock do to a campaign's expeditions and their characters.

Each function reads what it needs from a repository and writes the result. One that
acts for a player takes their handle and reads their character from the repository.
One that returns False or None found the expedition changed under it, and wrote
nothing.
"""

from dataclasses import replace
from typing import NamedTuple

from margrave import campaigns, expedition, hexmap, rules, sites, table, town
from margrave.characters import DEAD, Character
from margrave.expedition import ACTIVE, DONE, Expedition
from margrave.repository import Repository
from margrave.text import TextPolicy

__all__ = [
    "Hired",
    "RosterError",
    "abandon",
    "dismiss",
    "hire",
    "join",
    "leave",
    "propose",
    "require_alive",
    "seat",
    "start",
    "upkeep",
]


class RosterError(ValueError):
    """A roster change cannot be made as asked."""


class Hired(NamedTuple):
    """The two characters a hire changes."""

    paid: Character
    """The hirer, with the wage taken."""
    hireling: Character
    """The new hireling."""


def require_alive(leader: Character) -> None:
    """Raises `RosterError` when `leader` is dead."""
    if leader.status == DEAD:
        raise RosterError(f"{leader.name} is dead")


def _character(repo: Repository, campaign: str, handle: str) -> Character:
    item = repo.pc(campaign, handle)
    if not item:
        raise RosterError(f"{handle} has no character")
    return Character.from_item(item)


def propose(
    repo: Repository,
    campaign: str,
    handle: str,
    goal: str,
    *,
    target: hexmap.Hex | None = None,
    policy: TextPolicy = TextPolicy(),
) -> Expedition:
    """Writes the expedition that the handle's character proposes, under the campaign's
    next id, and returns it. `target` is the hex of a contract's site.

    Raises `RosterError` when the handle has no character or it is dead, and
    `margrave.expedition.ExpeditionError` when the goal is refused or the handle is in
    an open expedition.
    """
    leader = _character(repo, campaign, handle)
    require_alive(leader)
    others = repo.expeditions(campaign).values()
    proposal = expedition.propose(
        "", handle, goal, others, target, leader.name, policy=policy
    )
    return campaigns.create_expedition(repo, campaign, proposal)


def join(repo: Repository, campaign: str, exp: Expedition, handle: str) -> bool:
    """Adds the handle's character to the proposed expedition `exp`.

    Raises `RosterError` when the handle has no character, and
    `margrave.expedition.ExpeditionError` when `exp` is not proposed, the handle is in
    it or another open expedition, or a hireling has the character's name or the handle.
    """
    name = _character(repo, campaign, handle).name
    others = [e for e in repo.expeditions(campaign).values() if e.id != exp.id]
    joined = expedition.join(exp, handle, others, name)
    return campaigns.save_expedition(repo, campaign, joined, {})


def leave(
    repo: Repository,
    campaign: str,
    exp: Expedition,
    handle: str,
    *,
    now: float,
    author: str = "GM",
    policy: TextPolicy = TextPolicy(),
) -> bool:
    """The handle's character leaves `exp`. After the start the character goes home with
    no xp, and the expedition ends when it was the only one in it; before, the wage of
    its hirelings is refunded.

    Raises `RosterError` when the handle has no character, and
    `margrave.expedition.ExpeditionError` when `exp` is done or the handle is not in it.
    """
    me = _character(repo, campaign, handle)
    if exp.status == ACTIVE:
        return _leave_active(repo, campaign, exp, handle, me, now, author, policy)
    return _withdraw(repo, campaign, exp, handle, me, now)


def _withdraw(
    repo: Repository,
    campaign: str,
    exp: Expedition,
    handle: str,
    me: Character | None,
    now: float,
) -> bool:
    """Leaves the proposed expedition, refunding the wage of its hirelings to `me`."""
    left = expedition.leave(exp, handle, now)
    hired = len(expedition.hired_by(exp, handle))
    refunded = {} if me is None else {handle: town.refund(me, hired)}
    return campaigns.save_expedition(repo, campaign, left, refunded)


def _leave_active(
    repo: Repository,
    campaign: str,
    exp: Expedition,
    handle: str,
    me: Character,
    now: float,
    author: str,
    policy: TextPolicy,
) -> bool:
    home = {handle: replace(rules.brought_home(me), expedition=None)}
    with repo.transaction():
        if exp.party == (handle,):
            mine = expedition.hirelings_of(exp, frozenset((handle,)))
            empty = replace(expedition.drop_hirelings(exp, mine), party=(), leader="")
            saved = campaigns.save_expedition(repo, campaign, empty, home)
            if saved:
                table.bring_home(
                    repo, campaign, empty, now=now, author=author, policy=policy
                )
        else:
            left = expedition.leave(exp, handle, now)
            saved = campaigns.save_expedition(repo, campaign, left, home)
    return saved


def start(
    repo: Repository,
    campaign: str,
    exp: Expedition,
    *,
    now: float,
    policy: TextPolicy = TextPolicy(),
) -> Expedition | None:
    """Makes the proposed expedition active at `now`, its party away, and returns it;
    None when it can no longer be saved.

    Raises `RosterError` when its contract's site was cleared while it waited, and
    `margrave.expedition.ExpeditionError` when it is not proposed or a member has no
    character, is not alive or is already away.
    """
    _require_uncleared_target(repo, policy, campaign, exp)
    pcs = {
        handle: Character.from_item(item)
        for handle, item in repo.campaign_pcs(campaign).items()
        if handle in exp.party
    }
    active, away = expedition.start(exp, pcs, now)
    return active if campaigns.save_expedition(repo, campaign, active, away) else None


def _require_uncleared_target(
    repo: Repository, policy: TextPolicy, campaign: str, exp: Expedition
) -> None:
    """Another expedition can clear a contract's site while it waits to start."""
    if exp.target is None or not sites.cleared(repo.hexes(campaign).get(exp.target)):
        return
    site = sites.site(campaigns.seed(repo, campaign), *exp.target)
    assert site is not None  # only a site can be cleared
    raise RosterError(
        f'the {site.name} is already cleared; "{policy.command("expedition", "leave")}", '
        f'then "{policy.command("board")}"'
    )


def hire(
    repo: Repository,
    campaign: str,
    exp: Expedition,
    handle: str,
    name: str,
    class_: str,
) -> Hired | None:
    """The handle's character hires a Human hireling of its level, called `name` and of
    `class_`, into the proposed expedition for `margrave.town.HIRELING_CP`. None when
    the expedition changed first.

    Raises `RosterError` when the handle has no character, `margrave.town.TownError`
    when it is away, dead or cannot pay, `margrave.characters.CharacterError` when the
    hireling cannot be built and `margrave.expedition.ExpeditionError` when the
    expedition is not proposed, the hirer has hired the most it may or the name is
    taken.
    """
    found = _character(repo, campaign, handle)
    paid, hireling = town.hire(found, handle, name, class_)
    hired = expedition.hire(exp, hireling, _names_in_use(repo, campaign, exp))
    if not campaigns.save_expedition(repo, campaign, hired, {handle: paid}):
        return None
    return Hired(paid, hireling)


def dismiss(
    repo: Repository, campaign: str, exp: Expedition, handle: str, name: str
) -> Character | None:
    """Dismisses the hireling `name` of the handle's character from the proposed
    expedition and returns the character with its wage refunded; None when the
    expedition changed first.

    Raises `RosterError` when the handle has no character, and
    `margrave.expedition.ExpeditionError` when the expedition is not proposed or the
    character has no such hireling.
    """
    found = _character(repo, campaign, handle)
    dismissed = expedition.dismiss(exp, handle, name)
    paid = town.refund(found, 1)
    saved = campaigns.save_expedition(repo, campaign, dismissed, {handle: paid})
    return paid if saved else None


def _names_in_use(repo: Repository, campaign: str, exp: Expedition) -> set[str]:
    """Every name and handle that picks out a member of the expedition."""
    names = {repo.pc(campaign, h)["name"] for h in exp.party}
    hired = {item["name"] for item in exp.hirelings.values()}
    return set(exp.party) | names | hired


def seat(
    repo: Repository,
    campaign: str,
    handle: str,
    character: Character,
    *,
    policy: TextPolicy = TextPolicy(),
) -> bool:
    """Stores `character` as the handle's; a dead one is replaced. False when a living
    character is there.

    Raises `RosterError` when the dead character is still in an open expedition.
    """
    with repo.transaction():
        item = repo.pc(campaign, handle)
        if not item:
            return repo.create_pc(campaign, handle, character.item())
        old = Character.from_item(item)
        if old.status != DEAD:
            return False
        open_one = campaigns.open_expedition(repo, campaign, handle)
        if open_one is not None:
            raise RosterError(
                f"{old.name} is dead and still in expedition {open_one.id}; "
                f'"{policy.command("expedition", "leave")}" first'
            )
        repo.put_pc(campaign, handle, character.item())
    return True


def pause(repo: Repository, campaign: str, exp: Expedition) -> Expedition:
    """The expedition paused and saved; one that is not active or already paused as is."""
    paused = expedition.pause(exp)
    if paused != exp and campaigns.save_expedition(repo, campaign, paused, {}):
        return paused
    return exp


def upkeep(
    repo: Repository,
    campaign: str,
    *,
    now: float,
    closed: bool = False,
    author: str = "GM",
    policy: TextPolicy = TextPolicy(),
) -> list[Expedition]:
    """Pauses the active expeditions while the host has `closed` the table, and brings
    home the ones idle past the campaign's limit; returns those it brought home. An
    expedition is idle from its last turn, or its start, and a paused one is never
    brought home."""
    limit = expedition.idle_limit(repo.campaign(campaign))
    timed_out = []
    for exp in repo.expeditions(campaign).values():
        if closed:
            exp = pause(repo, campaign, exp)
        if expedition.timed_out(exp, now, limit) and table.bring_home(
            repo, campaign, exp, now=now, author=author, policy=policy
        ):
            timed_out.append(exp)
    return timed_out


def abandon(
    repo: Repository,
    campaign: str,
    handle: str,
    *,
    now: float,
    author: str = "GM",
    policy: TextPolicy = TextPolicy(),
) -> list[Expedition]:
    """Ends the expeditions that the handle is alone in: an active one comes home, and a
    proposed one closes with the wage of its hirelings refunded. Returns those it ended.
    """
    ended = []
    for exp in repo.expeditions(campaign).values():
        if exp.status == DONE or exp.party != (handle,):
            continue
        if exp.status == ACTIVE:
            done = table.bring_home(
                repo, campaign, exp, now=now, author=author, policy=policy
            )
        else:
            item = repo.pc(campaign, handle)
            me = Character.from_item(item) if item else None
            done = _withdraw(repo, campaign, exp, handle, me, now)
        if done:
            ended.append(exp)
    return ended
