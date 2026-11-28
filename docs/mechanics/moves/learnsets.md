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
| Level-up | `level-up` | Yes |
| TM | `machine` | Optional |
| Egg move | `egg` | Optional |
| Tutor | `tutor` | Not mentioned in the brief |

Learnsets are in the [pokemon endpoint](../pokeapi/pokemon-endpoint.md) under `moves[].version_group_details[]`. Filter to `version_group.name === "scarlet-violet"` for Gen 9.[^pokeapi-docs]

Pokémon not in Scarlet/Violet have no `scarlet-violet` entries, so a Gen 9-only moveset analysis drops them. Check how many Pokémon of each type that removes.

# Why it matters for ranking

A type's attacking value in phase 4 depends on its best STAB move and the [coverage](coverage.md) its members learn. Which learn methods count changes the answer, so pick them before running phase 4.

[^pokeapi-docs]: PokéAPI docs: Pokémon
