---
type: Game Mechanic
title: Immunity abilities
description: Abilities that make a Pokémon immune to one type, often with a bonus when hit by it.
tags: [abilities, types, phase-4]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-ability
    resource: https://bulbapedia.bulbagarden.net/wiki/Ability
    title: "Bulbapedia: Ability"
---

Every Pokémon has one ability, chosen from its species' one or two regular abilities or its hidden ability. Abilities belong to species, not types.[^bulba-ability] These ones add an immunity the [type chart](../types/type-chart.md) doesn't show:

| Ability | Immune to | Bonus when hit |
|---|---|---|
| Levitate | Ground | None |
| Flash Fire | Fire | Fire moves 1.5× stronger |
| Well-Baked Body | Fire | Defense +2 |
| Water Absorb | Water | Heals 1/4 HP |
| Storm Drain | Water | Sp. Atk +1 |
| Dry Skin | Water | Heals 1/4 HP; takes 1.25× from Fire |
| Volt Absorb | Electric | Heals 1/4 HP |
| Lightning Rod | Electric | Sp. Atk +1 |
| Motor Drive | Electric | Speed +1 |
| Sap Sipper | Grass | Attack +1 |
| Earth Eater | Ground | Heals 1/4 HP |
| Wonder Guard | Everything except super-effective hits | Only Shedinja has it |

Abilities are listed per Pokémon in the [pokemon endpoint](../pokeapi/pokemon-endpoint.md) (`abilities[]`). `/ability/{name}` describes the effect only in English text, so this table has to be coded by hand.

# Why it matters for ranking

This is the clearest case of "the chart says one thing, the Pokémon does another". Levitate is the main one: Rotom, Bronzong, Weezing, Hydreigon and Flygon lose a Ground weakness or neutrality the chart says they have. One way to fold it into a type ranking is: for each type, the share of its Pokémon whose ability removes a weakness or adds an immunity. The brief doesn't mention abilities, so this is probably a footnote, not a modelling phase.

[^bulba-ability]: Bulbapedia: Ability
