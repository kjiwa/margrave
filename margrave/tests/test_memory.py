import pytest

from margrave.expedition import Expedition
from margrave.memory import MemoryRepository
from margrave.repository import Repository


@pytest.fixture
def repo():
    repo = MemoryRepository()
    assert repo.create_campaign("west", 7)
    return repo


def test_a_memory_repository_is_a_repository():
    assert Repository in MemoryRepository.__mro__


def test_a_campaign_name_is_taken_once(repo):
    assert not repo.create_campaign("west", 8)
    assert repo.campaign("west") == {"seed": 7}


def test_a_campaign_holds_its_idle_limit_only_when_given():
    repo = MemoryRepository()
    repo.create_campaign("quick", 1, idle_s=600)
    repo.create_campaign("slow", 2)
    assert repo.campaign("quick") == {"seed": 1, "idle_s": 600}
    assert "idle_s" not in repo.campaign("slow")


@pytest.mark.parametrize(
    "write",
    [
        lambda repo: repo.create_pc("east", "ada", {"name": "Ada"}),
        lambda repo: repo.put_pc("east", "ada", {"name": "Ada"}),
        lambda repo: repo.put_expedition(
            "east", Expedition("0001", "ada", ("ada",), "x")
        ),
        lambda repo: repo.put_hex("east", 1, 0, {"terrain": "F"}),
        lambda repo: repo.add_journal("east", 1.0, {"text": "x"}),
    ],
    ids=["create_pc", "put_pc", "put_expedition", "put_hex", "add_journal"],
)
def test_a_write_to_a_campaign_it_does_not_hold_is_refused(repo, write):
    with pytest.raises(LookupError, match="no campaign 'east'"):
        write(repo)
    assert repo.campaign("east") == {}
    assert repo.campaign_pcs("east") == {}


def test_reads_of_a_campaign_it_does_not_hold_are_empty(repo):
    assert repo.campaign("east") == {}
    assert repo.campaign_pcs("east") == {}
    assert repo.pc("east", "ada") == {}
    assert repo.expeditions("east") == {}
    assert repo.hexes("east") == {}
    assert repo.journal("east", 5) == []


def test_a_block_that_raises_writes_nothing(repo):
    repo.create_pc("west", "ada", {"name": "Ada"})
    with pytest.raises(RuntimeError), repo.transaction():
        repo.put_pc("west", "ada", {"name": "Neo"})
        repo.put_hex("west", 1, 0, {"terrain": "F"})
        repo.add_journal("west", 1.0, {"text": "x"})
        raise RuntimeError
    assert repo.pc("west", "ada") == {"name": "Ada"}
    assert repo.hexes("west") == {}
    assert repo.journal("west", 5) == []


def test_a_block_inside_another_joins_it(repo):
    with pytest.raises(RuntimeError), repo.transaction():
        with repo.transaction():
            repo.put_pc("west", "ada", {"name": "Ada"})
        assert repo.pc("west", "ada") == {"name": "Ada"}
        raise RuntimeError
    assert repo.pc("west", "ada") == {}


def test_a_block_that_ends_normally_keeps_its_writes(repo):
    with repo.transaction():
        repo.put_pc("west", "ada", {"name": "Ada"})
    with repo.transaction():
        with repo.transaction():
            repo.put_pc("west", "bob", {"name": "Bob"})
    assert sorted(repo.campaign_pcs("west")) == ["ada", "bob"]


def test_a_rollback_restores_a_campaign_created_in_the_block(repo):
    with pytest.raises(RuntimeError), repo.transaction():
        repo.create_campaign("east", 3)
        raise RuntimeError
    assert repo.campaign("east") == {}


def test_a_later_block_works_after_a_rollback(repo):
    with pytest.raises(RuntimeError), repo.transaction():
        repo.put_pc("west", "ada", {"name": "Ada"})
        raise RuntimeError
    with repo.transaction():
        repo.put_pc("west", "bob", {"name": "Bob"})
    assert list(repo.campaign_pcs("west")) == ["bob"]


def test_items_go_in_and_out_as_copies(repo):
    item = {"name": "Ada", "gear": {"Rope": 1}}
    repo.put_pc("west", "ada", item)
    item["gear"]["Rope"] = 9
    stored = repo.pc("west", "ada")
    assert stored["gear"] == {"Rope": 1}
    stored["gear"]["Rope"] = 5
    assert repo.pc("west", "ada")["gear"] == {"Rope": 1}
    assert repo.campaign_pcs("west")["ada"] is not repo.campaign_pcs("west")["ada"]


def test_a_journal_lists_the_newest_first_up_to_the_limit(repo):
    for at in (3.0, 1.0, 2.0):
        repo.add_journal("west", at, {"text": f"at {at}"})
    assert [e["at"] for e in repo.journal("west", 2)] == [3.0, 2.0]
    entry = {"text": "x"}
    repo.add_journal("west", 9.0, entry)
    assert entry == {"text": "x"}


def test_expeditions_come_back_in_id_order_as_copies(repo):
    for id_ in ("0002", "0001"):
        repo.put_expedition("west", Expedition(id_, "ada", ("ada",), "x"))
    assert list(repo.expeditions("west")) == ["0001", "0002"]
