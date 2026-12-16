from dataclasses import replace
from random import Random

import pytest

from margrave import actions, campaigns, expedition, roster, table, town
from margrave.characters import DEAD, Character, build
from margrave.expedition import ExpeditionError
from margrave.roster import RosterError
from margrave.tests.support import (
    CAMPAIGN,
    SRD,
    TEXT,
    away_in,
    hire_in,
    memory_repository,
)

NOW = 1_800_000_000.0
HOUR = 3600.0


@pytest.fixture
def repo():
    return memory_repository()


def sheet(name="Ada", **changes):
    return replace(build(SRD, name, "Human", "Fighter"), **changes)


def seated(repo, *handles, **changes):
    for handle in handles:
        repo.create_pc(CAMPAIGN, handle, sheet(handle, **changes).item())


def proposed(repo, *party, target=None):
    seated(repo, *party)
    made = roster.propose(
        repo, TEXT, CAMPAIGN, party[0], sheet(party[0]), "find the tower", target
    )
    for handle in party[1:]:
        assert roster.join(repo, CAMPAIGN, made, handle, handle)
        made = repo.expeditions(CAMPAIGN)[made.id]
    return made


def in_repo(repo, exp):
    return repo.expeditions(CAMPAIGN)[exp.id]


def test_propose_writes_the_expedition_under_the_next_id(repo):
    first = roster.propose(repo, TEXT, CAMPAIGN, "ada", sheet(), "find the tower")
    second = roster.propose(
        repo, TEXT, CAMPAIGN, "bob", sheet("Bob"), "see the keep", (1, 0)
    )
    assert (first.id, second.id, second.target) == ("0001", "0002", (1, 0))
    assert first.leader == "ada"


def test_a_dead_character_cannot_propose(repo):
    with pytest.raises(RosterError, match="Ada is dead"):
        roster.propose(repo, TEXT, CAMPAIGN, "ada", sheet(status=DEAD), "x")
    assert repo.expeditions(CAMPAIGN) == {}


def test_propose_names_the_character_when_it_is_already_in_one(repo):
    roster.propose(repo, TEXT, CAMPAIGN, "ada", sheet(), "one")
    with pytest.raises(ExpeditionError, match="Ada is already in expedition 0001"):
        roster.propose(repo, TEXT, CAMPAIGN, "ada", sheet(), "two")


def test_join_seats_the_handle_and_refuses_a_second_expedition(repo):
    exp = proposed(repo, "ada")
    seated(repo, "bob")
    assert roster.join(repo, CAMPAIGN, exp, "bob", "Bob")
    assert in_repo(repo, exp).party == ("ada", "bob")
    other = roster.propose(repo, TEXT, CAMPAIGN, "cy", sheet("Cy"), "else")
    with pytest.raises(ExpeditionError):
        roster.join(repo, CAMPAIGN, other, "bob", "Bob")


def test_leaving_before_the_start_refunds_the_wage_of_the_hirelings(repo):
    exp = hire_in(repo, proposed(repo, "ada", "bob"))
    me = Character.from_item(repo.pc(CAMPAIGN, "ada"))
    assert roster.leave(repo, TEXT, CAMPAIGN, exp, "ada", me, NOW, "GM")
    left = in_repo(repo, exp)
    assert (left.party, left.leader) == (("bob",), "bob")
    assert left.hirelings == {}
    assert (
        Character.from_item(repo.pc(CAMPAIGN, "ada")).money
        == me.money + town.HIRELING_CP
    )


def test_leaving_an_active_expedition_goes_home_with_no_xp(repo):
    exp = away_in(repo, NOW - HOUR)
    me = Character.from_item(repo.pc(CAMPAIGN, "ada"))
    assert me.expedition == exp.id
    assert roster.leave(repo, TEXT, CAMPAIGN, exp, "ada", me, NOW, "GM")
    assert in_repo(repo, exp).party == ("bob",)
    gone = Character.from_item(repo.pc(CAMPAIGN, "ada"))
    assert (gone.expedition, gone.xp) == (None, 0)
    assert repo.journal(CAMPAIGN, 5) == []


def test_the_last_one_to_leave_an_active_expedition_ends_it(repo):
    exp = away_in(repo, NOW - HOUR, party=("ada",))
    me = Character.from_item(repo.pc(CAMPAIGN, "ada"))
    assert roster.leave(repo, TEXT, CAMPAIGN, exp, "ada", me, NOW, "GM")
    ended = in_repo(repo, exp)
    assert (ended.status, ended.party) == (expedition.DONE, ())
    (entry,) = repo.journal(CAMPAIGN, 5)
    assert entry["author"] == "GM"


def test_start_sends_the_party_away(repo):
    exp = proposed(repo, "ada", "bob")
    active = roster.start(repo, TEXT, CAMPAIGN, exp, NOW)
    assert (active.status, active.started) == (expedition.ACTIVE, NOW)
    assert Character.from_item(repo.pc(CAMPAIGN, "bob")).expedition == exp.id


def test_start_returns_none_beside_an_active_expedition(repo):
    away_in(repo, NOW - HOUR, party=("ada",))
    other = proposed(repo, "cy")
    assert roster.start(repo, TEXT, CAMPAIGN, other, NOW) is None
    assert in_repo(repo, other).status == expedition.PROPOSED


def test_start_refuses_a_contract_whose_site_was_cleared_meanwhile(repo):
    exp = proposed(repo, "ada", target=(-1, 1))
    repo.put_hex(CAMPAIGN, -1, 1, {"stage": 3})
    with pytest.raises(RosterError, match='is already cleared; "expedition leave"'):
        roster.start(repo, TEXT, CAMPAIGN, exp, NOW)
    assert in_repo(repo, exp).status == expedition.PROPOSED


def test_hire_pays_the_wage_and_adds_the_hireling(repo):
    exp = proposed(repo, "ada")
    found = sheet(money=500)
    repo.put_pc(CAMPAIGN, "ada", found.item())
    hired = roster.hire(repo, CAMPAIGN, exp, "ada", found, "Bram", "Cleric")
    assert (hired.hireling.name, hired.hireling.class_) == ("Bram", "Cleric")
    assert hired.paid.money == 500 - town.HIRELING_CP
    assert [c.name for c in expedition.hired_by(in_repo(repo, exp), "ada")] == ["Bram"]
    assert Character.from_item(repo.pc(CAMPAIGN, "ada")).money == hired.paid.money


def test_hire_refuses_a_name_in_use(repo):
    exp = proposed(repo, "ada", "bob")
    found = sheet(money=500)
    with pytest.raises(ExpeditionError, match="the name Bob is taken"):
        roster.hire(repo, CAMPAIGN, exp, "ada", found, "Bob", "Fighter")


def test_dismiss_refunds_the_wage(repo):
    exp = hire_in(repo, proposed(repo, "ada"))
    found = sheet(money=0)
    paid = roster.dismiss(repo, CAMPAIGN, exp, "ada", found, "Bram")
    assert paid.money == town.HIRELING_CP
    assert in_repo(repo, exp).hirelings == {}


def test_seat_creates_a_character_and_refuses_a_second_living_one(repo):
    assert roster.seat(repo, TEXT, CAMPAIGN, "ada", sheet())
    assert not roster.seat(repo, TEXT, CAMPAIGN, "ada", sheet("Other"))
    assert repo.pc(CAMPAIGN, "ada")["name"] == "Ada"


def test_seat_replaces_a_dead_character(repo):
    repo.put_pc(CAMPAIGN, "ada", sheet(status=DEAD).item())
    assert roster.seat(repo, TEXT, CAMPAIGN, "ada", sheet("Neo"))
    assert repo.pc(CAMPAIGN, "ada")["name"] == "Neo"


def test_seat_refuses_to_replace_a_dead_character_still_in_an_expedition(repo):
    exp = proposed(repo, "ada")
    repo.put_pc(CAMPAIGN, "ada", sheet(status=DEAD).item())
    with pytest.raises(RosterError, match=f"in expedition {exp.id}; .*leave"):
        roster.seat(repo, TEXT, CAMPAIGN, "ada", sheet("Neo"))
    assert repo.pc(CAMPAIGN, "ada")["name"] == "Ada"


def test_pause_marks_an_active_expedition_and_leaves_a_proposed_one(repo):
    active = away_in(repo, NOW, party=("ada",))
    assert roster.pause(repo, CAMPAIGN, active).paused
    assert in_repo(repo, active).paused
    waiting = proposed(repo, "bob")
    assert roster.pause(repo, CAMPAIGN, waiting) == waiting


def test_upkeep_pauses_while_closed_and_never_times_out_a_paused_expedition(repo):
    exp = away_in(repo, NOW)
    assert roster.upkeep(repo, TEXT, CAMPAIGN, NOW + 99 * HOUR, "GM", closed=True) == []
    assert in_repo(repo, exp).paused
    assert in_repo(repo, exp).status == expedition.ACTIVE


def test_upkeep_brings_home_an_expedition_idle_past_the_limit(repo):
    exp = away_in(repo, NOW)
    quiet = roster.upkeep(repo, TEXT, CAMPAIGN, NOW + HOUR, "GM", closed=False)
    assert quiet == []
    gone = roster.upkeep(repo, TEXT, CAMPAIGN, NOW + 4 * HOUR, "GM", closed=False)
    assert [e.id for e in gone] == [exp.id]
    assert in_repo(repo, exp).status == expedition.DONE
    (entry,) = repo.journal(CAMPAIGN, 5)
    assert entry["author"] == "GM"


def test_abandon_ends_what_the_handle_is_alone_in(repo):
    alone = away_in(repo, NOW, party=("ada",))
    shared = proposed(repo, "bob", "cy")
    assert [e.id for e in roster.abandon(repo, TEXT, CAMPAIGN, "ada", NOW)] == [
        alone.id
    ]
    assert in_repo(repo, alone).status == expedition.DONE
    assert roster.abandon(repo, TEXT, CAMPAIGN, "bob", NOW) == []
    assert in_repo(repo, shared).status == expedition.PROPOSED


def test_abandon_reports_a_proposed_expedition_without_changing_it(repo):
    waiting = proposed(repo, "ada")
    assert [e.id for e in roster.abandon(repo, TEXT, CAMPAIGN, "ada", NOW)] == [
        waiting.id
    ]
    assert in_repo(repo, waiting).status == expedition.PROPOSED
    assert campaigns.open_expedition(repo, CAMPAIGN, "ada") == waiting


@pytest.mark.parametrize(
    "end",
    [
        lambda repo: roster.upkeep(
            repo, TEXT, CAMPAIGN, NOW + 999 * 3600, "GM", closed=False
        ),
        lambda repo: roster.abandon(repo, TEXT, CAMPAIGN, "ada", NOW),
    ],
    ids=["upkeep", "abandon"],
)
def test_an_expedition_that_could_not_be_brought_home_is_not_reported_ended(
    monkeypatch, end
):
    sheet = build(SRD, "Ada", "Human", "Fighter")
    plan = expedition.propose("0001", "ada", "scout", [], policy=TEXT)
    active, _ = expedition.start(plan, {"ada": sheet}, NOW)
    repo = memory_repository()
    repo.put_pc(CAMPAIGN, "ada", sheet.item())
    repo.put_expedition(CAMPAIGN, active)
    monkeypatch.setattr(table, "bring_home", lambda *args, **kwargs: False)
    assert end(repo) == []


def play_at(repo, exp, now):
    """A party turn at `now`, saved."""
    t = table.load(repo, CAMPAIGN, exp, Random(1), now, frozenset({"ada"}), policy=TEXT)
    t, made = actions.call(t, "roll", {"dice": "1d4"})
    assert made.ok and table.save(repo, t)


def test_an_expedition_played_at_t_is_not_brought_home_before_t_plus_the_limit(repo):
    exp = away_in(repo, NOW)
    limit = expedition.idle_limit(repo.campaign(CAMPAIGN))
    play_at(repo, exp, NOW + limit - HOUR)
    early = roster.upkeep(repo, TEXT, CAMPAIGN, NOW + limit + 60, "GM", closed=False)
    assert early == []
    assert in_repo(repo, exp).status == expedition.ACTIVE
    late = roster.upkeep(
        repo, TEXT, CAMPAIGN, NOW + 2 * limit - HOUR, "GM", closed=False
    )
    assert [e.id for e in late] == [exp.id]
