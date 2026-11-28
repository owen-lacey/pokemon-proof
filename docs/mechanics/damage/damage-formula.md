---
type: Game Mechanic
title: Damage formula
description: How level, power, the attack/defence ratio and each modifier combine into one damage number, as of Gen 9.
tags: [damage, phase-1, phase-3, phase-4]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: smogon-util
    resource: https://github.com/smogon/damage-calc/blob/master/calc/src/mechanics/util.ts
    title: "Smogon damage-calc: util.ts (getBaseDamage, getFinalDamage)"
    author: "team:smogon"
  - id: smogon-gen56
    resource: https://github.com/smogon/damage-calc/blob/master/calc/src/mechanics/gen56.ts
    title: "Smogon damage-calc: gen56.ts"
    author: "team:smogon"
  - id: bulba-damage
    resource: https://bulbapedia.bulbagarden.net/wiki/Damage
    title: "Bulbapedia: Damage"
---

```
base   = floor( floor( floor(2 × Level / 5 + 2) × Power × A / D ) / 50 ) + 2
damage = base × Targets × Weather × Critical × Random × STAB × Type × Burn × Other
```

This is the formula from Gen 5 onwards, with Gen 9 values.[^smogon-util] For how it got here, see [damage formula history](damage-formula-history.md).

The game stores each multiplier as a whole number of 4096ths (1.5 is 6144/4096) and rounds after each one, so results can be a point or two off a straight multiplication.[^smogon-gen56] For ranking types, the unrounded product is close enough.

| Term | Value |
|---|---|
| `Level` | Attacker's level (50 in official doubles, 100 in Smogon singles). See the [level decision](../decisions/level.md) |
| `Power` | Move's base power. See [move properties](../moves/move-properties.md) |
| `A` | Attacker's Attack (physical move) or Sp. Atk (special move), after [stat stages](../stats/stat-stages.md) |
| `D` | Target's Defense (physical) or Sp. Def (special), after stat stages |
| `Targets` | 0.75 if a spread move hits more than one target (doubles), else 1 |
| `Weather` | See [weather](weather.md) |
| `Critical` | 1.5 on a [critical hit](critical-hits.md), else 1 |
| `Random` | A random integer from 85 to 100, divided by 100 |
| `STAB` | 1.5, or 2.0 with Adaptability. See [STAB](stab.md) |
| `Type` | 0, 0.25, 0.5, 1, 2 or 4. See [type chart](../types/type-chart.md) and [dual types](../types/dual-types.md) |
| `Burn` | 0.5 if the attacker is burned and the move is physical (not with Guts or Facade), else 1 |
| `Other` | Abilities, items and screens, e.g. Life Orb 1.3, Expert Belt 1.2 on super-effective hits, Reflect 0.5[^bulba-damage] |

# Read it as two parts

1. **How hard the hit is:** level, power and the attack/defence ratio.
2. **How much the matchup multiplies it:** STAB × type effectiveness, plus situational terms.

The type analysis lives almost entirely in the second part. Doubling power or the attack/defence ratio roughly doubles damage, as does a 2× type multiplier. So a 2× matchup is worth about as much as doubling the attacker's relevant stat.

# Why it matters for ranking

- **Phase 1:** only `STAB × Type` varies between types. Everything else is a constant and can be dropped.
- **Phase 3:** `A / D` brings in average stats per type. A type with strong STAB matchups but low Sp. Atk could lose to one with worse matchups and better stats.
- **Phase 4:** `Power` and accuracy bring in what each type can actually learn.
- **Monte Carlo:** `Random` (0.85–1.00) and `Critical` are the natural sources of randomness to simulate. They decide close calls, not lopsided matchups.

[^smogon-util]: Smogon damage-calc: util.ts
[^smogon-gen56]: Smogon damage-calc: gen56.ts
[^bulba-damage]: Bulbapedia: Damage
