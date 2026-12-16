"""Builders for testing code that plays a table: a scripted random source, a character, a
table, a campaign with a party away and a hireling."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from random import Random
from typing import Any, TypeVar

from margrave import campaigns, characters, expedition, town
from margrave.characters import Character
from margrave.hexmap import Hex
from margrave.repository import Repository
from margrave.table import Table

__all__ = [
    "NOW",
    "ScriptedRng",
    "character",
    "hired",
    "party_away",
    "table_with",
]

NOW = 1_800_000_000.0
"""The time of the table `table_with` builds, in seconds since the epoch."""
DICE = (4, 6, 8, 10, 12, 20, 100)
_T = TypeVar("_T")


class ScriptedRng(Random):
    """A random source that rolls the `values` given, in order, and checks each against
    the die it is asked for. Every die is allowed unless `sides` lists the ones that
    are. `choice` picks the first option. A value that is not a legal roll, a die not
    allowed or a script that has run out raises `AssertionError`; `bounds` holds the
    `(low, high)` of every roll made.
    """

    def __init__(self, *values: int, sides: Iterable[int] | None = None) -> None:
        super().__init__(0)
        self.values = list(values)
        self.sides = tuple(sides or DICE)
        self.bounds: list[tuple[int, int]] = []

    def randint(self, a: int, b: int) -> int:
        if a != 1 or b not in self.sides:
            raise AssertionError(f"no die from {a} to {b}; the dice are {self.sides}")
        if not self.values:
            raise AssertionError("the script of rolls has run out")
        value = self.values.pop(0)
        if not a <= value <= b:
            raise AssertionError(f"{value} is not a roll of a d{b}")
        self.bounds.append((a, b))
        return value

    def choice(self, seq: Sequence[_T]) -> _T:  # type: ignore[override]
        return seq[0]


def character(class_: str = "Fighter", name: str = "ada", **changes: Any) -> Character:
    """A level 1 human of `class_` called `name`, with `changes` applied to the sheet."""
    return replace(characters.build(name, "Human", class_), **changes)


def table_with(
    rng: Random | None = None,
    pcs: Mapping[str, Character] | None = None,
    actors: Iterable[str] | None = None,
    foes: Iterable[dict[str, Any]] = (),
    here: Hex = (0, 0),
    **changes: Any,
) -> Table:
    """A table at `NOW` on an active expedition, with `foes` standing at `here`.

    `pcs` maps handles to characters and defaults to `ada` and `bob`, human fighters;
    keys starting with `hire:` are hirelings, and the first player leads. `actors` are
    the handles whose turn it is, by default the leader. `rng` defaults to a
    `ScriptedRng` with no rolls and `changes` are fields of the expedition to replace.
    An action that raises fails the test: the table's `on_failure` raises the error.
    """
    party = dict(pcs or {"ada": character(), "bob": character(name="bob")})
    leader, *others = (h for h in party if not h.startswith(expedition.HIRE_PREFIX))
    exp = expedition.propose("0001", leader, "find the tower", [])
    for handle in others:
        exp = expedition.join(exp, handle, [])
    exp = replace(exp, status=expedition.ACTIVE, started=NOW, hex=here)
    exp = replace(exp, foes=tuple(foes), **changes)
    return Table(
        campaign="west",
        seed=7,
        rng=rng or ScriptedRng(),
        now=NOW,
        expedition=exp,
        pcs=party,
        hexes={},
        actors=frozenset((leader,) if actors is None else actors),
        on_failure=_raise,
    )


def _raise(action: str, error: Exception) -> None:
    raise error


def party_away(
    repo: Repository,
    campaign: str,
    started: float,
    party: Sequence[str] = ("ada", "bob"),
    classes: Mapping[str, str] | None = None,
    xp: int = 300,
) -> expedition.Expedition:
    """Stores an active expedition of the party that began at `started`, and returns it.

    Each member is a human fighter named for its handle, unless `classes` gives the
    handle's class. The campaign must exist in `repo`; the expedition holds `xp`.
    """
    classes = classes or {}
    pcs = {h: character(classes.get(h, "Fighter"), h) for h in party}
    for handle, sheet in pcs.items():
        repo.create_pc(campaign, handle, sheet.item())
    exp = expedition.propose("", party[0], "find the tower", [])
    for handle in party[1:]:
        exp = expedition.join(exp, handle, [])
    exp = campaigns.create_expedition(repo, campaign, exp)
    exp, pcs = expedition.start(exp, pcs, started)
    exp = replace(exp, xp=xp)
    _save(repo, campaign, exp, pcs)
    return exp


def hired(
    repo: Repository,
    campaign: str,
    exp: expedition.Expedition,
    name: str = "Bram",
    hirer: str = "ada",
    key: str = "hire:1",
    class_: str = "Fighter",
    **changes: Any,
) -> expedition.Expedition:
    """Stores the expedition with a hireling under `key`, and returns it.

    The hireling is a human of `class_` called `name`, hired by the handle `hirer`,
    with `changes` applied to its sheet.
    """
    employer = character(name=hirer, money=town.HIRELING_CP)
    sheet = replace(town.hire(employer, hirer, name, class_)[1], **changes)
    exp = replace(exp, hirelings={**exp.hirelings, key: sheet.item()})
    _save(repo, campaign, exp, {})
    return exp


def _save(
    repo: Repository,
    campaign: str,
    exp: expedition.Expedition,
    pcs: Mapping[str, Character],
) -> None:
    if not campaigns.save_expedition(repo, campaign, exp, pcs):
        raise ValueError(f"expedition {exp.id} cannot be saved in {campaign!r}")
