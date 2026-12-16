# margrave

A West Marches campaign engine: SRD 5.1 rules, a seeded hex map, expeditions and a shared journal, with every roll and hit point change resolved in code. It runs as a library with no dependencies, and as an activity that [camosur](https://github.com/kjiwa/camosur) plays in an IRC channel with a language model as the game master.

## Layers

```mermaid
flowchart TD
  subgraph core["margrave: the core, standard library only"]
    rules["rules, dice, characters, srd"]
    world["hexmap, sites, encounters, loot, town"]
    play["expedition, rounds, journal, actions, table"]
    port["repository (the port), memory"]
  end
  subgraph adapter["margrave.camosur: the adapter, extra camosur"]
    gm["activity, gm, context"]
    surface["commands, typed, guide"]
    store["store"]
    pages["mapsvg, page, maps"]
    evals["evals"]
  end
  host["camosur: session, budget, guard, command registry, SQLite store, web kit"]
  adapter --> core
  adapter --> host
  host -. "entry point camosur.activities" .-> adapter
```

The core defines the `Repository` port, where campaigns live, and takes a text policy for what a player may type. It never imports camosur. The adapter implements the repository over camosur's store, speaks through camosur's session, budget and guard, and publishes the campaign page through its web kit; it imports no private camosur name and nothing of its IRC client or relay. Tests enforce both rules.

## Use as a library

```python
from random import Random

from margrave import (
    SRD_DIR,
    MemoryRepository,
    Srd,
    TextPolicy,
    actions,
    campaigns,
    characters,
    expedition,
    table,
)

NOW = 1_800_000_000.0
rules = Srd.load(SRD_DIR)
policy = TextPolicy(
    names_someone=lambda text: "@" in text,
    command=lambda noun, verb="", *values: " ".join(
        str(word) for word in ("!dnd", noun, verb, *values) if word != ""
    ),
)

repo = MemoryRepository()
repo.create_campaign("west", 42, "Oakby")
ada = characters.build(rules, "ada", "Human", "Fighter")
repo.create_pc("west", "ada", ada.item())

plan = expedition.propose("", "ada", "scout the road", [], policy=policy)
plan = campaigns.create_expedition(repo, "west", plan)
active, party = expedition.start(plan, {"ada": ada}, NOW)
campaigns.save_expedition(repo, "west", active, party)

board = table.load(
    repo, "west", active, Random(7), NOW, frozenset({"ada"}), policy=policy
)
board, made = actions.call(board, "check", {"pc": "ada", "test": "Stealth", "dc": 10})
table.save(repo, board)
print(made.public)
```

Dice and the clock are arguments, so a run with the same seed repeats. `actions.call` is the one place an action resolves, whether code, a player's command or a model asks for it.

The API reference, linked as the repository's homepage, documents the public modules; other modules may change in any release.

## Play on IRC with camosur

```sh
pip install 'margrave[camosur]'
camosur run irc.example.org/#channel --nick demo
```

camosur finds the game through the `camosur.activities` entry point `west_marches`. margrave 0.2 needs camosur 0.18. The persona holds the game master's prompt and the `paused` lines the table says when the budget runs out, under `[activities.west_marches]` (`margrave/camosur/persona.example.toml` shows both); `routes.west_marches` names the model, which defaults to `banter`'s.

With no model, `!dnd` plays in full by command, without a story. The owner opens the table with `/msg demo campaign create <name> #channel`, then in the channel:

```
!dnd character new Pim Fighter Human
!dnd board
!dnd expedition accept 1
!dnd expedition start
!dnd go <e|ne|nw|w|sw|se|home>
!dnd flee
!dnd explore
!dnd attack <foe> [weapon]
!dnd cast <spell> [target]
!dnd short rest [dice]
!dnd long rest
!dnd death save
!dnd expedition end
```

Replies during an expedition end with a `Next:` line of what works now. Other text is not played.

### Rules and play

SRD 5.1 rules core (Fighter, Rogue, Cleric, Wizard to level 5; four races; spells to 3rd level; ~20 monsters), seeded hex map, expeditions, and shared journal. Players interact in-channel via `!dnd`: `!dnd status` recaps the campaign, the sender's character and last expedition and ends with a `Next:` line of what to type; `!dnd board` lists contracts for the nearest uncleared sites with their bounties, and `!dnd expedition accept <n>` takes one. Each feature hex holds a three-stage site: an approach check, a challenge that spawns the site's resident guardians, and a sanctum that pays loot. `!dnd town hire <name> <class>` adds a Human hireling of the hirer's level to a proposed expedition for 200 cp, at most two per player, and `!dnd town dismiss <name>` refunds it before the party sets out. The GM plays a hireling when its hirer speaks, outside a fight. `!dnd go`, `flee`, `explore`, `attack`, `cast`, `short rest`, `long rest` and `death save` are resolved in code; the GM then tells the story. Online, any other line is the GM's to play, including a command that does not name a real foe, spell or target. Entering town ends the expedition, and a character carried home dying or stable wakes with 1 hit point (SRD 5.1, Stabilizing a Creature). An expedition also ends after the campaign's idle limit passes without a turn: 3 hours unless the owner sets another with `campaign pace <name> <duration>` (`90m`, `48h`). While the budget is hard, an active expedition is paused and never times out; the pause ends at its next turn with a result, and the owner's `budget resume` lifts a hard stop sooner. An open expedition keeps camosur out of the channel's chat only while the last turn is within the room's thread window. In a story, `the <class>` becomes the character's name when one party member has that class. A long rest in town is the inn; afield it is a camp, with no foes standing and at least 1 hit point, once per expedition for each character. In a fight a command is its sender's turn, as is free text for which the GM plays something the speaker's character chose to do. Damage, saving throws and travel are not turns, and a refused command or a question changes nothing. A dying character's death save is its turn, once a round. A round ends once every living player has had a turn, or when one takes a second: each hireling then heals a fallen member of the party if it has the spell and slot, else attacks the first standing foe, and each foe attacks a living member picked at random. A bonus-action spell by command leaves the turn open, a spell by command names one target, and a rest takes the caster's hirelings along. A hireling counts in the encounter budget, takes half a player's share of coin and XP (its XP is not kept), gains no levels and leaves when the party returns. The post made when the party sets out and the campaign page list hirelings. Foes are drawn within the ring's challenge rating and spend the SRD 5.2.1 moderate XP budget for the living party (at most two per character); a spider's bite adds a poison save. Code prints every roll and hit point change as `Result:` lines and closes each turn with a `Next:` line; the model writes only the story. Each campaign has a public page, published under `map/` in `out` and linked from `[pages] url` (map, current expedition and foes, party, recent results, board, past expeditions) that shows character names, never handles or goals typed in the channel.

### Models and evals

Results from the fictional public eval suite (15 runs per case, from `camosur/brain/evals/results/2026-12-07.md` in the camosur repository):

| Route | Model | Limit cases (strict) | Limit cases (2/3 runs) | Contract | Est. USD/month |
|---|---|---|---|---|---:|
| `west_marches` | `us.anthropic.claude-haiku-4-5-20251001-v1:0` | 5/14 | 13/14 | 195/210 | 26.54 |

Note: a case counts only if all 15 of its `west_marches` runs pass; 13 of the 14 pass at least two thirds. The common misses are a third line, which the bot trims, and, in `west-marches-name-not-race`, a character called by class. Run the suite before choosing a GM model.

Run the cases from a checkout:

```sh
python -m camosur.brain.evals --route west_marches --models <model-id> --cases-dir margrave/camosur/evals/cases
```

## Development

```sh
pip install -r requirements-dev.txt
pip install -e '.[camosur]' 'camosur[all]'
pytest
pre-commit install
pre-commit run --all-files
```

`pytest margrave/tests` runs the core alone, with camosur not installed. The pages' scripts have their own checks in `web/`; see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for third-party attributions.

This work includes material taken from the System Reference Document 5.1 ("SRD 5.1") by Wizards of the Coast LLC and available at https://dnd.wizards.com/resources/systems-reference-document. The SRD 5.1 is licensed under the Creative Commons Attribution 4.0 International License available at https://creativecommons.org/licenses/by/4.0/legalcode.

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1") by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative Commons Attribution 4.0 International License, available at https://creativecommons.org/licenses/by/4.0/legalcode.
