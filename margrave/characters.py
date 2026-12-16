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
    """A character sheet, for a player or a hireling. `item` and `from_item` convert it
    to and from the JSON object a repository stores."""

    name: str
    """What the party calls it: printable ASCII."""
    race: str
    """One of the races of the SRD slice."""
    class_: str
    """One of the classes of the SRD slice; `class` in the stored item."""
    abilities: dict[str, int]
    """The score of each ability, by the names in `margrave.srd.ABILITIES`."""
    hp: int
    """Hit points now."""
    hp_max: int
    """Hit points at most."""
    ac: int
    """Armor class."""
    hit_dice: int
    """Hit dice left to spend on a short rest."""
    gear: dict[str, int]
    """The items carried, with the quantity of each."""
    money: int
    """Coins, in copper pieces."""
    slots: list[int]
    """The spell slots left at each level, starting at level 1."""
    slots_max: list[int]
    """The spell slots at each level after a long rest."""
    spells: list[str]
    """The spells known."""
    uses: dict[str, int]
    """The uses left of each class feature that has a limit."""
    level: int = 1
    """The character level, from 1 to 5."""
    xp: int = 0
    """Experience points."""
    status: str = ALIVE
    """One of `ALIVE`, `DYING`, `STABLE` and `DEAD`."""
    death_successes: int = 0
    """Death saves passed while dying."""
    death_failures: int = 0
    """Death saves failed while dying."""
    expedition: str | None = None
    """The id of the expedition the character is away on; None in town."""
    hirer: str | None = None
    """The handle of the player who hired it; None for a player's character."""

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
