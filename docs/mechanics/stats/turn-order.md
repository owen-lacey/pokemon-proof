---
type: Game Mechanic
title: Turn order
description: Higher-priority moves go first, then the faster Pokémon, with ties decided at random.
tags: [stats, battle, simulation]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-stat
    resource: https://bulbapedia.bulbagarden.net/wiki/Stat
    title: "Bulbapedia: Stat"
---

1. The move with the higher priority goes first (see [move properties](../moves/move-properties.md)).
2. Within a priority bracket, the faster Pokémon goes first.[^bulba-stat]
3. Speed ties are decided at random.
4. Trick Room reverses step 2 for five turns.

# Why it matters for ranking

Speed decides who hits first, which matters a lot in a simulation with knockouts. A type-only damage matrix can't express it; the Monte Carlo method can, once phase 3 adds Speed.

[^bulba-stat]: Bulbapedia: Stat
