---
type: Game Mechanic
title: Base stats
description: The six per-species stats (HP, Attack, Defense, Sp. Atk, Sp. Def, Speed); the only stat input that differs by type.
tags: [stats, phase-3]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-stat
    resource: https://bulbapedia.bulbagarden.net/wiki/Stat
    title: "Bulbapedia: Stat"
---

Every Pokémon has six stats: HP, Attack, Defense, Special Attack, Special Defense, Speed. A species has a fixed base stat for each, from 1 to 255.[^bulba-stat] The actual stat also depends on [IVs](ivs.md), [EVs](evs.md), [nature](natures.md) and level, through the [stat formula](stat-formula.md).

The sum of the six is the **base stat total** (BST), a rough measure of overall strength. Box legendaries are around 670–720; most fully evolved non-legendaries are 450–600.

Gen 1 had a single Special stat used for both special attack and special defence. Gen 2 split it into Sp. Atk and Sp. Def.

Base stats come from the [pokemon endpoint](../pokeapi/pokemon-endpoint.md) (`stats[].base_stat`).

# Why it matters for ranking

Base stats are the only part of a stat fixed by species, so they are what "average stats per type" means in phase 3. [Dual-type](../types/dual-types.md) Pokémon belong to two types: decide whether to count them in both averages, or only in phase 2's dual-type groups.

[^bulba-stat]: Bulbapedia: Stat
