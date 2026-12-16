"""The record of an expedition: a party's proposal, start, log and return. A host changes
one through `margrave.roster`."""

from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field, replace
from typing import Any

from margrave import characters, rules, town
from margrave.characters import ALIVE, Character
from margrave.hexmap import Hex
from margrave.srd import bundled
from margrave.text import TextPolicy, printable

__all__ = [
    "ACTIVE",
    "DONE",
    "GOAL_MAX",
    "MAX_HIRELINGS",
    "PROPOSED",
    "Expedition",
    "ExpeditionError",
    "hired",
    "hired_by",
    "hirelings_of",
    "idle_limit",
    "idle_since",
    "idle_text",
    "outcome",
    "summary",
    "with_sheets",
]

PROPOSED = "proposed"
ACTIVE = "active"
DONE = "done"
DEFAULT_IDLE_S = 3 * 3600
LOG_MAX = 60
GOAL_MAX = 100
"""The most characters an expedition's goal may hold."""
MAX_HIRELINGS = 2
HIRE_PREFIX = "hire:"
TUPLE_FIELDS = ("party", "hex", "log", "foes", "spent", "target", "camped")


class ExpeditionError(ValueError):
    """An expedition cannot change as asked."""


@dataclass(frozen=True)
class Expedition:
    """One expedition of a campaign, immutable. Times are seconds since the epoch."""

    id: str
    """Four digits, numbered in order within the campaign; empty before it is stored."""
    leader: str
    """The handle of the party's leader: whoever proposed it, until they leave."""
    party: tuple[str, ...]
    """The handles of its players."""
    goal: str
    """What the party set out to do: 1 to 100 printable ASCII characters."""
    status: str = PROPOSED
    """One of `PROPOSED`, `ACTIVE` and `DONE`."""
    hex: Hex = (0, 0)
    """Where the party stands; `(0, 0)` is the town."""
    started: float | None = None
    """When it became active."""
    ended: float | None = None
    """When it became done."""
    log: tuple[str, ...] = ()
    """The public lines of the actions resolved, the last 60 and the newest last."""
    xp: int = 0
    """The xp earned, split by shares among the living when the party comes home."""
    foes: tuple[dict[str, Any], ...] = ()
    """The foes standing at the party's hex, each with an `id`, a `name`, `hp` and
    `hp_max`."""
    loots: int = 0
    """The searches left of what defeated foes dropped; the last foe of a fight earns
    one."""
    spent: tuple[str, ...] = ()
    """What the party has used up at this hex: a short rest for each player, a rolled
    encounter, the guardians met and the marks of the current round. Cleared when the
    party moves."""
    target: Hex | None = None
    """The hex of the site the party's contract names, if it has one."""
    done: bool = False
    """Set when the site at `target` is cleared."""
    hirelings: dict[str, Any] = field(default_factory=dict)
    """The hirelings' character items by their `hire:` keys."""
    departed: dict[str, Any] = field(default_factory=dict)
    """The items of hirelings dismissed or gone with a leaving hirer, which keeps their
    keys from being reused."""
    camped: tuple[str, ...] = ()
    """The handles that have had a long rest on this expedition."""
    last_turn: float | None = None
    """When the party last had a turn."""
    paused: bool = False
    """Set while the host has closed the table; cleared by the party's next resolved
    action."""

    def item(self) -> dict[str, Any]:
        """The expedition as a JSON object, for a repository to store."""
        data = asdict(self)
        for key in TUPLE_FIELDS:
            if data[key] is not None:
                data[key] = list(data[key])
        return data

    @classmethod
    def from_item(cls, item: dict[str, Any]) -> "Expedition":
        """The expedition `item` holds."""
        data = dict(item)
        for key in TUPLE_FIELDS:
            if data.get(key) is not None:
                data[key] = tuple(data[key])
        return cls(**data)


def _require_free(
    handle: str, others: Iterable[Expedition], name: str | None = None
) -> None:
    for e in others:
        if e.status != DONE and handle in e.party:
            raise ExpeditionError(f"{name or handle} is already in expedition {e.id}")


def _require_status(exp: Expedition, status: str) -> None:
    if exp.status != status:
        raise ExpeditionError(f"expedition {exp.id} is not {status}")


def _require_member(exp: Expedition, handle: str) -> None:
    if handle not in exp.party:
        raise ExpeditionError(f"{handle} is not in expedition {exp.id}")


def propose(
    id_: str,
    leader: str,
    goal: str,
    others: Iterable[Expedition],
    target: Hex | None = None,
    name: str | None = None,
    *,
    policy: TextPolicy = TextPolicy(),
) -> Expedition:
    """A proposed expedition with `leader` as its whole party.

    `id_` may be empty: `margrave.campaigns.create_expedition` assigns one. `others`
    are the campaign's existing expeditions, `target` the hex of a contract, and `name`
    what an error calls the leader instead of the handle. Raises `ExpeditionError` when
    `goal` is empty, too long, not printable ASCII or names someone under `policy`, or
    when `leader` is in an open one of `others`.
    """
    goal = goal.strip()
    if not goal or len(goal) > GOAL_MAX or not printable(goal):
        raise ExpeditionError(f"a goal is 1 to {GOAL_MAX} printable ASCII characters")
    if policy.names_someone(goal):
        raise ExpeditionError("a goal cannot carry a personal identifier")
    _require_free(leader, others, name)
    return Expedition(id_, leader, (leader,), goal, target=target)


def _taken(name: str, taken: Iterable[str]) -> bool:
    return name.casefold() in {n.casefold() for n in taken}


def join(
    exp: Expedition, handle: str, others: Iterable[Expedition], name: str | None = None
) -> Expedition:
    """The proposed expedition with `handle` added to its party.

    `others` are the campaign's other expeditions and `name` is the character's name.
    Raises `ExpeditionError` when `exp` is not proposed, when `handle` is already in
    it or in an open one of `others`, or when a hireling has the name or the handle.
    """
    _require_status(exp, PROPOSED)
    _require_free(handle, (exp, *others), name)
    hired = {item["name"] for item in exp.hirelings.values()}
    for own in (name or handle, handle):
        if _taken(own, hired):
            raise ExpeditionError(f"the name {own} is taken in expedition {exp.id}")
    return replace(exp, party=exp.party + (handle,))


def leave(exp: Expedition, handle: str, now: float) -> Expedition:
    """The expedition without `handle` and its hirelings.

    The next member leads when the leader leaves, and the expedition is done at `now`
    when no one is left. Raises `ExpeditionError` when `exp` is done or `handle` is not
    in its party.
    """
    if exp.status == DONE:
        raise ExpeditionError(f"expedition {exp.id} is done")
    _require_member(exp, handle)
    exp = drop_hirelings(exp, hirelings_of(exp, frozenset((handle,))))
    party = tuple(h for h in exp.party if h != handle)
    if not party:
        return replace(exp, party=party, status=DONE, ended=now)
    leader = exp.leader if exp.leader != handle else party[0]
    return replace(exp, party=party, leader=leader)


def drop_hirelings(exp: Expedition, keys: frozenset[str]) -> Expedition:
    """The expedition with the hirelings moved to `departed`."""
    gone = {k: v for k, v in exp.hirelings.items() if k in keys}
    return replace(
        exp,
        hirelings={k: v for k, v in exp.hirelings.items() if k not in keys},
        departed={**exp.departed, **gone},
    )


def _number(key: str) -> int:
    return int(key.removeprefix(HIRE_PREFIX))


def hired_by(exp: Expedition, hirer: str) -> list[Character]:
    """The hirer's hirelings in the order hired."""
    return [
        Character.from_item(exp.hirelings[key])
        for key in sorted(exp.hirelings, key=_number)
        if exp.hirelings[key]["hirer"] == hirer
    ]


def hired(exp: Expedition) -> list[Character]:
    """Every hireling in party order, each hirer's in the order hired."""
    return [c for hirer in exp.party for c in hired_by(exp, hirer)]


def hirelings_of(exp: Expedition, hirers: frozenset[str]) -> frozenset[str]:
    """The keys of the hirelings that any of the handles `hirers` hired."""
    return frozenset(k for k, v in exp.hirelings.items() if v["hirer"] in hirers)


def with_sheets(exp: Expedition, pcs: Mapping[str, Character]) -> Expedition:
    """The expedition holding the hirelings' sheets as `pcs` has them."""
    sheets = {k: c.item() for k, c in pcs.items() if k.startswith(HIRE_PREFIX)}
    return replace(exp, hirelings={**exp.hirelings, **sheets})


def hire(exp: Expedition, sheet: Character, taken: set[str]) -> Expedition:
    """The proposed expedition with the hireling added; `taken` holds the names and
    handles in use."""
    _require_status(exp, PROPOSED)
    assert sheet.hirer is not None
    if len(hired_by(exp, sheet.hirer)) >= MAX_HIRELINGS:
        raise ExpeditionError(f"{sheet.hirer} can hire at most {MAX_HIRELINGS}")
    if _taken(sheet.name, taken):
        raise ExpeditionError(f"the name {sheet.name} is taken")
    number = max(map(_number, {**exp.departed, **exp.hirelings}), default=0) + 1
    hirelings = {**exp.hirelings, f"{HIRE_PREFIX}{number}": sheet.item()}
    return replace(exp, hirelings=hirelings)


def dismiss(exp: Expedition, hirer: str, name: str) -> Expedition:
    _require_status(exp, PROPOSED)
    for key, item in exp.hirelings.items():
        if item["hirer"] == hirer and item["name"].casefold() == name.casefold():
            return drop_hirelings(exp, frozenset((key,)))
    raise ExpeditionError(f"{hirer} has no hireling named {name}")


def _require_ready(handle: str, character: Character | None) -> None:
    if character is None:
        raise ExpeditionError(f"{handle} has no character")
    if character.status != ALIVE or character.expedition is not None:
        raise ExpeditionError(f"{handle} is not alive and in town")


def start(
    exp: Expedition, pcs: Mapping[str, Character], now: float
) -> tuple[Expedition, dict[str, Character]]:
    """The expedition made active at `now`, and its party's characters marked as away
    on it, keyed by handle.

    `pcs` maps handles to characters. Raises `ExpeditionError` when `exp` is not proposed
    or a member has no character, is not alive or is already away. Nothing is stored:
    `margrave.campaigns.save_expedition` writes both.
    """
    _require_status(exp, PROPOSED)
    for handle in exp.party:
        _require_ready(handle, pcs.get(handle))
    away = {h: replace(pcs[h], expedition=exp.id) for h in exp.party}
    return replace(exp, status=ACTIVE, started=now), away


def end(exp: Expedition, now: float) -> Expedition:
    _require_status(exp, ACTIVE)
    return replace(exp, status=DONE, ended=now)


def idle_since(exp: Expedition) -> float:
    """When an expedition that has started last saw a party turn, or started."""
    since = exp.last_turn or exp.started
    assert since is not None
    return since


def idle_limit(meta: Mapping[str, Any]) -> int:
    """The seconds an expedition may go without a turn: `idle_s` in the campaign's item
    `meta`, three hours when it has none."""
    seconds: int = meta.get("idle_s", DEFAULT_IDLE_S)
    return seconds


def idle_text(seconds: int) -> str:
    """A limit as a player reads it: whole hours as `3h`, otherwise whole minutes as
    `90m`."""
    hours, rest = divmod(seconds, 3600)
    return f"{seconds // 60}m" if rest else f"{hours}h"


def timed_out(exp: Expedition, now: float, idle_s: int) -> bool:
    return exp.status == ACTIVE and not exp.paused and now - idle_since(exp) >= idle_s


def pause(exp: Expedition) -> Expedition:
    """An active expedition marked paused; any other as it is."""
    return replace(exp, paused=True) if exp.status == ACTIVE else exp


def add_xp(exp: Expedition, amount: int) -> Expedition:
    return replace(exp, xp=exp.xp + amount)


def add_log(exp: Expedition, line: str) -> Expedition:
    return replace(exp, log=(exp.log + (line,))[-LOG_MAX:])


def returned(exp: Expedition, pcs: Mapping[str, Character]) -> dict[str, Character]:
    """The party back in town; the expedition's xp splits by shares among the living.
    A hireling's share is not paid out."""
    _require_status(exp, DONE)
    whole = sum(
        characters.shares(c) for c in pcs.values() if c.status != characters.DEAD
    )
    share = exp.xp * characters.PLAYER_SHARES // whole if whole else 0
    back = {}
    for handle, character in pcs.items():
        character = replace(rules.brought_home(character), expedition=None)
        if character.status != characters.DEAD and character.hirer is None:
            character = rules.gain_xp(bundled(), character, share)
        back[handle] = character
    return back


def outcome(exp: Expedition) -> str:
    """How the expedition went: the size of its party with hirelings, its log entries and
    xp, and the bounty when its contract is done."""
    size = len(exp.party) + len(exp.hirelings)
    text = f"{size} in the party, {len(exp.log)} log entries, {exp.xp} xp."
    if not exp.done:
        return text
    assert exp.target is not None  # only reaching the target sets `done`
    paid = town.bounty(exp.target)
    return f"{text} Contract completed: the bounty paid {paid.xp} xp and {paid.cp} cp."


def summary(exp: Expedition) -> str:
    """The journal line that ends an expedition: its id, goal and `outcome`."""
    return f"Expedition {exp.id}: {exp.goal}. {outcome(exp)}"
