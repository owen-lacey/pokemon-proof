---
type: API Endpoint
title: PokéAPI Pokémon endpoint
description: "/pokemon/{id}: one Pokémon or form's types, base stats, EV yield, abilities and learnsets."
resource: https://pokeapi.co/api/v2/pokemon/{id}
tags: [pokeapi, stats, moves, abilities]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: pokeapi-docs
    resource: https://pokeapi.co/docs/v2#pokemon
    title: "PokéAPI docs: Pokémon"
---

# Schema

| Field | Meaning | Used by |
|---|---|---|
| `types[].type.name`, `types[].slot` | The Pokémon's one or two types | [Dual types](../types/dual-types.md), [STAB](../damage/stab.md) |
| `stats[].stat.name`, `stats[].base_stat` | Base stats | [Base stats](../stats/base-stats.md) |
| `stats[].effort` | EVs given when defeated | [EVs](../stats/evs.md) |
| `abilities[].ability.name`, `is_hidden`, `slot` | Possible abilities | [Immunity abilities](../abilities/immunity-abilities.md) |
| `moves[].version_group_details[]` | Learnsets: `move_learn_method`, `version_group`, `level_learned_at` | [Learnsets](../moves/learnsets.md) |

Field names are from the PokéAPI docs.[^pokeapi-docs]

# Pitfalls

- `/pokemon` lists alternate forms (Megas, regional forms, Gigantamax) as separate entries with their own types and stats. See the [forms decision](../decisions/forms.md).
- The legendary flag isn't here; it's on the [species endpoint](pokemon-species-endpoint.md).

[^pokeapi-docs]: PokéAPI docs: Pokémon
