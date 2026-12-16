"""Turns in a fight: a player's action, then the round it closes.

A round ends once every living player has had a turn, or when one takes a second turn
before then. Each hireling then heals a fallen member of the party if it can, else
attacks the first standing foe with its weapon, and each foe makes its attacks on a
living member picked at random.

A player acts by command (`take_turn`) or by free text, which the game master answers
with calls (`begin_free`, `free_call`, `end_free`, or `pass_by` when no one answers). A
command is a turn, and so is free text for which the game master plays something the
speaker's own character chose to do: damage and saving throws are done to a character,
and travel is movement. A bonus action leaves the turn open. A death save is the turn of
whoever rolls it, and saving again ends the round. A command that cannot be played
changes nothing. Outside a fight there are no turns, only actions.

Each function returns the next table and the calls it made.
"""

from dataclasses import replace
from random import Random
from typing import Any, NamedTuple

from margrave import actions, rules
from margrave.actions import BONUSED, TURN, Call
from margrave.characters import ALIVE, DYING, STABLE, Character
from margrave.srd import bundled
from margrave.table import Table

__all__ = [
    "Act",
    "begin_free",
    "end_free",
    "free_call",
    "hit_dice_to_spend",
    "pass_by",
    "take_turn",
    "weapons",
]


class Act(NamedTuple):
    """A command: the action a player asks for."""

    action: str
    """The name of the action, one of `margrave.actions.SPECS`."""
    args: dict[str, Any]
    """Its arguments, as `margrave.actions.call` takes them."""


def weapons(character: Character) -> list[str]:
    """The weapons carried, the class's own first."""
    return [name for name in character.gear if name in bundled().equipment["weapons"]]


def hit_dice_to_spend(character: Character) -> int:
    """The hit dice a short rest should spend: one for a character that is hurt, else
    none."""
    return int(character.hp < character.hp_max)


# SRD 5.1, Sneak Attack: "The attack must use a finesse or a ranged weapon."
SNEAK_PROPERTY, SNEAK_KIND = "finesse", "ranged"
# The states in which a hireling shares its hirer's rest; a long rest needs 1 hit point.
RESTERS = {"rest": (ALIVE, STABLE), "long_rest": (ALIVE,)}
MOVE = "move"  # the action that travels: SRD 5.1 lets a turn move and also act
INFLICTED = ("damage", "foe_attack")  # actions whose `pc` is the one acted on
# In `Table.acted`: the speaker took a turn in this reply of the game master, whose
# tallies then outlast a round that another speaker closes.
DID = "did"

Played = tuple[Table, list[Call]]


def death_saves(board: Table) -> Played:
    """One death save, rolled by code, for each dying actor."""
    calls: list[Call] = []
    if board.ending:
        return board, calls
    for handle in sorted(board.actors):
        pc = board.pcs.get(handle)
        if pc is None or pc.status != DYING or handle in board.death_saved:
            continue
        board, made = actions.call(board, "death_save", {"pc": handle})
        calls.append(made)
    return board, calls


def had_turn(board: Table) -> frozenset[str]:
    """The actors whose turn this round is used."""
    return frozenset(k for k in board.actors if f"{TURN}{k}" in board.expedition.spent)


def turn_saves(board: Table) -> Played:
    """The death saves still due this round; while foes stand each is its roller's turn."""
    rolled = board.death_saved | had_turn(board)
    after, calls = death_saves(replace(board, death_saved=rolled))
    if after.expedition.foes:
        after = _marked(after, tuple(f"{TURN}{c.args['pc']}" for c in calls))
    return after, calls


def _for(board: Table, handles: frozenset[str]) -> Table:
    """The table with `handles` and their hirelings as its actors."""
    hired = {k for k, c in board.pcs.items() if c.hirer in handles}
    return replace(board, actors=handles | hired)


def _unspent(board: Table, handles: frozenset[str]) -> Table:
    acted = {k: v for k, v in board.acted.items() if k[0] not in handles}
    return replace(board, acted=acted)


def take_turn(board: Table, handle: str, act: Act) -> Played:
    """The player's turn by command. Outside a fight it is the action alone."""
    mine = frozenset((handle,))
    after, calls = _turn(_for(_unspent(board, mine), mine), handle, act)
    return replace(after, actors=board.actors), calls


def _turn(board: Table, handle: str, act: Act) -> Played:
    status = board.pcs[handle].status
    taken = handle in had_turn(board)
    saving = status == DYING and act.action == "death_save"
    again = taken and act.action != MOVE and (status == ALIVE or saving)
    if not (saving or (status == DYING and not taken)):
        refused = _refusal(board, handle, act, again)
        if refused:
            return board, refused
    calls: list[Call] = []
    if again:
        board, calls = _end_round(board)
    fighting = bool(board.expedition.foes)
    board, saved = turn_saves(board)
    acted: list[Call] = []
    if not (saving and any(c.args["pc"] == handle for c in saved)):
        board, acted = _perform(_bonus_spent(board, handle), handle, act)
    calls += saved + acted
    if not fighting:
        return board, calls
    board, ended = _close_turn(board, _used(board, handle))
    return board, calls + ended


def _owed_saves(board: Table, speakers: frozenset[str]) -> Played:
    """The saves that free text brings before anything is played. In a fight a living
    speaker's hirelings wait until the speaker acts."""
    if board.expedition.foes:
        speakers = frozenset(k for k in speakers if board.pcs[k].status != ALIVE)
    after, saved = turn_saves(_for(board, speakers))
    return replace(after, actors=board.actors), saved


def begin_free(board: Table, speakers: frozenset[str]) -> Played:
    """Opens the game master's reply to the free text of `speakers`: the dying among them
    roll their death saves."""
    board, saved = _owed_saves(_for(board, speakers), speakers)
    board = _unspent(board, speakers)
    for handle in speakers:
        board = _bonus_spent(board, handle)
    return board, saved


def _chosen(name: str, args: dict[str, Any]) -> bool:
    """Whether the call is something its character does of its own accord."""
    if name == "check":
        return not actions.is_save(args)
    return name not in (MOVE, *INFLICTED)


def free_call(
    board: Table, name: str, args: dict[str, Any], speakers: frozenset[str]
) -> Played:
    """One of the game master's calls. The first that a living speaker's character
    chooses opens their turn: a second turn closes the round first, and their dying
    hirelings save. While foes stand the turn is spent as soon as the call works."""
    handle = actions.handle_of(board, args)
    opener = (
        handle
        if handle is not None
        and handle in speakers
        and board.pcs[handle].status == ALIVE
        and not board.acted.get((handle, DID))
        and _chosen(name, args)
        else None
    )
    calls: list[Call] = []
    if opener is not None:
        board, calls = _open_turn(board, opener, name, args)
    fighting = bool(board.expedition.foes)
    board, made = actions.call(board, name, args)
    if opener is not None and fighting and made.ok:
        board = _marked(board, (f"{TURN}{opener}",))
        board = replace(board, acted={**board.acted, (opener, DID): 1})
    return board, [*calls, made]


def _open_turn(board: Table, handle: str, name: str, args: dict[str, Any]) -> Played:
    new_round = bool(board.expedition.foes) and handle in had_turn(board)
    if not actions.call(_probe(board, handle, new_round), name, args)[1].ok:
        return board, []
    calls: list[Call] = []
    if new_round:
        board, calls = _end_round(board)
    after, saved = turn_saves(_for(board, frozenset((handle,))))
    return replace(after, actors=board.actors), calls + saved


def end_free(board: Table, speakers: frozenset[str]) -> Played:
    """Closes the game master's reply: the round closes if it is due and a speaker took
    a turn in it, by an action or a death save."""
    if board.ending:
        return board, []
    took = [
        k
        for k in sorted(speakers & had_turn(board))
        if board.acted.get((k, DID)) or board.pcs[k].status != ALIVE
    ]
    if not took:
        return carry_on(board)
    return _close_turn(board, tuple(m for k in took for m in _used(board, k)))


def pass_by(board: Table, speakers: frozenset[str]) -> Played:
    """Free text that no game master answers: the dying still save, and the round goes
    on when no player is left standing."""
    after, saved = _owed_saves(board, speakers)
    after, ended = carry_on(after)
    return after, saved + ended


def _bonus_spent(board: Table, handle: str) -> Table:
    if f"{BONUSED}{handle}" not in board.expedition.spent:
        return board
    return replace(board, acted={**board.acted, (handle, actions.BONUS): 1})


def _probe(board: Table, handle: str, new_round: bool) -> Table:
    """The table to try an action on, with dice of its own, before the round it would
    close or any death save is rolled."""
    probe = replace(_unspent(board, frozenset((handle,))), rng=Random())
    return probe if new_round else _bonus_spent(probe, handle)


def _refusal(board: Table, handle: str, act: Act, new_round: bool) -> list[Call]:
    """The refused calls when the action cannot be played, else none."""
    _, calls = _perform(_probe(board, handle, new_round), handle, act)
    return [] if any(c.ok for c in calls) else calls


def carry_on(board: Table) -> Played:
    """The round that goes on without a player when none is left standing."""
    if not board.expedition.foes or _players(board):
        return board, []
    return _end_round(board)


def _players(board: Table) -> list[str]:
    return [k for k, c in board.pcs.items() if c.status == ALIVE and c.hirer is None]


def _marked(board: Table, marks: tuple[str, ...]) -> Table:
    spent = tuple(dict.fromkeys((*board.expedition.spent, *marks)))
    return replace(board, expedition=replace(board.expedition, spent=spent))


def _unmarked(board: Table) -> Table:
    spent = actions.unmarked(board.expedition.spent)
    return replace(board, expedition=replace(board.expedition, spent=spent))


def _used(board: Table, handle: str) -> tuple[str, ...]:
    """The round's marks for what the character has spent."""
    used = ((TURN, actions.ACTION), (BONUSED, actions.BONUS))
    return tuple(f"{m}{handle}" for m, kind in used if board.acted.get((handle, kind)))


def _close_turn(board: Table, marks: tuple[str, ...]) -> Played:
    board = _marked(board, marks)
    if not board.expedition.foes:
        return _unmarked(board), []
    if all(f"{TURN}{k}" in board.expedition.spent for k in _players(board)):
        return _end_round(board)
    return board, []


def _end_round(board: Table) -> Played:
    kept = {k: v for k, v in board.acted.items() if (k[0], DID) in board.acted}
    board = replace(board, acted=kept, death_saved=frozenset())
    board, hired = _hirelings_act(replace(board, hirelings_turn=True))
    board, foes = _foes_attack(replace(board, hirelings_turn=False))
    return _unmarked(replace(board, acted=kept)), hired + foes


def _hirelings_act(board: Table) -> Played:
    calls: list[Call] = []
    for key in [k for k, c in board.pcs.items() if c.hirer is not None]:
        character = board.pcs[key]
        if character.status != ALIVE:
            continue
        board = replace(board, actors=board.actors | {key})
        board, made = _heal(board, key, character)
        if not made:
            board, made = _attack(board, key, weapons(character)[0], None)
        calls += made
    return board, calls


def _heal(board: Table, key: str, character: Character) -> Played:
    """A healing spell on the first member at 0 hit points, or no call when there is no
    one to heal or nothing to heal with."""
    fallen = [k for k, c in board.pcs.items() if c.status in (DYING, STABLE)]
    for name in character.spells if fallen else ():
        spell = bundled().spells[name]
        if "heal" not in spell or spell["casting_time"] not in (
            actions.CAST_ACTION,
            actions.CAST_BONUS,
        ):
            continue
        slots = enumerate(character.slots, 1)
        slot = next((n for n, left in slots if left and n >= spell["level"]), None)
        args = {"pc": key, "spell": name, "target": fallen[0], "slot": slot}
        after, made = actions.call(board, "cast", args)
        if made.ok:
            return after, [made]
    return board, []


def _foes_attack(board: Table) -> Played:
    calls: list[Call] = []
    for foe in board.expedition.foes:
        monster = bundled().monsters[foe["name"]]
        for attack in monster.get("multiattack") or [monster["attacks"][0]["name"]]:
            targets = [k for k, c in board.pcs.items() if c.status == ALIVE]
            if not targets:
                return board, calls
            args = {"foe": foe["id"], "attack": attack, "pc": board.rng.choice(targets)}
            board, made = actions.call(board, "foe_attack", args)
            calls.append(made)
    return board, calls


def _sneaks(board: Table, key: str, character: Character, weapon: str | None) -> bool:
    """A rogue's Sneak Attack, which needs an ally standing by to distract the foe."""
    known = {
        name.casefold(): data for name, data in bundled().equipment["weapons"].items()
    }
    data = known.get(str(weapon).casefold())
    return (
        data is not None
        and rules.has_sneak_attack(bundled(), character)
        and (SNEAK_PROPERTY in data["properties"] or data["kind"] == SNEAK_KIND)
        and any(k != key and c.status == ALIVE for k, c in board.pcs.items())
    )


def _attack(board: Table, key: str, weapon: str | None, aimed: str | None) -> Played:
    """The attacks of one action, on `aimed` while it stands and then on the next foe."""
    calls: list[Call] = []
    character = board.pcs[key]
    for _ in range(rules.attacks_per_action(bundled(), character)):
        standing = [f["id"] for f in board.expedition.foes]
        if not standing:
            break
        args = {
            "pc": key,
            "weapon": weapon,
            "foe": aimed if aimed in standing else standing[0],
            "sneak": _sneaks(board, key, character, weapon),
        }
        board, made = actions.call(board, "attack", args)
        calls.append(made)
        if not made.ok:
            break
    return board, calls


def _rest(board: Table, handle: str, act: Act) -> Played:
    """The player's short or long rest, and their hirelings' with it."""
    board, made = actions.call(board, act.action, act.args)
    calls = [made]
    if not made.ok:
        return board, calls
    for key, character in board.pcs.items():
        if character.hirer != handle or character.status not in RESTERS[act.action]:
            continue
        board, made = actions.call(
            board, act.action, _hireling_rest(act, key, character)
        )
        calls.append(made)
    return board, calls


def _hireling_rest(act: Act, key: str, character: Character) -> dict[str, Any]:
    if act.action == "long_rest":
        return {"pc": key}
    return {"pc": key, "hit_dice": hit_dice_to_spend(character)}


def _perform(board: Table, handle: str, act: Act) -> Played:
    if act.action == "attack":
        return _attack(board, handle, act.args.get("weapon"), act.args.get("foe"))
    if act.action in RESTERS:
        return _rest(board, handle, act)
    board, made = actions.call(board, act.action, act.args)
    return board, [made]
