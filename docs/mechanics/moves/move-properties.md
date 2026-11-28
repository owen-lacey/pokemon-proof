---
type: Game Mechanic
title: Move properties
description: Every move's type, category, power, accuracy, PP and priority.
tags: [moves, phase-4]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-move
    resource: https://bulbapedia.bulbagarden.net/wiki/Move
    title: "Bulbapedia: Move"
---

| Property | Meaning |
|---|---|
| **Type** | Decides [type effectiveness](../types/type-chart.md) and [STAB](../damage/stab.md) |
| **Category** | Physical (uses Attack vs Defense), special (Sp. Atk vs Sp. Def) or status (no damage). See [physical/special split](physical-special-split.md) |
| **Power** | Base power in the [damage formula](../damage/damage-formula.md). Null for status moves and for moves whose power varies (Low Kick, Gyro Ball) |
| **Accuracy** | Hit chance in percent. Null means it never misses (Aerial Ace) |
| **PP** | How many times it can be used |
| **Priority** | −7 to +5. Higher priority always moves first, whatever the speed. See [turn order](../stats/turn-order.md) |

Ranges and nulls are as of Gen 9.[^bulba-move] Multi-hit moves (Bullet Seed, 2–5 hits) list the power of a single hit. Data: [move endpoint](../pokeapi/move-endpoint.md).

# Why it matters for ranking

Phase 4 replaces "each type attacks with a generic STAB move" with each Pokémon's best real moves, so power and accuracy start to separate types. Status moves (Will-O-Wisp, Toxic, Thunder Wave) don't fit a damage model: leave them out of the simulation, or treat them as a separate topic.

[^bulba-move]: Bulbapedia: Move
