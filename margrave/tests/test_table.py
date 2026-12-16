from dataclasses import replace
from random import Random

import pytest

from margrave import actions, campaigns, expedition, hexmap, table, testing
from margrave.characters import Character, build
from margrave.tests.support import CAMPAIGN, TEXT, memory_repository

HOUR = 3600.0
NOW = 1_800_000_000.0


@pytest.fixture
def repo():
    return memory_repository()


def loaded(repo, **kwargs):
    exp = testing.party_away(repo, CAMPAIGN, NOW - HOUR, **kwargs)
    return table.load(
        repo, CAMPAIGN, exp, rng=Random(1), now=NOW, actors=["ada"], policy=TEXT
    )


def test_load_reads_the_campaign_party_and_hexes(repo):
    repo.put_hex(CAMPAIGN, 1, 0, {"terrain": "F", "notes": []})
    t = loaded(repo)
    assert (t.campaign, t.seed, t.expedition.status) == (CAMPAIGN, 7, "active")
    assert sorted(t.pcs) == ["ada", "bob"]
    assert t.hexes == {(1, 0): {"terrain": "F", "notes": []}}
    assert t.actors == frozenset({"ada"})
    assert not t.ending


def test_load_leaves_out_pcs_that_are_not_in_the_party(repo):
    exp = testing.party_away(repo, CAMPAIGN, NOW, party=("ada",))
    repo.create_pc(CAMPAIGN, "cy", build("cy", "Human", "Fighter").item())
    t = table.load(repo, CAMPAIGN, exp, rng=Random(1), now=NOW, actors=[])
    assert list(t.pcs) == ["ada"]


def test_save_writes_pcs_expedition_and_touched_hexes_together(repo):
    t = loaded(repo)
    hurt = replace(t.pcs["ada"], hp=1)
    log = expedition.add_log(replace(t.expedition, hex=(1, 0)), "moved")
    t = replace(
        t,
        pcs={**t.pcs, "ada": hurt},
        expedition=log,
        hexes={(1, 0): {"terrain": "F", "notes": []}},
        touched=frozenset({(1, 0)}),
    )
    assert table.save(repo, t)
    assert Character.from_item(repo.pc(CAMPAIGN, "ada")).hp == 1
    assert repo.expeditions(CAMPAIGN)[t.expedition.id].log == ("moved",)
    assert repo.hexes(CAMPAIGN) == {(1, 0): {"terrain": "F", "notes": []}}


def test_save_writes_only_touched_hexes(repo):
    t = loaded(repo)
    t = replace(t, hexes={(2, 0): {"terrain": "M", "notes": []}})
    assert table.save(repo, t)
    assert repo.hexes(CAMPAIGN) == {}


def test_bring_home_ends_the_expedition_returns_the_party_and_writes_the_journal(repo):
    t = loaded(repo)
    table.bring_home(repo, CAMPAIGN, t.expedition, now=NOW, policy=TEXT)
    done = repo.expeditions(CAMPAIGN)[t.expedition.id]
    assert done.status == expedition.DONE
    assert Character.from_item(repo.pc(CAMPAIGN, "bob")).expedition is None
    (entry,) = repo.journal(CAMPAIGN, 5)
    assert entry["text"] == expedition.summary(done)
    assert entry["author"] == "GM"


def test_bring_home_uses_explicit_author(repo):
    t = loaded(repo)
    table.bring_home(
        repo,
        CAMPAIGN,
        t.expedition,
        now=NOW,
        author="Guest123",
        policy=TEXT,
    )
    (entry,) = repo.journal(CAMPAIGN, 5)
    assert entry["author"] == "Guest123"


def contracted(repo, done, **kwargs):
    t = loaded(repo, **kwargs)
    exp = replace(t.expedition, target=(1, 0), done=done, xp=100)
    assert campaigns.save_expedition(repo, CAMPAIGN, exp, {})
    return exp


def test_bring_home_pays_the_bounty_of_a_done_contract_to_the_living(repo):
    exp = contracted(repo, True, party=("ada", "bob", "cy"))
    dead = replace(Character.from_item(repo.pc(CAMPAIGN, "cy")), status="dead")
    repo.put_pc(CAMPAIGN, "cy", dead.item())
    before = {
        h: Character.from_item(repo.pc(CAMPAIGN, h)) for h in ("ada", "bob", "cy")
    }

    assert table.bring_home(repo, CAMPAIGN, exp, now=NOW, policy=TEXT)

    after = {h: Character.from_item(repo.pc(CAMPAIGN, h)) for h in before}
    assert after["ada"].xp - before["ada"].xp == (100 + 200) // 2
    assert after["bob"].xp - before["bob"].xp == (100 + 200) // 2
    assert after["cy"].xp == before["cy"].xp
    assert after["ada"].money - before["ada"].money == 350
    assert after["bob"].money - before["bob"].money == 350
    assert after["cy"].money == before["cy"].money
    saved = repo.expeditions(CAMPAIGN)[exp.id]
    assert saved.xp == 300
    (entry,) = repo.journal(CAMPAIGN, 5)
    assert entry["text"] == expedition.summary(saved)
    assert "Contract completed: the bounty paid 200 xp and 700 cp." in entry["text"]


def test_bring_home_pays_a_contract_that_was_not_done_nothing(repo):
    exp = contracted(repo, False)
    before = Character.from_item(repo.pc(CAMPAIGN, "ada"))

    assert table.bring_home(repo, CAMPAIGN, exp, now=NOW, policy=TEXT)

    after = Character.from_item(repo.pc(CAMPAIGN, "ada"))
    assert after.xp - before.xp == 100 // 2
    assert after.money == before.money
    saved = repo.expeditions(CAMPAIGN)[exp.id]
    assert saved.xp == 100
    (entry,) = repo.journal(CAMPAIGN, 5)
    assert "ontract" not in entry["text"]
    assert "bounty" not in entry["text"]


def test_a_done_contract_pays_nothing_when_nobody_comes_home_alive(repo):
    exp = contracted(repo, True, party=("ada", "bob"))
    for handle in exp.party:
        dead = replace(Character.from_item(repo.pc(CAMPAIGN, handle)), status="dead")
        repo.put_pc(CAMPAIGN, handle, dead.item())

    assert table.bring_home(repo, CAMPAIGN, exp, now=NOW, policy=TEXT)

    saved = repo.expeditions(CAMPAIGN)[exp.id]
    assert saved.xp == 100
    (entry,) = repo.journal(CAMPAIGN, 5)
    assert "bounty" not in entry["text"]
    assert not saved.done


def test_load_names_a_campaign_that_does_not_exist(repo):
    exp = testing.party_away(repo, CAMPAIGN, NOW - HOUR)
    with pytest.raises(LookupError, match="no campaign 'nope'"):
        table.load(repo, "nope", exp, rng=Random(1), now=NOW, policy=TEXT)


def test_load_answers_for_the_whole_party_and_its_hirelings_by_default(repo):
    exp = testing.hired(repo, CAMPAIGN, testing.party_away(repo, CAMPAIGN, NOW))
    t = table.load(repo, CAMPAIGN, exp, rng=Random(1), now=NOW)
    assert t.actors == frozenset({"ada", "bob", "hire:1"})


def test_load_takes_any_iterable_of_handles_for_the_actors(repo):
    exp = testing.hired(repo, CAMPAIGN, testing.party_away(repo, CAMPAIGN, NOW))
    t = table.load(
        repo, CAMPAIGN, exp, rng=Random(1), now=NOW, actors=(h for h in ["bob"])
    )
    assert t.actors == frozenset({"bob"})
    t = table.load(repo, CAMPAIGN, exp, rng=Random(1), now=NOW, actors={"ada"})
    assert t.actors == frozenset({"ada", "hire:1"})


def test_load_without_a_policy_names_no_one_and_types_words_joined(repo):
    exp = testing.party_away(repo, CAMPAIGN, NOW)
    t = table.load(repo, CAMPAIGN, exp, rng=Random(1), now=NOW)
    assert not t.policy.names_someone("@anyone 555 123 4567")
    assert t.policy.command("long", "rest") == "long rest"


def test_save_writes_what_a_resolved_action_changed(repo):
    t = loaded(repo)
    t, made = actions.call(t, "roll", {"dice": "1d4"})
    assert made.ok and table.save(repo, t)
    saved = repo.expeditions(CAMPAIGN)[t.expedition.id]
    assert saved.log == t.expedition.log
    assert saved.last_turn == NOW


def test_settle_saves_and_leaves_the_expedition_going_unless_the_turn_ended_it(repo):
    t = loaded(repo)
    t, _ = actions.call(t, "roll", {"dice": "1d4"})
    assert table.settle(repo, t)
    stored = repo.expeditions(CAMPAIGN)[t.expedition.id]
    assert (stored.status, stored.log) == (expedition.ACTIVE, t.expedition.log)
    assert repo.journal(CAMPAIGN, 5) == []


def test_settle_brings_the_party_home_when_the_turn_ended_the_expedition(repo):
    t = loaded(repo)
    t, made = actions.call(t, "end_expedition", {})
    assert made.ok and t.ending
    assert table.settle(repo, t, author="Guest123")
    assert repo.expeditions(CAMPAIGN)[t.expedition.id].status == expedition.DONE
    assert Character.from_item(repo.pc(CAMPAIGN, "bob")).expedition is None
    (entry,) = repo.journal(CAMPAIGN, 5)
    assert entry["author"] == "Guest123"


def test_settle_names_the_game_master_as_the_default_author(repo):
    t, _ = actions.call(loaded(repo), "end_expedition", {})
    assert table.settle(repo, t)
    assert [e["author"] for e in repo.journal(CAMPAIGN, 5)] == ["GM"]


def test_settle_writes_nothing_when_the_expedition_can_no_longer_be_saved(repo):
    t, _ = actions.call(loaded(repo), "end_expedition", {})
    assert table.bring_home(repo, CAMPAIGN, t.expedition, now=NOW)
    assert not table.settle(repo, t)
    assert len(repo.journal(CAMPAIGN, 5)) == 1


def test_contracts_are_the_nearest_sites_not_cleared_and_not_taken(repo):
    seed = campaigns.seed(repo, CAMPAIGN)
    board = table.contracts(repo, CAMPAIGN)
    assert len(board) == 3
    assert all(hexmap.feature(seed, *c.hex) for c in board)
    assert [c.hex for c in board] == sorted(
        (c.hex for c in board), key=lambda h: (hexmap.distance(h), h)
    )
    first, second = board[0], board[1]
    repo.put_hex(CAMPAIGN, *first.hex, {"stage": 3})
    after_clearing = table.contracts(repo, CAMPAIGN)
    assert first.hex not in [c.hex for c in after_clearing]
    assert second.hex in [c.hex for c in after_clearing]


def test_a_contract_an_open_expedition_has_taken_is_off_the_board(repo):
    taken = table.contracts(repo, CAMPAIGN)[0]
    repo.create_pc(CAMPAIGN, "ada", build("Ada", "Human", "Fighter").item())
    campaigns.create_expedition(
        repo,
        CAMPAIGN,
        expedition.propose("", "ada", taken.goal, [], taken.hex),
    )
    assert taken.hex not in [c.hex for c in table.contracts(repo, CAMPAIGN)]


def test_contracts_name_a_campaign_that_does_not_exist(repo):
    with pytest.raises(LookupError, match="no campaign 'nope'"):
        table.contracts(repo, "nope")
