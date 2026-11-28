---
type: API Endpoint
title: PokéAPI Pokémon species endpoint
description: "/pokemon-species/{id}: species-level data, including the is_legendary and is_mythical flags."
resource: https://pokeapi.co/api/v2/pokemon-species/{id}
tags: [pokeapi, exclusions]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: pokeapi-species-check
    resource: https://pokeapi.co/api/v2/pokemon-species/
    title: PokéAPI species responses for articuno, wo-chien, okidogi, nihilego, great-tusk, iron-valiant, mew, koraidon, type-null, cosmog, kubfu
    last_modified: "2026-11-28"
---

# Schema

| Field | Meaning |
|---|---|
| `is_legendary` | Box and sub-legendaries |
| `is_mythical` | Mythical Pokémon such as Mew |

What the flags cover, checked on 2026-11-28:[^pokeapi-species-check]

| Species | `is_legendary` | `is_mythical` |
|---|---|---|
| Articuno, Wo-Chien, Okidogi, Koraidon, Type: Null, Cosmog, Kubfu | true | false |
| Mew | false | true |
| Nihilego (Ultra Beast), Great Tusk, Iron Valiant (Paradox) | false | false |

Used by the [legendary exclusion decision](../decisions/legendary-exclusion.md).

[^pokeapi-species-check]: PokéAPI species responses
