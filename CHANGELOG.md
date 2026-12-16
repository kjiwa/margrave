# Changelog

## 0.3.0

### Breaking

- `margrave.camosur`, the `camosur` extra and the `camosur.activities` entry point are gone: margrave is the library alone, and the activity ships with camosur 0.19.
- One ruleset: `srd.bundled()` replaces `table.srd()`, and `characters.build`, every `town` function and `expedition.outcome` and `expedition.summary` no longer take an `srd`. `Srd` and `SRD_DIR` leave the root; `rules.EFFECTS` is `srd.EFFECTS`.
- `table.load` takes `rng` and `now`, `table.bring_home` takes `now` and `author`, and `table.settle` takes `author` as keywords; `table.load` takes `actors` as a keyword and may leave it out. `table.stamp` is gone: a resolved `actions.call` sets `last_turn` and clears `paused`.
- `expedition.propose`, `join`, `leave` and `start`, and `campaigns.create_expedition` and `campaigns.save_expedition`, leave the public API. Change an expedition through `roster`, which reads the player's character from the repository.
- `MemoryRepository.create_campaign(name, seed, *, idle_s=None)` replaces `(name, seed, town="town")`, and a campaign item no longer holds `town`.
- `rounds.Act.tool` is `Act.action`.

### Added

- The public modules `hexmap`, `intent`, `journal`, `roster`, `rounds`, `sites`, `town` and `testing`, each with an `__all__` and docstrings on every public name, method and field.
- `roster`: `seat`, `propose`, `join`, `leave`, `start`, `hire`, `dismiss`, `upkeep` and `abandon`, one way to change an expedition, with `now`, `author` and `policy` as keywords.
- `TextPolicy()` has defaults: nothing names someone, and a command is its words joined by spaces. `policy` is optional everywhere it appears.
- `margrave.testing`: `ScriptedRng` and builders for a character, a table, a party away and a hireling.
- `campaigns.seed`, `srd.bundled`, `table.contracts` and `idle_s` on the in-memory repository.
- `actions.TURN` and `actions.BONUSED`, the round's marks in `Expedition.spent`; `expedition.GOAL_MAX`; `sites.ADJECTIVES`.

### Fixed

- A party member answers to its handle in any case, as well as to its name.
- An integer argument that is not a whole number (`"--5"`, `"1.5"`, `""`) is refused in the action's own words.
- `roster.abandon` ends a proposed expedition the handle is alone in and refunds its hirelings, instead of reporting it and leaving it open.
- `roster.upkeep` no longer brings home an expedition that is being played: every resolved action is the party's turn.
- `rounds.take_turn` plays a weapon named in any case, refuses one the SRD slice lacks or an attack that names none, and aims an attack that names no foe at the first standing, instead of raising `KeyError`.
- The remainder of a split of coins goes to the first living player, not to a hireling that came first.
- `MemoryRepository` refuses a write to a campaign it does not hold with `LookupError`, and `table.load` raises `LookupError` for a campaign that does not exist instead of `KeyError: 'seed'`.
- `characters.build` refuses an empty name or one that is not printable ASCII.
- `dice` and `sites` raise `DiceError` and `SiteError`, not a bare `ValueError`.

## 0.2.0

### Breaking

- `margrave.tools` is `margrave.actions`, with `ActionSpec` for `ToolSpec`. `actions.call` is the one way to resolve an action; `run` is private.
- The persona key `[activities.west_marches] camp` is `paused`, and `margrave.camosur.camp_lines` is `paused_lines`. Rename the key when upgrading: a persona that keeps `camp` falls back to its sign-off lines.

### Added

- A public API: the names in `margrave.__all__` and in each listed module's `__all__`, documented in an API reference built from their docstrings.
- Type annotations, checked with mypy, and `py.typed`.
- `Table.on_failure`, called with the action's name and the exception when an action raises. The core no longer logs; the camosur adapter logs these as before.

### Fixed

- A finished expedition is not saved over, so ending one twice no longer pays its xp and bounty again.

## 0.1.0

- First release. The West Marches game moves out of camosur 0.17.0 into its own package: the SRD 5.1 rules, seeded hex map, sites, expeditions, rounds, journal and tools as a core with no dependencies, and `margrave.camosur`, the activity that plays them in an IRC channel on camosur 0.18.
- The core takes the identifier screen and the command spelling as a `TextPolicy`, and keeps campaigns behind a `Repository`; `margrave.memory.MemoryRepository` is one in memory. The adapter's repository is over camosur's store, so stored campaigns, expeditions and characters are read as before.
- The `camosur.activities` entry point is `west_marches`; the route, persona section and event tag keep that name, and the `!dnd` commands are unchanged.
