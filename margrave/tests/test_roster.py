from random import Random

import pytest

from margrave import actions, campaigns, expedition, roster, table, testing, town
from margrave.characters import DEAD, Character
from margrave.expedition import ExpeditionError
from margrave.roster import RosterError
from margrave.tests.support import CAMPAIGN, TEXT, memory_repository

NOW = 1_800_000_000.0
HOUR = 3600.0


@pytest.fixture
def repo():
    return memory_repository()


def sheet(name="Ada", **changes):
    return testing.character("Fighter", name, **changes)


def seated(repo, *handles, **changes):
    for handle in handles:
        repo.create_pc(CAMPAIGN, handle, sheet(handle.title(), **changes).item())


def proposed(repo, *party, target=None):
    seated(repo, *party)
    made = roster.propose(
        repo, CAMPAIGN, party[0], "find the tower", target=target, policy=TEXT
    )
    for handle in party[1:]:
        assert roster.join(repo, CAMPAIGN, made, handle)
        made = repo.expeditions(CAMPAIGN)[made.id]
    return made


def in_repo(repo, exp):
    return repo.expeditions(CAMPAIGN)[exp.id]


def test_propose_writes_the_expedition_under_the_next_id(repo):
    seated(repo, "ada", "bob")
    first = roster.propose(repo, CAMPAIGN, "ada", "find the tower")
    second = roster.propose(repo, CAMPAIGN, "bob", "see the keep", target=(1, 0))
    assert (first.id, second.id, second.target) == ("0001", "0002", (1, 0))
    assert first.leader == "ada"


def test_a_dead_character_cannot_propose(repo):
    seated(repo, "ada", status=DEAD)
    with pytest.raises(RosterError, match="Ada is dead"):
        roster.propose(repo, CAMPAIGN, "ada", "x")
    assert repo.expeditions(CAMPAIGN) == {}


def test_propose_names_the_character_when_it_is_already_in_one(repo):
    seated(repo, "ada")
    roster.propose(repo, CAMPAIGN, "ada", "one")
    with pytest.raises(ExpeditionError, match="Ada is already in expedition 0001"):
        roster.propose(repo, CAMPAIGN, "ada", "two")


def test_join_seats_the_handle_and_refuses_a_second_expedition(repo):
    exp = proposed(repo, "ada")
    seated(repo, "bob")
    assert roster.join(repo, CAMPAIGN, exp, "bob")
    assert in_repo(repo, exp).party == ("ada", "bob")
    seated(repo, "cy")
    other = roster.propose(repo, CAMPAIGN, "cy", "else")
    with pytest.raises(ExpeditionError, match="Bob is already in expedition"):
        roster.join(repo, CAMPAIGN, other, "bob")


def test_leaving_before_the_start_refunds_the_wage_of_the_hirelings(repo):
    exp = testing.hired(repo, CAMPAIGN, proposed(repo, "ada", "bob"))
    me = Character.from_item(repo.pc(CAMPAIGN, "ada"))
    assert roster.leave(repo, CAMPAIGN, exp, "ada", now=NOW)
    left = in_repo(repo, exp)
    assert (left.party, left.leader) == (("bob",), "bob")
    assert left.hirelings == {}
    assert (
        Character.from_item(repo.pc(CAMPAIGN, "ada")).money
        == me.money + town.HIRELING_CP
    )


def test_leaving_an_active_expedition_goes_home_with_no_xp(repo):
    exp = testing.party_away(repo, CAMPAIGN, NOW - HOUR)
    me = Character.from_item(repo.pc(CAMPAIGN, "ada"))
    assert me.expedition == exp.id
    assert roster.leave(repo, CAMPAIGN, exp, "ada", now=NOW)
    assert in_repo(repo, exp).party == ("bob",)
    gone = Character.from_item(repo.pc(CAMPAIGN, "ada"))
    assert (gone.expedition, gone.xp) == (None, 0)
    assert repo.journal(CAMPAIGN, 5) == []


def test_the_last_one_to_leave_an_active_expedition_ends_it(repo):
    exp = testing.party_away(repo, CAMPAIGN, NOW - HOUR, party=("ada",))
    assert roster.leave(repo, CAMPAIGN, exp, "ada", now=NOW)
    ended = in_repo(repo, exp)
    assert (ended.status, ended.party) == (expedition.DONE, ())
    (entry,) = repo.journal(CAMPAIGN, 5)
    assert entry["author"] == "GM"


def test_start_sends_the_party_away(repo):
    exp = proposed(repo, "ada", "bob")
    active = roster.start(repo, CAMPAIGN, exp, now=NOW)
    assert (active.status, active.started) == (expedition.ACTIVE, NOW)
    assert Character.from_item(repo.pc(CAMPAIGN, "bob")).expedition == exp.id


def test_start_returns_none_beside_an_active_expedition(repo):
    testing.party_away(repo, CAMPAIGN, NOW - HOUR, party=("ada",))
    other = proposed(repo, "cy")
    assert roster.start(repo, CAMPAIGN, other, now=NOW) is None
    assert in_repo(repo, other).status == expedition.PROPOSED


def test_start_refuses_a_contract_whose_site_was_cleared_meanwhile(repo):
    exp = proposed(repo, "ada", target=(-1, 1))
    repo.put_hex(CAMPAIGN, -1, 1, {"stage": 3})
    with pytest.raises(RosterError, match='is already cleared; "expedition leave"'):
        roster.start(repo, CAMPAIGN, exp, now=NOW, policy=TEXT)
    assert in_repo(repo, exp).status == expedition.PROPOSED


def test_hire_pays_the_wage_and_adds_the_hireling(repo):
    exp = proposed(repo, "ada")
    repo.put_pc(CAMPAIGN, "ada", sheet(money=500).item())
    hired = roster.hire(repo, CAMPAIGN, exp, "ada", "Bram", "Cleric")
    assert (hired.hireling.name, hired.hireling.class_) == ("Bram", "Cleric")
    assert hired.paid.money == 500 - town.HIRELING_CP
    assert [c.name for c in expedition.hired_by(in_repo(repo, exp), "ada")] == ["Bram"]
    assert Character.from_item(repo.pc(CAMPAIGN, "ada")).money == hired.paid.money


def test_hire_refuses_a_name_in_use(repo):
    exp = proposed(repo, "ada", "bob")
    repo.put_pc(CAMPAIGN, "ada", sheet(money=500).item())
    with pytest.raises(ExpeditionError, match="the name Bob is taken"):
        roster.hire(repo, CAMPAIGN, exp, "ada", "Bob", "Fighter")


def test_dismiss_refunds_the_wage(repo):
    exp = testing.hired(repo, CAMPAIGN, proposed(repo, "ada"))
    repo.put_pc(CAMPAIGN, "ada", sheet(money=0).item())
    paid = roster.dismiss(repo, CAMPAIGN, exp, "ada", "Bram")
    assert paid.money == town.HIRELING_CP
    assert Character.from_item(repo.pc(CAMPAIGN, "ada")).money == town.HIRELING_CP
    assert in_repo(repo, exp).hirelings == {}


def test_seat_creates_a_character_and_refuses_a_second_living_one(repo):
    assert roster.seat(repo, CAMPAIGN, "ada", sheet())
    assert not roster.seat(repo, CAMPAIGN, "ada", sheet("Other"))
    assert repo.pc(CAMPAIGN, "ada")["name"] == "Ada"


def test_seat_replaces_a_dead_character(repo):
    repo.put_pc(CAMPAIGN, "ada", sheet(status=DEAD).item())
    assert roster.seat(repo, CAMPAIGN, "ada", sheet("Neo"))
    assert repo.pc(CAMPAIGN, "ada")["name"] == "Neo"


def test_seat_refuses_to_replace_a_dead_character_still_in_an_expedition(repo):
    exp = proposed(repo, "ada")
    repo.put_pc(CAMPAIGN, "ada", sheet(status=DEAD).item())
    with pytest.raises(RosterError, match=f"in expedition {exp.id}; .*leave"):
        roster.seat(repo, CAMPAIGN, "ada", sheet("Neo"), policy=TEXT)
    assert repo.pc(CAMPAIGN, "ada")["name"] == "Ada"


def test_pause_marks_an_active_expedition_and_leaves_a_proposed_one(repo):
    active = testing.party_away(repo, CAMPAIGN, NOW, party=("ada",))
    assert roster.pause(repo, CAMPAIGN, active).paused
    assert in_repo(repo, active).paused
    waiting = proposed(repo, "bob")
    assert roster.pause(repo, CAMPAIGN, waiting) == waiting


def test_upkeep_pauses_while_closed_and_never_times_out_a_paused_expedition(repo):
    exp = testing.party_away(repo, CAMPAIGN, NOW)
    assert roster.upkeep(repo, CAMPAIGN, now=NOW + 99 * HOUR, closed=True) == []
    assert in_repo(repo, exp).paused
    assert in_repo(repo, exp).status == expedition.ACTIVE


def test_upkeep_brings_home_an_expedition_idle_past_the_limit(repo):
    exp = testing.party_away(repo, CAMPAIGN, NOW)
    quiet = roster.upkeep(repo, CAMPAIGN, now=NOW + HOUR)
    assert quiet == []
    gone = roster.upkeep(repo, CAMPAIGN, now=NOW + 4 * HOUR)
    assert [e.id for e in gone] == [exp.id]
    assert in_repo(repo, exp).status == expedition.DONE
    (entry,) = repo.journal(CAMPAIGN, 5)
    assert entry["author"] == "GM"


def test_abandon_ends_what_the_handle_is_alone_in(repo):
    alone = testing.party_away(repo, CAMPAIGN, NOW, party=("ada",))
    shared = proposed(repo, "bob", "cy")
    assert [e.id for e in roster.abandon(repo, CAMPAIGN, "ada", now=NOW)] == [alone.id]
    assert in_repo(repo, alone).status == expedition.DONE
    assert roster.abandon(repo, CAMPAIGN, "bob", now=NOW) == []
    assert in_repo(repo, shared).status == expedition.PROPOSED


def test_abandon_ends_a_proposed_expedition_and_refunds_its_hirelings(repo):
    waiting = testing.hired(repo, CAMPAIGN, proposed(repo, "ada"))
    me = Character.from_item(repo.pc(CAMPAIGN, "ada"))
    assert [e.id for e in roster.abandon(repo, CAMPAIGN, "ada", now=NOW)] == [
        waiting.id
    ]
    ended = in_repo(repo, waiting)
    assert (ended.status, ended.ended, ended.hirelings) == (expedition.DONE, NOW, {})
    assert campaigns.open_expedition(repo, CAMPAIGN, "ada") is None
    assert (
        Character.from_item(repo.pc(CAMPAIGN, "ada")).money
        == me.money + town.HIRELING_CP
    )


def test_abandon_ends_a_proposed_expedition_of_a_handle_with_no_character(
    repo, monkeypatch
):
    waiting = proposed(repo, "ada")
    monkeypatch.setattr(repo, "pc", lambda campaign, handle: {})
    assert [e.id for e in roster.abandon(repo, CAMPAIGN, "ada", now=NOW)] == [
        waiting.id
    ]
    assert in_repo(repo, waiting).status == expedition.DONE


@pytest.mark.parametrize(
    "end",
    [
        lambda repo: roster.upkeep(repo, CAMPAIGN, now=NOW + 999 * 3600),
        lambda repo: roster.abandon(repo, CAMPAIGN, "ada", now=NOW),
    ],
    ids=["upkeep", "abandon"],
)
def test_an_expedition_that_could_not_be_brought_home_is_not_reported_ended(
    monkeypatch, end
):
    ada = sheet()
    plan = expedition.propose("0001", "ada", "scout", [])
    active, _ = expedition.start(plan, {"ada": ada}, NOW)
    repo = memory_repository()
    repo.put_pc(CAMPAIGN, "ada", ada.item())
    repo.put_expedition(CAMPAIGN, active)
    monkeypatch.setattr(table, "bring_home", lambda *args, **kwargs: False)
    assert end(repo) == []


def play_at(repo, exp, now):
    """A party turn at `now`, saved."""
    t = table.load(repo, CAMPAIGN, exp, rng=Random(1), now=now, actors=["ada"])
    t, made = actions.call(t, "roll", {"dice": "1d4"})
    assert made.ok and table.save(repo, t)


def test_an_expedition_played_at_t_is_not_brought_home_before_t_plus_the_limit(repo):
    exp = testing.party_away(repo, CAMPAIGN, NOW)
    limit = expedition.idle_limit(repo.campaign(CAMPAIGN))
    play_at(repo, exp, NOW + limit - HOUR)
    early = roster.upkeep(repo, CAMPAIGN, now=NOW + limit + 60)
    assert early == []
    assert in_repo(repo, exp).status == expedition.ACTIVE
    late = roster.upkeep(repo, CAMPAIGN, now=NOW + 2 * limit - HOUR)
    assert [e.id for e in late] == [exp.id]


HANDLE_FUNCTIONS = {
    "propose": lambda repo: roster.propose(repo, CAMPAIGN, "zed", "scout"),
    "join": lambda repo: roster.join(repo, CAMPAIGN, proposed(repo, "ada"), "zed"),
    "leave": lambda repo: roster.leave(
        repo, CAMPAIGN, proposed(repo, "ada"), "zed", now=NOW
    ),
    "hire": lambda repo: roster.hire(
        repo, CAMPAIGN, proposed(repo, "ada"), "zed", "Bram", "Fighter"
    ),
    "dismiss": lambda repo: roster.dismiss(
        repo, CAMPAIGN, proposed(repo, "ada"), "zed", "Bram"
    ),
}


@pytest.mark.parametrize("name", HANDLE_FUNCTIONS)
def test_a_handle_with_no_character_in_the_repository_is_refused(repo, name):
    with pytest.raises(RosterError, match="zed has no character"):
        HANDLE_FUNCTIONS[name](repo)


def test_join_reads_the_name_of_the_joiner_from_the_repository(repo):
    exp = testing.hired(repo, CAMPAIGN, proposed(repo, "ada"), name="Neo")
    repo.create_pc(CAMPAIGN, "cy", sheet("Neo").item())
    with pytest.raises(ExpeditionError, match="the name Neo is taken"):
        roster.join(repo, CAMPAIGN, exp, "cy")


def test_hire_pays_from_the_character_the_repository_holds(repo):
    exp = proposed(repo, "ada")
    repo.put_pc(CAMPAIGN, "ada", sheet(money=town.HIRELING_CP).item())
    assert roster.hire(repo, CAMPAIGN, exp, "ada", "Bram", "Fighter") is not None
    assert Character.from_item(repo.pc(CAMPAIGN, "ada")).money == 0


def test_leave_refunds_the_character_the_repository_holds(repo):
    exp = testing.hired(repo, CAMPAIGN, proposed(repo, "ada", "bob"))
    repo.put_pc(CAMPAIGN, "ada", sheet(money=7).item())
    assert roster.leave(repo, CAMPAIGN, exp, "ada", now=NOW)
    assert Character.from_item(repo.pc(CAMPAIGN, "ada")).money == 7 + town.HIRELING_CP


def test_a_function_that_brings_an_expedition_home_names_its_author(repo):
    exp = testing.party_away(repo, CAMPAIGN, NOW - HOUR, party=("ada",))
    assert roster.leave(repo, CAMPAIGN, exp, "ada", now=NOW, author="Guest123")
    assert [e["author"] for e in repo.journal(CAMPAIGN, 5)] == ["Guest123"]
