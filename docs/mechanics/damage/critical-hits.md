---
type: Game Mechanic
title: Critical hits
description: A random 1.5× hit whose chance rises with crit stage, and which ignores some defensive boosts.
tags: [damage, randomness]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-crit
    resource: https://bulbapedia.bulbagarden.net/wiki/Critical_hit
    title: "Bulbapedia: Critical hit"
  - id: smogon-gen56
    resource: https://github.com/smogon/damage-calc/blob/master/calc/src/mechanics/gen56.ts
    title: "Smogon damage-calc: gen56.ts"
    author: "team:smogon"
---

A critical hit multiplies damage by 1.5 (Gen 6+; it was 2 before).[^smogon-gen56] It is the `Critical` term in the [damage formula](damage-formula.md).

| Crit stage | Chance (Gen 7+) |
|---|---|
| 0 | 1/24 |
| +1 (high-crit moves like Slash) | 1/8 |
| +2 | 1/2 |
| +3 or more | Always |

Critical hits ignore the attacker's negative [stat stages](../stats/stat-stages.md) and the target's positive ones, and ignore Reflect and Light Screen.[^bulba-crit]

# Why it matters for ranking

With the random roll, crits are the main source of luck to simulate in the Monte Carlo method. At 1/24 they decide close calls, not lopsided matchups.

[^smogon-gen56]: Smogon damage-calc: gen56.ts
[^bulba-crit]: Bulbapedia: Critical hit
