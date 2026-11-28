---
type: Analysis Plan
title: Scope phases
description: The five phases of the analysis, from single types to individual Pokémon, and which mechanics each one models.
tags: [analysis, plan]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: claude-md
    resource: https://github.com/owen-lacey/pokemon-proof/blob/main/CLAUDE.md
    title: Project guide (CLAUDE.md)
---

The phases run in this order, and each is ranked by both the Monte Carlo and matrix methods.[^claude-md] Legendary Pokémon are excluded at every phase (see the [legendary exclusion decision](../decisions/legendary-exclusion.md)).

| Phase | Ranks | Models | Leaves out |
|---|---|---|---|
| 1. Single types | 18 types | [Type chart](../types/type-chart.md), [STAB](../damage/stab.md) as a constant on attack | Stats, moves, abilities, items |
| 2. Dual types | Type pairs | [Dual types](../types/dual-types.md), two STAB types on attack | As above |
| 3. Stat weighting | Types | Average [base stats](../stats/base-stats.md) per type through the [stat formula](../stats/stat-formula.md) with a fixed spread | Individual spreads, items |
| 4. Movesets | Types | Gen 9 [learnsets](../moves/learnsets.md), [expected power](../moves/expected-power.md), [coverage](../moves/coverage.md) | Held items, weather, terrain, doubles |
| 5. Individual Pokémon | Pokémon | Each Pokémon's own types, base stats and moveset | Held items, weather, terrain, doubles |

Optional extras that could fold into phases 4–5: [abilities](../abilities/immunity-abilities.md), [type traits](../types/type-traits.md), [Terastallization](../types/terastallization.md).

The open choices that affect every phase are in [decisions](../decisions/).

[^claude-md]: Project guide (CLAUDE.md)
