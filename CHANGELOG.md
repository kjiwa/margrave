# Changelog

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
