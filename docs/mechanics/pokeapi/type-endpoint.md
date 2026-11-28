---
type: API Endpoint
title: PokéAPI type endpoint
description: "/type/{name}: the type chart as lists of types each type hits or takes 2×, ½× and 0× from."
resource: https://pokeapi.co/api/v2/type/{name}
tags: [pokeapi, types, phase-1]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: type-matrix-script
    resource: https://github.com/owen-lacey/pokemon-proof/blob/main/analysis/type-matrix.js
    title: analysis/type-matrix.js
  - id: pokeapi-type-list
    resource: https://pokeapi.co/api/v2/type?limit=50
    title: PokéAPI type list
    last_modified: "2026-11-28"
---

# Schema

| Field | Meaning |
|---|---|
| `damage_relations.double_damage_to` | Types this type hits for 2× |
| `damage_relations.half_damage_to` | Types this type hits for ½× |
| `damage_relations.no_damage_to` | Types this type can't hit |
| `damage_relations.*_from` | The same, as the defending type |
| `past_damage_relations` | Older charts. Ignore for Gen 9 |

Missing entries are 1×. The `_to` lists give a [type chart](../types/type-chart.md) row; the `_from` lists give a column. `analysis/type-matrix.js` reads `_to`.[^type-matrix-script]

# Pitfalls

`/type` also returns `stellar`, `unknown` and `shadow` (IDs 19, 10001, 10002). They are not part of the chart.[^pokeapi-type-list] List the 18 types explicitly, as `type-matrix.js` does.

[^type-matrix-script]: analysis/type-matrix.js
[^pokeapi-type-list]: PokéAPI type list
