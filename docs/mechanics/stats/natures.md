---
type: Game Mechanic
title: Natures
description: 25 natures; 20 raise one stat by 10% and lower another by 10%, 5 are neutral.
tags: [stats, phase-3]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-nature
    resource: https://bulbapedia.bulbagarden.net/wiki/Nature
    title: "Bulbapedia: Nature"
---

- 25 natures. 20 raise one stat by 10% and lower another by 10%; 5 are neutral (Hardy, Docile, Serious, Bashful, Quirky).[^bulba-nature]
- Natures never affect HP.
- Mints (Gen 8+) change a Pokémon's stat effect to that of another nature.

The nature is the `Nature` multiplier in the [stat formula](stat-formula.md). Data: [nature endpoint](../pokeapi/nature-endpoint.md).

# Why it matters for ranking

Like [IVs](ivs.md) and [EVs](evs.md), natures are open to every type. Fix one (neutral, or +10% to the attacking stat) for all types.

[^bulba-nature]: Bulbapedia: Nature
