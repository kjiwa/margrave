"""The town: lodging, healing, the market, the rumor board and the contract board."""

import hashlib
from collections.abc import Callable, Container, Mapping
from dataclasses import dataclass, replace
from typing import Any

from margrave import hexmap, loot, rules, sites
from margrave.characters import DEAD, Character, armor_class, build
from margrave.srd import bundled

__all__ = [
    "HIRELING_CP",
    "INN_CP",
    "SELL_PERCENT",
    "TEMPLE_CP",
    "Bounty",
    "Contract",
    "TownError",
    "bounty",
    "bounty_text",
    "buy",
    "contract_goal",
    "inn",
    "name",
    "require_home",
    "rumors",
    "sell",
    "temple",
    "terms",
]

# Fixed picks, not SRD text: the SRD slice carries no lodging, temple or buy-back figures.
INN_CP = 50
TEMPLE_CP = 500
SELL_PERCENT = 50
# SRD 5.2.1 page 102: a skilled hireling, 2 GP a day; one expedition is priced as one day.
HIRELING_CP = 200

RUMOR_RADIUS = 6
SYLLABLES = (
    ("Ash", "Bram", "Cold", "Dun", "El", "Fen", "Grey", "Hol", "Iron", "Mar"),
    (
        "ford",
        "wick",
        "mere",
        "stead",
        "haven",
        "crest",
        "brook",
        "hollow",
        "gate",
        "moor",
    ),
)


class TownError(ValueError):
    """The town cannot do what a character asks."""


def name(seed: int) -> str:
    """The name of the campaign's town, chosen by its map `seed`."""
    digest = hashlib.blake2b(f"town:{seed}".encode(), digest_size=2).digest()
    head, tail = SYLLABLES
    return head[digest[0] % len(head)] + tail[digest[1] % len(tail)]


def require_home(character: Character) -> None:
    """Raises `TownError` when the character is away on an expedition."""
    if character.expedition is not None:
        raise TownError(
            f"{character.name} is on expedition {character.expedition}; "
            "the town waits until the party returns"
        )


def _require_in_town(character: Character) -> None:
    require_home(character)
    if character.status == DEAD:
        raise TownError(f"{character.name} is dead")


def _pay(character: Character, price: int) -> Character:
    if character.money < price:
        raise TownError(f"{character.name} cannot afford {price} cp")
    return replace(character, money=character.money - price)


def inn(character: Character) -> Character:
    """The character after a long rest at the inn, which costs `INN_CP`.

    Raises `TownError` when the character is away, dead, dying, or cannot pay.
    """
    _require_in_town(character)
    try:
        rested = rules.long_rest(bundled(), character)
    except rules.RulesError as error:
        raise TownError(str(error)) from error
    return _pay(rested, INN_CP)


def temple(character: Character) -> Character:
    """The character healed to full hit points, which costs `TEMPLE_CP`.

    Raises `TownError` when the character is away, dead or cannot pay.
    """
    _require_in_town(character)
    return rules.heal(_pay(character, TEMPLE_CP), character.hp_max)


def _price(item: str) -> int:
    for section in bundled().equipment.values():
        if item in section:
            price: int = section[item]["price_cp"]
            return price
    raise TownError(f"nothing in town sells {item}")


def _with_gear(character: Character, gear: dict[str, int], money: int) -> Character:
    ac = armor_class(
        bundled(), character.class_, character.level, character.abilities, gear
    )
    return replace(character, gear=gear, money=money, ac=ac)


def _quantity(qty: int) -> None:
    if qty < 1:
        raise TownError("quantity must be at least 1")


def buy(character: Character, item: str, qty: int = 1) -> Character:
    """The character with `qty` of `item` added at its SRD price, and its armor class
    worked out again.

    Raises `TownError` when the character is away or dead, `qty` is under 1, nothing
    sells the item or the character cannot pay.
    """
    _require_in_town(character)
    _quantity(qty)
    paid = _pay(character, _price(item) * qty)
    gear = {**character.gear, item: character.gear.get(item, 0) + qty}
    return _with_gear(character, gear, paid.money)


def sell(character: Character, item: str, qty: int = 1) -> Character:
    """The character without `qty` of `item`, paid `SELL_PERCENT` percent of its price
    each, and its armor class worked out again.

    Raises `TownError` when the character is away or dead, `qty` is under 1, nothing
    sells the item or the character does not carry that many.
    """
    _require_in_town(character)
    _quantity(qty)
    held = character.gear.get(item, 0)
    if held < qty:
        raise TownError(f"{character.name} does not carry {qty} of {item}")
    gear = {**character.gear, item: held - qty}
    gear = {k: v for k, v in gear.items() if v}
    pay = _price(item) * SELL_PERCENT // 100 * qty
    return _with_gear(character, gear, character.money + pay)


def hire(
    hirer: Character, handle: str, name: str, class_: str
) -> tuple[Character, Character]:
    """The hirer after paying the wage and the Human hireling of the hirer's level."""
    _require_in_town(hirer)
    paid = _pay(hirer, HIRELING_CP)
    srd = bundled()
    sheet = build(name, "Human", class_)
    leveled = rules.gain_xp(srd, sheet, srd.xp["thresholds"][hirer.level - 1])
    return paid, replace(leveled, xp=0, money=0, hirer=handle)


def refund(character: Character, count: int) -> Character:
    return replace(character, money=character.money + HIRELING_CP * count)


def _hexes_by_distance() -> list[hexmap.Hex]:
    ring = [
        (q, r)
        for q in range(-RUMOR_RADIUS, RUMOR_RADIUS + 1)
        for r in range(-RUMOR_RADIUS, RUMOR_RADIUS + 1)
        if 0 < hexmap.distance((q, r)) <= RUMOR_RADIUS
    ]
    return sorted(ring, key=lambda h: (hexmap.distance(h), h))


def _features(seed: int, wanted: Callable[[hexmap.Hex], bool]) -> list[hexmap.Hex]:
    return [h for h in _hexes_by_distance() if hexmap.feature(seed, *h) and wanted(h)]


def rumors(seed: int, discovered: Container[hexmap.Hex], count: int = 3) -> list[str]:
    """The nearest `count` features within six hexes of the town that are not in
    `discovered`, each as its kind and bearing, such as `ruins 3 hexes ne`."""
    found = _features(seed, lambda h: h not in discovered)
    return [f"{hexmap.feature(seed, *h)} {hexmap.bearing(h)}" for h in found[:count]]


def contract_goal(site: str) -> str:
    """The goal of an expedition that takes the contract for the site named `site`."""
    return f"Clear the {site}"


@dataclass(frozen=True)
class Contract:
    """An open contract: a site to clear for a bounty."""

    hex: hexmap.Hex
    """Where the site lies."""
    site: str
    """The site's name."""
    bearing: str
    """How far and which way the site lies from the town."""

    @property
    def goal(self) -> str:
        """The goal of the expedition that takes the contract."""
        return contract_goal(self.site)


@dataclass(frozen=True)
class Bounty:
    """What clearing a site pays."""

    xp: int
    """The xp, added to the expedition's."""
    cp: int
    """The coins, in copper pieces, shared among the living."""


def board(
    seed: int,
    discovered: Mapping[hexmap.Hex, dict[str, Any]],
    taken: set[hexmap.Hex],
    count: int = 3,
) -> list[Contract]:
    """The nearest sites not cleared and not the target of an open expedition."""

    def open_(h: hexmap.Hex) -> bool:
        return h not in taken and not sites.cleared(discovered.get(h))

    return [_contract(seed, h) for h in _features(seed, open_)[:count]]


def _contract(seed: int, h: hexmap.Hex) -> Contract:
    site = sites.site(seed, *h)
    assert site is not None  # `_features` yields only hexes with a feature
    return Contract(h, site.name, hexmap.bearing(h))


def bounty(hex_: hexmap.Hex) -> Bounty:
    """What clearing the site at `hex_` pays: the SRD xp of the ring's CR ceiling and the
    mean of the ring's loot roll."""
    tier = hexmap.max_cr(hexmap.distance(hex_))
    return Bounty(bundled().monster_xp(tier), loot.mean_cp(tier))


def bounty_text(paid: Bounty) -> str:
    """A bounty as a phrase, such as `bounty 100 xp and 200 cp`."""
    return f"bounty {paid.xp} xp and {paid.cp} cp"


def terms(target: hexmap.Hex, origin: hexmap.Hex = hexmap.TOWN_HEX) -> str:
    """Where the contract's site lies from `origin` and what clearing it pays."""
    return f"{hexmap.bearing(target, origin)}, {bounty_text(bounty(target))}"
