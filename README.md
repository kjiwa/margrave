# margrave

A West Marches campaign engine: SRD 5.1 rules, a seeded hex map, a town with contracts and hirelings, expeditions and a shared journal, with every roll and hit point change resolved in code. It has no interface: a host supplies the players' words, storage, a clock and dice.

Python 3.13+, no dependencies. `pip install margrave`.

## Example

```python
import time
from random import Random

from margrave import MemoryRepository, actions, characters, roster, table

repo = MemoryRepository()
repo.create_campaign("west", seed=42)
roster.seat(repo, "west", "ada", characters.build("Ada", "Human", "Fighter"))

trip = roster.propose(repo, "west", "ada", "scout the road")
trip = roster.start(repo, "west", trip, now=time.time())

turn = table.load(repo, "west", trip, rng=Random(7), now=time.time())
turn, result = actions.call(turn, "check", {"pc": "Ada", "test": "Stealth", "dc": 10})
table.save(repo, turn)

print(result.public)
```

Dice and the clock are arguments, so a run with the same seed repeats. `actions.call` is the one place an action resolves.

## How it fits together

An arrow is an import. `Repository` is the port: a host implements it, and everything the game keeps passes through it.

```mermaid
flowchart LR
  subgraph play["Who plays"]
    roster
    table
    actions
    rounds
  end
  subgraph world["The world"]
    hexmap
    sites
    town
    journal
  end
  subgraph data["Sheets and data"]
    characters
    expedition
    srd
  end
  subgraph port["The port"]
    campaigns
    repository
    memory
  end
  subgraph host["The host's side"]
    text
    intent
    testing
  end
  roster --> table & town & campaigns
  rounds --> actions & table
  actions --> table & sites & hexmap
  table --> campaigns & expedition & journal & town & text
  town --> sites & characters
  sites --> hexmap
  characters --> srd
  expedition --> characters
  campaigns --> repository
  repository --> expedition
  memory --> repository
  journal --> text
  intent --> hexmap
  testing --> table
```

- **campaign**: one game, named in the repository. Its item holds the map `seed`; it owns characters, expeditions, discovered hexes and the journal.
- **handle**: the string a host knows a player by. It keys a player's character and place in a party, and is compared exactly; only an action's `pc` argument matches it in any case.
- **game master**: whoever chooses the actions and tells the story, a person or a program the host runs.
- **expedition**: a party's trip from town. It is proposed, active, then done when the party comes home.
- **table**: the state actions resolve on (`margrave.table.Table`): the expedition, its party, the discovered hexes, the dice and the clock.
- **action**: one thing resolved in code, named in `actions.SPECS`. `actions.call` returns the next table and one result line.
- **turn**: a resolved action is the party's turn. In a fight each player has one turn a round.
- **paused**: set while the host has closed the table; cleared by the party's next resolved action.

## Rules

- Fighter, Rogue, Cleric and Wizard to level 5; Hill Dwarf, High Elf, Lightfoot Halfling and Human; spells to 3rd level; monsters to challenge rating 3. The data is in `margrave/srd`, checked against schemas when loaded.
- The map is hashed from the campaign's seed. A hex's ring is its distance from town, and a feature hex holds a site.
- A site has three stages. The approach is a Perception check, with a trap's damage on a failure (SRD 5.1, Traps). The challenge spawns the site's guardians. The sanctum pays coins and clears the site.
- Foes are drawn within the ring's challenge rating and spend the moderate XP per character of SRD 5.2.1 (p.202) for the living party, at most two per character.
- The town has an inn, a temple that heals, a market at SRD prices that buys back at half, rumors and a board of contracts. The board lists the nearest uncleared sites that no expedition has taken. A contract pays its bounty, in xp and coins, only when a player comes home alive.
- A hireling is a Human of its hirer's level for 200 cp (SRD 5.2.1, p.102), at most two per player. It is dismissed with a refund before the party sets out. It takes half a player's share of coin and keeps no xp.
- Each player may take a short rest once at a hex, and moving on renews it. A long rest is a camp, once an expedition for each character, with no foes standing and at least 1 hit point. In town it is the inn.
- A round ends once every living player has had a turn, or one takes a second. Then each hireling heals or attacks and each foe attacks. `margrave.rounds` states the rest.
- Entering town ends the expedition. A character brought home dying or stable wakes with 1 hit point (SRD 5.1, Stabilizing a Creature).
- An expedition ends after the campaign's idle limit (three hours unless `idle_s` says otherwise) passes without a turn; a paused expedition does not end this way.

## Writing a host

Implement `Repository`, or use `MemoryRepository`. Pass a `TextPolicy` to screen what players type and to spell the commands a message tells them to use. Offer `actions.SPECS` to whoever runs the table, a person or a program, and resolve each choice with `actions.call`; `rounds` adds the turns and rounds of a fight around it. Call `roster.upkeep` on a timer to pause and end expeditions. Use `margrave.testing` in the host's tests.

## API reference

The API reference is linked as the repository's homepage on GitHub. It documents the modules in `margrave.__all__`; other modules may change in any release.

## Development

```sh
pip install -r requirements-dev.txt
pip install -e .
pytest
```

[CONTRIBUTING.md](CONTRIBUTING.md) lists the other checks.

## License

Licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for third-party attributions.

This work includes material taken from the System Reference Document 5.1 ("SRD 5.1") by Wizards of the Coast LLC and available at https://dnd.wizards.com/resources/systems-reference-document. The SRD 5.1 is licensed under the Creative Commons Attribution 4.0 International License available at https://creativecommons.org/licenses/by/4.0/legalcode.

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1") by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative Commons Attribution 4.0 International License, available at https://creativecommons.org/licenses/by/4.0/legalcode.

`margrave/srd` holds a selection of this material, restructured as JSON.
