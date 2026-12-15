# Changelog

## 0.1.0

- First release. The West Marches game moves out of camosur 0.17.0 into its own package: the SRD 5.1 rules, seeded hex map, sites, expeditions, rounds, journal and tools as a core with no dependencies, and `margrave.camosur`, the activity that plays them in an IRC channel on camosur 0.18.
- The core takes the identifier screen and the command spelling as a `TextPolicy`, and keeps campaigns behind a `Repository`; `margrave.memory.MemoryRepository` is one in memory. The adapter's repository is over camosur's store, so stored campaigns, expeditions and characters are read as before.
- The `camosur.activities` entry point is `west_marches`; the route, persona section and event tag keep that name, and the `!dnd` commands are unchanged.
