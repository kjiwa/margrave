"""A player character sheet: building a level 1 character and the JSON round trip."""

from copy import deepcopy
from dataclasses import asdict, dataclass
from typing import Any

from margrave.srd import Srd, bundled
from margrave.text import printable

__all__ = [
    "ALIVE",
    "DEAD",
    "DYING",
    "STABLE",
    "Character",
    "CharacterError",
    "build",
]

STANDARD_ARRAY = (15, 14, 13, 12, 10, 8)
START_MONEY_CP = 1000
# A hireling takes half a player's share of xp and coin.
PLAYER_SHARES = 2
HIRELING_SHARES = 1
ALIVE = "alive"
DYING = "dying"
STABLE = "stable"
DEAD = "dead"


class CharacterError(ValueError):
    """A character cannot be built as asked."""


def modifier(score: int) -> int:
    return (score - 10) // 2


@dataclass(frozen=True)
class Character:
    """A character sheet. `money` is in copper pieces, `status` is one of `ALIVE`,
    `DYING`, `STABLE` and `DEAD`, `expedition` is the id of the expedition the
    character is away on, and `hirer` is the handle of a hireling's employer, None
    for a player's character.
    """

    name: str
    race: str
    class_: str
    abilities: dict[str, int]
    hp: int
    hp_max: int
    ac: int
    hit_dice: int
    gear: dict[str, int]
    money: int
    slots: list[int]
    slots_max: list[int]
    spells: list[str]
    uses: dict[str, int]
    level: int = 1
    xp: int = 0
    status: str = ALIVE
    death_successes: int = 0
    death_failures: int = 0
    expedition: str | None = None
    hirer: str | None = None

    def item(self) -> dict[str, Any]:
        """The sheet as the JSON object a repository stores."""
        data = asdict(self)
        data["class"] = data.pop("class_")
        return data

    @classmethod
    def from_item(cls, item: dict[str, Any]) -> "Character":
        """The sheet `item` holds, sharing nothing with it."""
        data = deepcopy(item)
        data["class_"] = data.pop("class")
        return cls(**data)


def shares(character: Character) -> int:
    return PLAYER_SHARES if character.hirer is None else HIRELING_SHARES


def features(srd: Srd, class_: str, level: int) -> list[dict[str, Any]]:
    return [f for f in srd.classes[class_]["features"] if f["level"] <= level]


def uses_max(srd: Srd, class_: str, level: int) -> dict[str, int]:
    return {f["name"]: f["uses"] for f in features(srd, class_, level) if "uses" in f}


def slots_max(srd: Srd, class_: str, level: int) -> list[int]:
    caster = srd.classes[class_].get("spellcasting")
    return list(caster["slots"][level - 1]) if caster else []


def spells_known(srd: Srd, class_: str, level: int) -> list[str]:
    caster = srd.classes[class_].get("spellcasting")
    return list(caster["spells"][level - 1]) if caster else []


def armor_class(
    srd: Srd, class_: str, level: int, abilities: dict[str, int], gear: dict[str, int]
) -> int:
    worn = [
        srd.equipment["armor"][name] for name in gear if name in srd.equipment["armor"]
    ]
    body = [a for a in worn if a["category"] != "shield"]
    shield: int = sum(a["ac_bonus"] for a in worn if a["category"] == "shield")
    dex = modifier(abilities["dex"])
    if not body:
        return 10 + dex + shield
    armor = max(body, key=lambda a: a["ac"])
    cap = armor["dex_cap"]
    bonus = (dex if cap is None else min(dex, cap)) if armor["dex"] else 0
    style = sum(f.get("ac_bonus", 0) for f in features(srd, class_, level))
    total: int = armor["ac"] + bonus + shield + style
    return total


def _racial_cantrips(srd: Srd, race: dict[str, Any], known: list[str]) -> list[str]:
    pool = [
        name
        for name, spell in srd.spells.items()
        if spell["level"] == 0 and "Wizard" in spell["classes"] and name not in known
    ]
    return pool[: race.get("wizard_cantrips", 0)]


def _abilities(
    srd: Srd, race: dict[str, Any], class_: dict[str, Any]
) -> dict[str, int]:
    scores = dict(zip(class_["abilities"], STANDARD_ARRAY, strict=True))
    return {key: score + race["abilities"].get(key, 0) for key, score in scores.items()}


def build(name: str, race: str, class_: str) -> Character:
    """A new level 1 character of `race` and `class_`, with the standard array and the
    class's starting gear. Raises `CharacterError` for a race or class the SRD slice lacks, or
    a name that is empty or not printable ASCII.
    """
    srd = bundled()
    if not name.strip() or not printable(name):
        raise CharacterError("a name is not empty and is printable ASCII")
    if race not in srd.races:
        raise CharacterError(f"unknown race {race!r}: use {', '.join(srd.races)}")
    if class_ not in srd.classes:
        raise CharacterError(f"unknown class {class_!r}: use {', '.join(srd.classes)}")
    race_data, class_data = srd.races[race], srd.classes[class_]
    abilities = _abilities(srd, race_data, class_data)
    gear = {entry["item"]: entry["qty"] for entry in class_data["gear"]}
    hp = (
        class_data["hit_die"]
        + modifier(abilities["con"])
        + race_data.get("hp_per_level", 0)
    )
    spells = spells_known(srd, class_, 1)
    slots = slots_max(srd, class_, 1)
    return Character(
        name=name,
        race=race,
        class_=class_,
        abilities=abilities,
        hp=hp,
        hp_max=hp,
        ac=armor_class(srd, class_, 1, abilities, gear),
        hit_dice=1,
        gear=gear,
        money=START_MONEY_CP,
        slots=list(slots),
        slots_max=slots,
        spells=spells + _racial_cantrips(srd, race_data, spells),
        uses=uses_max(srd, class_, 1),
    )
