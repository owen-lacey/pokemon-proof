---
type: Game Mechanic
title: STAB (same-type attack bonus)
description: A damaging move that matches one of the user's own types does 1.5× damage.
tags: [damage, types, phase-1]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-stab
    resource: https://bulbapedia.bulbagarden.net/wiki/Same-type_attack_bonus
    title: "Bulbapedia: Same-type attack bonus"
  - id: bulba-tera
    resource: https://bulbapedia.bulbagarden.net/wiki/Terastal_phenomenon
    title: "Bulbapedia: Terastal phenomenon"
---

When a Pokémon uses a damaging move that matches one of its own types, the move does **1.5×** damage.[^bulba-stab]

- A Fire-type using Flamethrower gets 1.5×. A Water-type using Flamethrower does not.
- A [dual-type](../types/dual-types.md) Pokémon gets STAB on moves of either type.
- STAB multiplies with type effectiveness. A STAB super-effective hit is 1.5 × 2 = 3×; on a 4× weakness it is 6×.
- STAB applies only to the user's type. The target's type doesn't matter.

# Modifiers

| Case | Multiplier |
|---|---|
| Normal STAB | 1.5 |
| Adaptability ability | 2.0 |
| Terastallized into one of its original types | 2.0 |
| Terastallized into a new type: moves of the Tera type | 1.5 |
| Terastallized into a new type: moves of its original types | 1.5 (kept) |
| Terastallized into an original type, with Adaptability | 2.25 |

The Tera rows are explained in [Terastallization](../types/terastallization.md).[^bulba-tera]

# Why it matters for ranking

STAB is why a type's attacking value is mostly its *own* moves. In the type-only model, assume each type attacks with STAB moves of its own type, so the 1.5 is a constant factor. It changes the ranking only once something isn't STAB: [coverage](../moves/coverage.md) moves in phase 4, where a Pokémon uses moves outside its types.

STAB isn't stored in PokéAPI. Compare the move's `type` ([move endpoint](../pokeapi/move-endpoint.md)) with the Pokémon's `types` ([pokemon endpoint](../pokeapi/pokemon-endpoint.md)).

[^bulba-stab]: Bulbapedia: Same-type attack bonus
[^bulba-tera]: Bulbapedia: Terastal phenomenon
