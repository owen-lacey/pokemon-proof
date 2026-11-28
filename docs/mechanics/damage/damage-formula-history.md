---
type: Game Mechanic
title: Damage formula history
description: How the damage formula worked in Gen 1–4, and what changed in Gen 5 and Gen 6.
tags: [damage, history]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: smogon-gen12
    resource: https://github.com/smogon/damage-calc/blob/master/calc/src/mechanics/gen12.ts
    title: "Smogon damage-calc: gen12.ts"
    author: "team:smogon"
  - id: smogon-gen3
    resource: https://github.com/smogon/damage-calc/blob/master/calc/src/mechanics/gen3.ts
    title: "Smogon damage-calc: gen3.ts"
    author: "team:smogon"
  - id: smogon-gen4
    resource: https://github.com/smogon/damage-calc/blob/master/calc/src/mechanics/gen4.ts
    title: "Smogon damage-calc: gen4.ts"
    author: "team:smogon"
  - id: smogon-gen56
    resource: https://github.com/smogon/damage-calc/blob/master/calc/src/mechanics/gen56.ts
    title: "Smogon damage-calc: gen56.ts"
    author: "team:smogon"
  - id: smogon-util
    resource: https://github.com/smogon/damage-calc/blob/master/calc/src/mechanics/util.ts
    title: "Smogon damage-calc: util.ts"
    author: "team:smogon"
---

The inputs have hardly changed since Gen 1: level, power, attack over defence, STAB 1.5, the type multiplier and a random roll of about 85–100%. The changes are in the order the steps run, how they round, and a few values. The current form is the [damage formula](damage-formula.md).

# What changed

| | Gen 1 | Gen 2 | Gen 3 | Gen 4 | Gen 5 | Gen 6+ |
|---|---|---|---|---|---|---|
| Random roll | 217–255, ÷255 | 217–255, ÷255 | 85–100% | 85–100% | 85–100% | 85–100% |
| Random applied | Last | Last | Last | Before STAB and type | Before STAB and type | Before STAB and type |
| Critical hit | Level doubled | ×2 | ×2 | ×2 (×3 with Sniper) | ×2 | ×1.5 |
| Spread move in doubles | No doubles | No doubles | ×0.5 | ×0.75 | ×0.75 | ×0.75 |
| Dual-type multiplier | Each type rounded in turn | Combined | Each type rounded in turn | Each type rounded in turn | Combined | Combined |
| Weather | None | Yes | Yes | Yes | Yes | Yes |
| Rounding | Round down each step | Round down each step | Round down each step | Round down each step | 4096ths, round to nearest | 4096ths, round to nearest |

Sources for each column are the per-generation files below. Which stat a move uses (Attack or Sp. Atk) also changed in Gen 4: see the [physical/special split](../moves/physical-special-split.md).

# Gen 1 and Gen 2

```
base   = floor( floor( floor(2 × Level / 5 + 2) × A × Power / D ) / 50 )
base   = min(base, 997) + 2
damage = base × Weather × STAB × Type × Random(217..255) / 255
```

- **Gen 1 critical hits** double the attacker's level in the first line and use the raw stats, ignoring stat stages, burn and Reflect/Light Screen.
- **Gen 2 critical hits** multiply `base` by 2 before the 997 cap. They ignore stat stages, burn and screens only when the attacker's stage is not higher than the defender's.
- If `A` or `D` is over 255, both are divided by 4 first, so very high stats wrap around. This is a quirk of 8-bit arithmetic.
- Gen 1 has no weather. Gen 2 added rain and sun with the same 1.5 and 0.5 as today.[^smogon-gen12]

# Gen 3

```
base   = floor( floor( floor(2 × Level / 5 + 2) × A × Power / D ) / 50 )
base   = base × Burn × Screens × Targets(0.5) × Weather × FlashFire + 2
damage = base × Critical(2) × HelpingHand × STAB × Type1 × Type2 × Random(85..100) / 100
```

Most modifiers now sit before the `+ 2`, and the random roll is a percentage. A spread move in doubles does half damage to each target.[^smogon-gen3]

# Gen 4

```
base   = floor( floor( floor(2 × Level / 5 + 2) × Power × A / 50 ) / D )
base   = base × Burn × Screens × Targets(0.75) × Weather × FlashFire + 2
base   = base × Critical(2) × LifeOrb
damage = base × Random(85..100) / 100 × STAB × Type1 × Type2 × Filter × ExpertBelt × TintedLens × Berry
```

Gen 4 divides by 50 before dividing by Defense. The random roll moves before STAB and type, which is where it stays.[^smogon-gen4]

# Gen 5 and later

Gen 5 turned every modifier into a 4096ths multiplier and grouped them in today's order. Gen 6 cut critical hits from 2× to 1.5×.[^smogon-gen56] [^smogon-util]

# Why it matters for ranking

Not for the numbers: the analysis uses Gen 9 only. It does show that the parts the type ranking depends on, STAB 1.5 and the type multiplier, have been in the formula from the start.

[^smogon-gen12]: Smogon damage-calc: gen12.ts
[^smogon-gen3]: Smogon damage-calc: gen3.ts
[^smogon-gen4]: Smogon damage-calc: gen4.ts
[^smogon-gen56]: Smogon damage-calc: gen56.ts
[^smogon-util]: Smogon damage-calc: util.ts
