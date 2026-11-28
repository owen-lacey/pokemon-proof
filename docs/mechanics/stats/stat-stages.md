---
type: Game Mechanic
title: Stat stages
description: In-battle boosts and drops from −6 to +6, multiplying a stat from 0.25× to 4×.
tags: [stats, battle]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: smogon-gen4
    resource: https://github.com/smogon/damage-calc/blob/master/calc/src/mechanics/gen4.ts
    title: "Smogon damage-calc: gen4.ts (getSimpleModifiedStat)"
    author: "team:smogon"
---

Moves like Swords Dance change stats by stages, from −6 to +6:

| Stage | −6 | −2 | −1 | 0 | +1 | +2 | +6 |
|---|---|---|---|---|---|---|---|
| Multiplier | 2/8 | 2/4 | 2/3 | 1 | 1.5 | 2 | 4 |

Formula: `(2 + n) / 2` for boosts, `2 / (2 − n)` for drops.[^smogon-gen4] Accuracy and evasion use `(3 + n) / 3` instead.

Stages apply to `A` and `D` in the [damage formula](../damage/damage-formula.md). [Critical hits](../damage/critical-hits.md) ignore some of them.

# Why it matters for ranking

A simulation that only trades attacks never changes stages. Leave them out unless set-up moves are modelled.

[^smogon-gen4]: Smogon damage-calc: gen4.ts
