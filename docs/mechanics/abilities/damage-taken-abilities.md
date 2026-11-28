---
type: Game Mechanic
title: Damage-taken abilities
description: Abilities that halve, cut or raise the damage a Pokémon takes from certain types or hits.
tags: [abilities, damage, phase-4]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-ability
    resource: https://bulbapedia.bulbagarden.net/wiki/Ability
    title: "Bulbapedia: Ability"
---

| Ability | Effect |
|---|---|
| Thick Fat | Fire and Ice moves do half damage |
| Heatproof | Fire moves do half damage |
| Water Bubble | Fire moves do half damage; own Water moves 2× |
| Purifying Salt | Ghost moves do half damage |
| Fluffy | Contact moves do half damage; Fire moves do 2× |
| Filter, Solid Rock, Prism Armor | Super-effective hits do 0.75× |

Effects are as of Gen 9.[^bulba-ability] These sit in the `Other` term of the [damage formula](../damage/damage-formula.md).

# Why it matters for ranking

A half-damage ability works like an extra resistance for that Pokémon. Thick Fat, for example, gives a Pokémon effective resistances to Fire and Ice that its type doesn't have. Like [immunity abilities](immunity-abilities.md), these are per species.

[^bulba-ability]: Bulbapedia: Ability
