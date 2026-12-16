import pytest

from margrave import actions, campaigns, expedition, testing
from margrave.characters import Character
from margrave.memory import MemoryRepository
from margrave.testing import ScriptedRng


def test_a_scripted_rng_rolls_its_values_in_order_and_records_the_dice():
    rng = ScriptedRng(3, 17)
    assert (rng.randint(1, 6), rng.randint(1, 20)) == (3, 17)
    assert rng.bounds == [(1, 6), (1, 20)]


def test_a_scripted_rng_refuses_a_value_the_die_cannot_roll():
    with pytest.raises(AssertionError, match="not a roll of a d6"):
        ScriptedRng(7).randint(1, 6)


def test_a_scripted_rng_refuses_a_die_it_was_not_scripted_for():
    with pytest.raises(AssertionError, match="no die from 1 to 7"):
        ScriptedRng(1).randint(1, 7)
    with pytest.raises(AssertionError, match="no die from 1 to 20"):
        ScriptedRng(1, sides=(6,)).randint(1, 20)


def test_a_scripted_rng_refuses_a_roll_once_the_script_has_run_out():
    rng = ScriptedRng(1)
    rng.randint(1, 4)
    with pytest.raises(AssertionError, match="run out"):
        rng.randint(1, 4)


def test_a_scripted_rng_picks_the_first_option():
    assert ScriptedRng().choice(["a", "b"]) == "a"


def test_a_character_is_a_human_of_the_class_with_the_changes_applied():
    sheet = testing.character("Wizard", "bob", hp=1)
    assert (sheet.name, sheet.race, sheet.class_, sheet.hp) == (
        "bob",
        "Human",
        "Wizard",
        1,
    )
    assert testing.character() == testing.character("Fighter", "ada")


def test_a_table_holds_an_active_expedition_of_ada_and_bob_at_the_hex_given():
    table = testing.table_with(foes=[{"id": "x-1"}], here=(1, 0), paused=True)
    assert sorted(table.pcs) == ["ada", "bob"]
    assert table.actors == frozenset({"ada"})
    assert (table.now, table.expedition.started) == (testing.NOW, testing.NOW)
    assert table.expedition.party == ("ada", "bob")
    assert (table.expedition.status, table.expedition.hex) == ("active", (1, 0))
    assert table.expedition.foes == ({"id": "x-1"},) and table.expedition.paused


def test_a_table_leaves_hirelings_out_of_the_party():
    pcs = {"ada": testing.character(), "hire:1": testing.character(hirer="ada")}
    assert testing.table_with(pcs=pcs).expedition.party == ("ada",)


def test_a_party_away_is_stored_active_with_its_characters_away_on_it():
    repo = MemoryRepository()
    repo.create_campaign("west", 7)
    exp = testing.party_away(
        repo, "west", 1000.0, ("ada", "cy"), {"cy": "Wizard"}, xp=50
    )
    assert repo.expeditions("west") == {exp.id: exp}
    assert (exp.status, exp.started, exp.xp) == ("active", 1000.0, 50)
    cy = Character.from_item(repo.pc("west", "cy"))
    assert (cy.class_, cy.name, cy.expedition) == ("Wizard", "cy", exp.id)
    assert campaigns.open_expedition(repo, "west", "ada") == exp


def test_a_party_away_in_a_campaign_the_repository_lacks_is_refused():
    with pytest.raises(LookupError, match="no campaign 'west'"):
        testing.party_away(MemoryRepository(), "west", 1000.0)


def test_a_hireling_is_stored_in_the_expedition_under_its_key():
    repo = MemoryRepository()
    repo.create_campaign("west", 7)
    exp = testing.party_away(repo, "west", 1000.0, ("ada",))
    exp = testing.hired(repo, "west", exp, "Neo", class_="Cleric", hp=2)
    stored = repo.expeditions("west")[exp.id]
    (hireling,) = expedition.hired_by(stored, "ada")
    assert (hireling.name, hireling.class_, hireling.hp, hireling.hirer) == (
        "Neo",
        "Cleric",
        2,
        "ada",
    )
    assert list(stored.hirelings) == ["hire:1"]


def test_a_table_is_led_by_its_first_player_whose_turn_it_is():
    pcs = {"cy": testing.character(name="cy"), "dee": testing.character(name="dee")}
    table = testing.table_with(pcs=pcs)
    assert (table.expedition.leader, table.expedition.party) == ("cy", ("cy", "dee"))
    assert table.actors == frozenset({"cy"})


def test_a_script_that_runs_out_inside_an_action_fails_the_test():
    with pytest.raises(AssertionError, match="run out"):
        actions.call(testing.table_with(), "roll", {"dice": "1d4"})
