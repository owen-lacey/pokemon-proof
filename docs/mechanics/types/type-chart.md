---
type: Game Mechanic
title: Type chart
description: The 18×18 table of 2×, 1×, ½× and 0× multipliers for each attacking type against each defending type.
tags: [types, phase-1]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: type-matrix
    resource: https://github.com/owen-lacey/pokemon-proof/blob/main/.post-lab/outputs/tm4x7r2k/matrix.csv
    title: Single-type effectiveness matrix (board cell tm4x7r2k)
    author: "process:analysis/type-matrix.js"
  - id: bulba-type
    resource: https://bulbapedia.bulbagarden.net/wiki/Type
    title: "Bulbapedia: Type"
---

Every move has one type. Every Pokémon has one or two types. The type chart gives a multiplier for each attacking type against each defending type:

| Multiplier | Game text | Meaning |
|---|---|---|
| 2 | "It's super effective!" | Weakness |
| 1 | (none) | Neutral |
| 0.5 | "It's not very effective…" | Resistance |
| 0 | "It doesn't affect…" | Immunity |

There are 18 types. The chart has been unchanged since Gen 6, which added Fairy and removed Steel's resistances to Ghost and Dark.[^bulba-type] For a Pokémon with two types, see [dual types](dual-types.md).

# The chart in numbers

"Hits SE" is how many of the 18 types the type's moves hit for 2×; "weak to" is how many attacking types hit it for 2×.[^type-matrix] The matrix comes from [PokéAPI's type endpoint](../pokeapi/type-endpoint.md).

| Type | Hits SE | Resisted by | Can't hit | Weak to | Resists | Immune to |
|---|---|---|---|---|---|---|
| Normal | 0 | 2 | 1 | 1 | 0 | 1 |
| Fire | 4 | 4 | 0 | 3 | 6 | 0 |
| Water | 3 | 3 | 0 | 2 | 4 | 0 |
| Electric | 2 | 3 | 1 | 1 | 3 | 0 |
| Grass | 3 | 7 | 0 | 5 | 4 | 0 |
| Ice | 4 | 4 | 0 | 4 | 1 | 0 |
| Fighting | 5 | 5 | 1 | 3 | 3 | 0 |
| Poison | 2 | 4 | 1 | 2 | 5 | 0 |
| Ground | 5 | 2 | 1 | 3 | 2 | 1 |
| Flying | 3 | 3 | 0 | 3 | 3 | 1 |
| Psychic | 2 | 2 | 1 | 3 | 2 | 0 |
| Bug | 3 | 7 | 0 | 3 | 3 | 0 |
| Rock | 4 | 3 | 0 | 5 | 4 | 0 |
| Ghost | 2 | 1 | 1 | 2 | 2 | 2 |
| Dragon | 1 | 1 | 1 | 3 | 4 | 0 |
| Dark | 2 | 3 | 0 | 3 | 2 | 1 |
| Steel | 3 | 4 | 0 | 3 | 10 | 1 |
| Fairy | 3 | 3 | 0 | 2 | 3 | 1 |

Things the table already shows:

- **Steel** is the best defender by a distance: 10 resistances and an immunity (Poison).
- **Fighting** and **Ground** hit the most types super-effectively (5 each).
- **Grass** and **Bug** are resisted by 7 types each, the most of any attacker.
- **Normal** hits nothing super-effectively. It is the only type that can't, and it can't touch Ghost.
- **Ghost** has two immunities (Normal, Fighting). No other type has more than one.
- **Dragon** hits only Dragon super-effectively, but only Steel resists it and only Fairy is immune.

# Ways the chart can be bypassed

These change effective matchups without changing the chart:

- **Ground immunity through Flying or Levitate.** "Ungrounded" Pokémon ignore Ground moves. See [immunity abilities](../abilities/immunity-abilities.md).
- **Scrappy and Mind's Eye** let Normal and Fighting moves hit Ghost. See [damage-dealt abilities](../abilities/damage-dealt-abilities.md).
- **Freeze-Dry** is an Ice move that is super-effective on Water. Thousand Arrows (a legendary's move) hits Flying.
- **[Terastallization](terastallization.md)** replaces a Pokémon's defensive types with its Tera type for the rest of the battle.

# Why it matters for ranking

This is the whole of scope phase 1. The matrix method sums rows (attack) and columns (defence). The asymmetries above are why the scoring must weight attack as well as defence: on defence alone, Steel wins easily.

[^type-matrix]: Single-type effectiveness matrix (board cell tm4x7r2k)
[^bulba-type]: Bulbapedia: Type
