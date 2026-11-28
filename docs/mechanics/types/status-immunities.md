---
type: Game Mechanic
title: Status immunities
description: What each major status condition does and which types are immune to it.
tags: [types, status]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-status
    resource: https://bulbapedia.bulbagarden.net/wiki/Status_condition
    title: "Bulbapedia: Status condition"
---

| Status | Effect | Immune types |
|---|---|---|
| Burn | Physical damage halved; loses 1/16 max HP per turn | Fire |
| Paralysis | Speed halved; 25% chance to lose each turn | Electric (Ground to Thunder Wave) |
| Poison / Toxic | Loses 1/8 HP per turn (Toxic: 1/16, rising each turn) | Poison, Steel |
| Freeze | Can't move; 20% chance to thaw each turn | Ice |
| Sleep | Can't move for 1–3 turns | None by type (Grass avoids Spore and Sleep Powder) |

Effects and immunities are as of Gen 9.[^bulba-status] These are part of each type's [traits](type-traits.md). Burn's halving of physical damage is the `Burn` term in the [damage formula](../damage/damage-formula.md).

# Why it matters for ranking

Status moves don't fit a damage model, so a simulation of damage alone gives Fire, Electric, Poison, Steel and Ice no credit for these immunities.

[^bulba-status]: Bulbapedia: Status condition
