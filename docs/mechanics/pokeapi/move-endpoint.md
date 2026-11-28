---
type: API Endpoint
title: PokéAPI move endpoint
description: "/move/{name}: a move's power, accuracy, PP, priority, category and type."
resource: https://pokeapi.co/api/v2/move/{name}
tags: [pokeapi, moves, phase-4]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: pokeapi-docs
    resource: https://pokeapi.co/docs/v2#moves
    title: "PokéAPI docs: Moves"
---

# Schema

| Field | Meaning |
|---|---|
| `power` | Base power; null for status and variable-power moves |
| `accuracy` | Percent; null if it never misses |
| `pp` | Uses |
| `priority` | −7 to +5 |
| `damage_class.name` | `physical`, `special` or `status` |
| `type.name` | The move's type |

What these mean in battle: [move properties](../moves/move-properties.md).[^pokeapi-docs]

[^pokeapi-docs]: PokéAPI docs: Moves
