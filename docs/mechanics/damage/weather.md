---
type: Game Mechanic
title: Weather
description: Rain and sun boost or weaken Water and Fire moves; sand and snow boost Rock and Ice defences.
tags: [damage, field]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: smogon-gen56
    resource: https://github.com/smogon/damage-calc/blob/master/calc/src/mechanics/gen56.ts
    title: "Smogon damage-calc: gen56.ts"
    author: "team:smogon"
  - id: bulba-type
    resource: https://bulbapedia.bulbagarden.net/wiki/Type
    title: "Bulbapedia: Type"
---

The `Weather` term in the [damage formula](damage-formula.md):[^smogon-gen56]

| Weather | Water moves | Fire moves |
|---|---|---|
| Rain | 1.5× | 0.5× |
| Sun | 0.5× | 1.5× |
| None, sand, snow | 1× | 1× |

Sand and snow also give type-based boosts, listed in [type traits](../types/type-traits.md):[^bulba-type]

- **Sandstorm:** Rock-types get Sp. Def ×1.5. It damages every Pokémon that isn't Rock, Ground or Steel by 1/16 max HP each turn.
- **Snow (Gen 9):** Ice-types get Defense ×1.5. No damage.

# Why it matters for ranking

Weather only applies while a Pokémon or move sets it up. Leave it out unless the simulation models setting weather; otherwise it favours Water, Fire, Rock and Ice for reasons outside the type itself.

[^smogon-gen56]: Smogon damage-calc: gen56.ts
[^bulba-type]: Bulbapedia: Type
