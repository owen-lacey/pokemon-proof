---
type: Game Mechanic
title: Effort values (EVs)
description: Per-stat training points, at most 252 per stat and 510 in total; every 4 is +1 stat at level 100.
tags: [stats, phase-3]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-ev
    resource: https://bulbapedia.bulbagarden.net/wiki/Effort_values
    title: "Bulbapedia: Effort values"
---

- Gained by defeating Pokémon (each species gives fixed EVs, `stats[].effort` in the [pokemon endpoint](../pokeapi/pokemon-endpoint.md)) or from items such as vitamins and feathers.[^bulba-ev]
- 252 maximum per stat, 510 total. Every 4 EVs is +1 stat at level 100. The usual competitive spread is 252 / 252 / 4.
- The formula hasn't changed since Gen 3. Gen 6 lowered the per-stat cap from 255 to 252.

EVs are the `EV` input to the [stat formula](stat-formula.md).

# Why it matters for ranking

EVs are a training choice open to every type equally. Fix one spread (for example 252 in the attacking stat and 252 in HP or Speed) rather than sampling.

[^bulba-ev]: Bulbapedia: Effort values
