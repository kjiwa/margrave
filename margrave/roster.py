"""What players and the clock do to a campaign's expeditions and their characters.

Each operation reads and writes a repository. One that returns False or None found the
expedition changed under it, and wrote nothing.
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
    pass


class Hired(NamedTuple):
    paid: Character
    hireling: Character


def require_alive(leader: Character) -> None:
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
    """Writes the expedition that the handle's character proposes."""
    leader = _character(repo, campaign, handle)
    require_alive(leader)
    others = repo.expeditions(campaign).values()
    proposal = expedition.propose(
        "", handle, goal, others, target, leader.name, policy=policy
    )
    return campaigns.create_expedition(repo, campaign, proposal)


def join(repo: Repository, campaign: str, exp: Expedition, handle: str) -> bool:
    """Adds the handle's character to the proposed expedition."""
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
    """The handle's character leaves. After the start the character goes home with no
    xp, and the expedition ends when it was the only one in it; before, the wage of
    its hirelings is refunded."""
    me = _character(repo, campaign, handle)
    if exp.status == ACTIVE:
        return _leave_active(repo, campaign, exp, handle, me, now, author, policy)
    left = expedition.leave(exp, handle, now)
    refunded = town.refund(me, len(expedition.hired_by(exp, handle)))
    return campaigns.save_expedition(repo, campaign, left, {handle: refunded})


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
    """The expedition active, with its party away; None when it can no longer be saved."""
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
    """The handle's character hires a hireling into the proposed expedition."""
    found = _character(repo, campaign, handle)
    paid, hireling = town.hire(found, handle, name, class_)
    hired = expedition.hire(exp, hireling, _names_in_use(repo, campaign, exp))
    if not campaigns.save_expedition(repo, campaign, hired, {handle: paid}):
        return None
    return Hired(paid, hireling)


def dismiss(
    repo: Repository, campaign: str, exp: Expedition, handle: str, name: str
) -> Character | None:
    """The handle's character after the wage of the dismissed hireling is refunded;
    None when the expedition changed first."""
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
    """Stores the new character; a dead one is replaced unless it is still in an open
    expedition. False when a living character is there."""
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
    """Pauses the active expeditions while the table is `closed` and brings home the
    ones idle past the campaign's limit; those it brought home."""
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
    """Ends the unfinished expeditions the handle is alone in, bringing home the active
    ones; those it ended."""
    ended = []
    for exp in repo.expeditions(campaign).values():
        if exp.status != DONE and exp.party == (handle,):
            if exp.status != ACTIVE or table.bring_home(
                repo, campaign, exp, now=now, author=author, policy=policy
            ):
                ended.append(exp)
    return ended
