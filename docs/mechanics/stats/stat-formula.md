---
type: Game Mechanic
title: Stat formula
description: How base stat, IV, EV, nature and level combine into a Pokémon's actual HP and other stats.
tags: [stats, phase-3]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-stat
    resource: https://bulbapedia.bulbagarden.net/wiki/Stat
    title: "Bulbapedia: Stat"
---

```
HP    = floor( (2 × Base + IV + floor(EV / 4)) × Level / 100 ) + Level + 10
Other = floor( ( floor( (2 × Base + IV + floor(EV / 4)) × Level / 100 ) + 5 ) × Nature )
```

The formulas take four inputs and the level.[^bulba-stat]

| Input | Range | Set by | Varies between |
|---|---|---|---|
| [Base stat](base-stats.md) | 1–255 | Species | Species only |
| [IV](ivs.md) | 0–31 per stat | Random at birth | Individual Pokémon |
| [EV](evs.md) | 0–252 per stat, 510 total | Training | Individual Pokémon |
| [Nature](natures.md) | ×0.9, ×1.0 or ×1.1 | Random at birth, changeable with Mints | Individual Pokémon |

Worked example, Garchomp (base Speed 102), level 100, 31 IVs, 252 EVs, Jolly (+Speed):
`floor((floor((204 + 31 + 63) × 100 / 100) + 5) × 1.1) = floor(303 × 1.1) = 333`.

Shedinja's HP is always 1.

# Why it matters for ranking

Only base stats differ by type. IVs, EVs and natures are choices every type can make equally, so fix them, don't sample them. In phase 3, put each type's average base stats through this formula with one fixed spread (for example 31 IVs, 252/252 EVs in the relevant stats, a neutral or boosting nature) so every type is compared on equal terms. The result feeds `A` and `D` in the [damage formula](../damage/damage-formula.md).

[^bulba-stat]: Bulbapedia: Stat
