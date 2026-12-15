"""A scripted rng that checks the bounds each roll asks for, a text policy, and a campaign
with a party away."""

import re
from dataclasses import replace

from margrave import campaigns, expedition, town
from margrave.characters import build
from margrave.memory import MemoryRepository
from margrave.srd import SRD_DIR, Srd
from margrave.text import TextPolicy

SRD = Srd.load(SRD_DIR)
CAMPAIGN = "west"
_IDENTIFIER = re.compile(r"@|\d[\d -]{6,}\d")


def _typed(noun: str, verb: str = "", *values: object) -> str:
    return " ".join(str(p) for p in ("!dnd", noun, verb, *values) if p != "")


TEXT = TextPolicy(lambda text: _IDENTIFIER.search(text) is not None, _typed)


class ScriptedRng:
    def __init__(self, *values, sides=None):
        self.values = list(values)
        self.sides = sides
        self.bounds = []

    def randint(self, low, high):
        assert low == 1, low
        assert high in (self.sides or (4, 6, 8, 10, 12, 20, 100)), high
        value = self.values.pop(0)
        assert low <= value <= high, (value, high)
        self.bounds.append((low, high))
        return value

    def choice(self, options):
        return options[0]


def memory_repository():
    """An in-memory repository holding a campaign named `CAMPAIGN`."""
    repo = MemoryRepository()
    assert repo.create_campaign(CAMPAIGN, 7, "Oakby")
    return repo


def away_in(gs, started, party=("ada", "bob"), classes=None, xp=300):
    """An active expedition of the party that began at `started`; each PC is a human
    fighter unless `classes` names its class."""
    classes = classes or {}
    pcs = {h: build(SRD, h, "Human", classes.get(h, "Fighter")) for h in party}
    for handle, character in pcs.items():
        gs.create_pc(CAMPAIGN, handle, character.item())
    exp = expedition.propose("", party[0], "find the tower", [], policy=TEXT)
    for handle in party[1:]:
        exp = expedition.join(exp, handle, [])
    exp = campaigns.create_expedition(gs, CAMPAIGN, exp)
    exp, pcs = expedition.start(exp, pcs, started)
    exp = replace(exp, xp=xp)
    assert campaigns.save_expedition(gs, CAMPAIGN, exp, pcs)
    return exp


def hire_in(
    gs, exp, name="Bram", hirer="ada", key="hire:1", class_="Fighter", **changes
):
    """The expedition with a hireling stored under `key`."""
    employer = replace(build(SRD, hirer, "Human", "Fighter"), money=town.HIRELING_CP)
    sheet = replace(town.hire(SRD, employer, hirer, name, class_)[1], **changes)
    exp = replace(exp, hirelings={**exp.hirelings, key: sheet.item()})
    assert campaigns.save_expedition(gs, CAMPAIGN, exp, {})
    return exp
