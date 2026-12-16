from dataclasses import replace

from margrave import actions, rounds, testing
from margrave.characters import uses_max
from margrave.testing import ScriptedRng
from margrave.tests.support import SRD

MISS, HIT = 2, 15
SPEAKERS = frozenset({"ada"})


class Choosing(ScriptedRng):
    """Records what `choice` is offered and picks the last of it."""

    def __init__(self, *values):
        super().__init__(*values)
        self.offered = []

    def choice(self, seq):
        self.offered.append(list(seq))
        return seq[-1]


def foes(*names):
    return tuple(actions.spawn(name, n) for n, name in enumerate(names, 1))


def fight(rng=None, pcs=None, standing=("Ogre",), **changes):
    return testing.table_with(
        rng, pcs, here=(1, 0), foes=foes(*standing), actors=("ada",), **changes
    )


def attack(handle="ada", foe="ogre-1"):
    return rounds.Act("attack", {"pc": handle, "weapon": "Longsword", "foe": foe})


def names(calls):
    return [c.name for c in calls]


def marks(board):
    return {k for k in board.expedition.spent if k.startswith(("turn:", "bonus:"))}


def hireling(class_="Fighter", hirer="ada", **changes):
    return testing.character(class_, "Bram", hirer=hirer, **changes)


def test_the_round_ends_once_every_living_player_has_had_a_turn():
    rng = ScriptedRng(MISS, MISS, 1)
    board, first = rounds.take_turn(fight(rng), "ada", attack("ada"))
    assert names(first) == ["attack"]
    assert marks(board) == {"turn:ada"}
    board, second = rounds.take_turn(board, "bob", attack("bob"))
    assert names(second) == ["attack", "foe_attack"]
    assert marks(board) == set()
    assert rng.values == []


def test_a_dead_player_does_not_hold_the_round_open():
    pcs = {
        "ada": testing.character(),
        "bob": testing.character(name="bob", status="dead", hp=0),
    }
    rng = ScriptedRng(MISS, 1)
    _, calls = rounds.take_turn(fight(rng, pcs), "ada", attack())
    assert names(calls) == ["attack", "foe_attack"]


def test_a_player_taking_a_second_turn_closes_the_round_first():
    rng = ScriptedRng(MISS, 1, MISS)
    board, _ = rounds.take_turn(fight(rng), "ada", attack())
    board, calls = rounds.take_turn(board, "ada", attack())
    assert names(calls) == ["foe_attack", "attack"]
    assert marks(board) == {"turn:ada"}
    assert rng.values == []


def test_a_hireling_heals_a_fallen_member_of_the_party_when_the_round_ends():
    pcs = {
        "ada": testing.character(status="dying", hp=0),
        "bob": testing.character(name="bob"),
        "hire:1": hireling("Cleric", hirer="bob"),
    }
    rng = ScriptedRng(MISS, 4, 1)
    board, calls = rounds.take_turn(fight(rng, pcs), "bob", attack("bob"))
    assert names(calls) == ["attack", "cast", "foe_attack"]
    healed = calls[1]
    assert healed.args["pc"] == "hire:1" and healed.args["target"] == "ada"
    assert "heals ada" in healed.line
    assert (board.pcs["ada"].status, board.pcs["ada"].hp > 0) == ("alive", True)


def test_a_hireling_with_nothing_to_heal_attacks_the_first_standing_foe_with_its_weapon():
    pcs = {"ada": testing.character(), "hire:1": hireling()}
    rng = ScriptedRng(MISS, MISS, 1, 1)
    _, calls = rounds.take_turn(
        fight(rng, pcs, standing=("Ogre", "Ogre")), "ada", attack("ada", "ogre-2")
    )
    assert names(calls) == ["attack", "attack", "foe_attack", "foe_attack"]
    assert calls[1].args == {
        "pc": "hire:1",
        "weapon": "Longsword",
        "foe": "ogre-1",
        "sneak": False,
    }


def test_a_hireling_that_cannot_heal_attacks_though_a_member_has_fallen():
    pcs = {
        "ada": testing.character(),
        "bob": testing.character(name="bob", status="dying", hp=0),
        "hire:1": hireling(),
    }
    rng = ScriptedRng(MISS, MISS, 1)
    _, calls = rounds.take_turn(fight(rng, pcs), "ada", attack())
    assert names(calls) == ["attack", "attack", "foe_attack"]


def test_each_foe_makes_its_attacks_on_a_living_member_picked_at_random():
    pcs = {
        "ada": testing.character(),
        "bob": testing.character(name="bob", status="dead", hp=0),
        "hire:1": hireling(),
    }
    rng = Choosing(MISS, MISS, 1, 1)
    _, calls = rounds.take_turn(
        fight(rng, pcs, standing=("Owlbear",)), "ada", attack("ada", "owlbear-1")
    )
    shots = [c for c in calls if c.name == "foe_attack"]
    assert [c.args["attack"] for c in shots] == ["Beak", "Claws"]
    assert rng.offered == [["ada", "hire:1"]] * 2
    assert [c.args["pc"] for c in shots] == ["hire:1", "hire:1"]


def test_a_command_outside_a_fight_is_the_action_alone():
    rng = ScriptedRng(12)
    board = testing.table_with(rng)
    after, calls = rounds.take_turn(
        board,
        "ada",
        rounds.Act("check", {"pc": "ada", "test": "Stealth", "dc": 10}),
    )
    assert names(calls) == ["check"] and calls[0].ok
    assert marks(after) == set()


def test_a_bonus_action_leaves_the_turn_open():
    fighter = testing.character(
        level=2, hp=1, hp_max=30, uses=uses_max(SRD, "Fighter", 2)
    )
    pcs = {"ada": fighter, "bob": testing.character(name="bob")}
    rng = ScriptedRng(5, MISS)
    board, calls = rounds.take_turn(
        fight(rng, pcs), "ada", rounds.Act("use", {"pc": "ada", "what": "Second Wind"})
    )
    assert names(calls) == ["use"] and calls[0].ok
    assert marks(board) == {"bonus:ada"}
    board, calls = rounds.take_turn(board, "ada", attack())
    assert names(calls) == ["attack"]
    assert marks(board) == {"bonus:ada", "turn:ada"}


def test_a_weapon_named_in_any_case_is_played():
    rng = ScriptedRng(MISS)
    act = rounds.Act("attack", {"pc": "ada", "weapon": "longsword", "foe": "ogre-1"})
    _, calls = rounds.take_turn(fight(rng), "ada", act)
    assert names(calls) == ["attack"] and calls[0].ok


def test_an_attack_that_names_no_weapon_is_refused():
    board = fight(ScriptedRng())
    after, calls = rounds.take_turn(
        board, "ada", rounds.Act("attack", {"pc": "ada", "foe": "ogre-1"})
    )
    assert after == board
    assert calls and not any(c.ok for c in calls)


def test_an_attack_that_names_no_foe_is_on_the_first_standing():
    act = rounds.Act("attack", {"pc": "ada", "weapon": "Longsword"})
    _, calls = rounds.take_turn(fight(ScriptedRng(MISS)), "ada", act)
    assert calls[0].ok and calls[0].args["foe"] == "ogre-1"


def test_a_command_that_cannot_be_played_changes_nothing():
    rng = ScriptedRng()
    board = fight(rng)
    refused = rounds.Act(
        "attack", {"pc": "ada", "weapon": "Vorpal Blade", "foe": "ogre-1"}
    )
    after, calls = rounds.take_turn(board, "ada", refused)
    assert after == board
    assert calls and not any(c.ok for c in calls)


def test_a_refused_second_command_does_not_close_the_round():
    rng = ScriptedRng(MISS)
    board, _ = rounds.take_turn(fight(rng), "ada", attack())
    refused = rounds.Act(
        "attack", {"pc": "ada", "weapon": "Vorpal Blade", "foe": "ogre-1"}
    )
    after, calls = rounds.take_turn(board, "ada", refused)
    assert (after.expedition, after.pcs) == (board.expedition, board.pcs)
    assert not any(c.ok for c in calls)


def test_a_death_save_is_the_turn_of_whoever_rolls_it():
    pcs = {
        "ada": testing.character(status="dying", hp=0),
        "bob": testing.character(name="bob"),
    }
    rng = ScriptedRng(12)
    board, saved = rounds.begin_free(fight(rng, pcs), SPEAKERS)
    assert names(saved) == ["death_save"]
    assert marks(board) == {"turn:ada"}


def test_a_death_save_outside_a_fight_is_not_a_turn():
    pcs = {"ada": testing.character(status="dying", hp=0)}
    board = testing.table_with(ScriptedRng(12), pcs)
    after, saved = rounds.begin_free(board, SPEAKERS)
    assert names(saved) == ["death_save"]
    assert marks(after) == set()


def test_saving_again_ends_the_round():
    pcs = {
        "ada": testing.character(status="dying", hp=0),
        "bob": testing.character(name="bob"),
    }
    rng = ScriptedRng(12, 1, 12)
    save = rounds.Act("death_save", {"pc": "ada"})
    board, first = rounds.take_turn(fight(rng, pcs), "ada", save)
    assert names(first) == ["death_save"]
    board, second = rounds.take_turn(board, "ada", save)
    assert names(second) == ["foe_attack", "death_save"]
    assert rng.values == []


def test_free_text_the_speakers_character_chose_to_do_is_a_turn():
    rng = ScriptedRng(12)
    board, _ = rounds.begin_free(fight(rng), SPEAKERS)
    check = {"pc": "ada", "test": "Stealth", "dc": 10}
    board, calls = rounds.free_call(board, "check", check, SPEAKERS)
    assert names(calls) == ["check"] and calls[0].ok
    assert marks(board) == {"turn:ada"}


def test_damage_a_save_and_travel_are_not_a_turn():
    for name, args, roll in (
        ("damage", {"pc": "ada", "dice": "1d4"}, 2),
        ("check", {"pc": "ada", "test": "dex save", "dc": 10}, 12),
        ("move", {"direction": "e"}, None),
    ):
        rng = ScriptedRng(*([roll] if roll else []))
        board, _ = rounds.begin_free(fight(rng), SPEAKERS)
        board, calls = rounds.free_call(board, name, args, SPEAKERS)
        assert calls[-1].ok, name
        assert marks(board) == set(), name


def test_only_the_first_choice_of_a_speaker_in_a_gm_turn_is_the_turn():
    rng = ScriptedRng(12, 12)
    board, _ = rounds.begin_free(fight(rng), SPEAKERS)
    check = {"pc": "ada", "test": "Stealth", "dc": 10}
    board, _ = rounds.free_call(board, "check", check, SPEAKERS)
    board, calls = rounds.free_call(board, "check", check, SPEAKERS)
    assert names(calls) == ["check"]
    assert rng.values == []


def test_a_refused_free_call_is_not_a_turn():
    board, _ = rounds.begin_free(fight(ScriptedRng()), SPEAKERS)
    bad = {"pc": "ada", "test": "Juggling", "dc": 10}
    board, calls = rounds.free_call(board, "check", bad, SPEAKERS)
    assert not calls[-1].ok
    assert marks(board) == set()


def test_the_round_closes_after_the_gm_turn_when_every_player_has_had_one():
    rng = ScriptedRng(12, 1)
    board = fight(rng, spent=("turn:bob",))
    board, _ = rounds.begin_free(board, SPEAKERS)
    check = {"pc": "ada", "test": "Stealth", "dc": 10}
    board, _ = rounds.free_call(board, "check", check, SPEAKERS)
    board, closed = rounds.end_free(board, SPEAKERS)
    assert names(closed) == ["foe_attack"]
    assert marks(board) == set()


def test_the_round_stays_open_after_the_gm_turn_while_a_player_has_not_had_one():
    rng = ScriptedRng(12)
    board, _ = rounds.begin_free(fight(rng), SPEAKERS)
    check = {"pc": "ada", "test": "Stealth", "dc": 10}
    board, _ = rounds.free_call(board, "check", check, SPEAKERS)
    board, closed = rounds.end_free(board, SPEAKERS)
    assert closed == []
    assert marks(board) == {"turn:ada"}


def test_a_speaker_who_already_had_a_turn_closes_the_round_before_acting_again():
    rng = ScriptedRng(12, 1, 12)
    check = {"pc": "ada", "test": "Stealth", "dc": 10}
    board, _ = rounds.begin_free(fight(rng), SPEAKERS)
    board, _ = rounds.free_call(board, "check", check, SPEAKERS)
    board, _ = rounds.end_free(board, SPEAKERS)
    board, _ = rounds.begin_free(board, SPEAKERS)
    board, calls = rounds.free_call(board, "check", check, SPEAKERS)
    assert names(calls) == ["foe_attack", "check"]
    assert rng.values == []


def test_free_text_nobody_plays_has_the_dying_save():
    pcs = {
        "ada": testing.character(status="dying", hp=0),
        "bob": testing.character(name="bob"),
    }
    board, calls = rounds.pass_by(fight(ScriptedRng(12), pcs), SPEAKERS)
    assert names(calls) == ["death_save"]


def test_free_text_nobody_plays_leaves_the_round_while_a_player_stands():
    board, calls = rounds.pass_by(fight(ScriptedRng()), SPEAKERS)
    assert calls == []


def test_the_round_goes_on_when_free_text_leaves_no_player_standing():
    pcs = {
        "ada": testing.character(status="dying", hp=0),
        "hire:1": hireling(),
    }
    rng = ScriptedRng(12, MISS, 1)
    board, calls = rounds.pass_by(fight(rng, pcs), SPEAKERS)
    assert names(calls) == ["death_save", "attack", "foe_attack"]
    assert calls[1].args["pc"] == "hire:1"


def test_a_short_rest_rests_the_hirelings_of_the_speaker_too():
    pcs = {
        "ada": testing.character(hp=1),
        "hire:1": hireling(hp=1),
    }
    rng = ScriptedRng(5, 5)
    board = testing.table_with(rng, pcs)
    after, calls = rounds.take_turn(
        board, "ada", rounds.Act("rest", {"pc": "ada", "hit_dice": 1})
    )
    assert names(calls) == ["rest", "rest"] and all(c.ok for c in calls)
    assert after.pcs["ada"].hp > 1 and after.pcs["hire:1"].hp > 1


def test_a_hireling_rests_only_when_the_speaker_rests_successfully():
    pcs = {"ada": testing.character(), "hire:1": hireling()}
    board = fight(ScriptedRng(), pcs)
    _, calls = rounds.take_turn(
        board, "ada", rounds.Act("rest", {"pc": "ada", "hit_dice": 0})
    )
    assert names(calls) == ["rest"] and not calls[0].ok


def test_weapons_lists_those_carried_the_classs_own_first():
    assert rounds.weapons(testing.character()) == ["Longsword", "Crossbow, light"]
    assert rounds.weapons(replace(testing.character(), gear={"Torch": 1})) == []


def test_a_hit_die_is_spent_only_by_the_hurt():
    assert rounds.hit_dice_to_spend(testing.character(hp=3)) == 1
    assert rounds.hit_dice_to_spend(testing.character()) == 0
