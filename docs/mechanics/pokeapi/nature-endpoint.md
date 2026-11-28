---
type: API Endpoint
title: PokéAPI nature endpoint
description: "/nature/{name}: which stat a nature raises and which it lowers."
resource: https://pokeapi.co/api/v2/nature/{name}
tags: [pokeapi, stats, phase-3]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: pokeapi-docs
    resource: https://pokeapi.co/docs/v2#natures
    title: "PokéAPI docs: Natures"
---

# Schema

| Field | Meaning |
|---|---|
| `increased_stat` | Stat raised by 10%; null for neutral natures |
| `decreased_stat` | Stat lowered by 10%; null for neutral natures |

See [natures](../stats/natures.md).[^pokeapi-docs]

[^pokeapi-docs]: PokéAPI docs: Natures
