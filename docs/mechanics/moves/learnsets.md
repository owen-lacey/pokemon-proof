---
type: Game Mechanic
title: Learnsets
description: How a Pokémon learns moves (level-up, TM, egg, tutor) and how to read Gen 9 learnsets from PokéAPI.
tags: [moves, phase-4, data]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: pokeapi-docs
    resource: https://pokeapi.co/docs/v2#pokemon
    title: "PokéAPI docs: Pokémon"
---

A Pokémon learns moves by:

| Method | PokéAPI `move_learn_method` | In scope |
|---|---|---|
| Level-up | `level-up` | Yes, at any level |
| TM | `machine` | Yes |
| Egg move | `egg` | Yes |
| Tutor | `tutor` | Yes |

Learnsets are in the [pokemon endpoint](../pokeapi/pokemon-endpoint.md) under `moves[].version_group_details[]`. Filter to `version_group.name === "scarlet-violet"` for Gen 9.[^pokeapi-docs]

Pokémon not in Scarlet/Violet have no `scarlet-violet` entries, so a Gen 9-only moveset analysis drops them. Check how many Pokémon of each type that removes.

# Why it matters for ranking

A type's attacking value in phase 4 depends on its best STAB move and the [coverage](coverage.md) its members learn. Which learn methods count changes the answer. Decision (2026-11-28): all four count. The battle roster's `best4` moveset picks from every move a Pokémon learns in its chosen game by any of these methods, level-up moves above level 50 included (`learnset` in `src/build_roster.sql`).

[^pokeapi-docs]: PokéAPI docs: Pokémon
