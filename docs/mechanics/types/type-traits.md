---
type: Game Mechanic
title: Type traits
description: Benefits a type gives that the type chart doesn't show, such as status, weather and trapping immunities.
tags: [types, phase-1]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-type
    resource: https://bulbapedia.bulbagarden.net/wiki/Type
    title: "Bulbapedia: Type (each type's page lists its traits)"
---

Some types come with benefits the [type chart](type-chart.md) doesn't show. They are fixed per type, so they belong in a type ranking even though most analyses leave them out.[^bulba-type]

| Type | Trait |
|---|---|
| Fire | Can't be burned |
| Electric | Can't be paralyzed (Gen 6+) |
| Ice | Can't be frozen; immune to Sheer Cold (Gen 7+); Defense ×1.5 in snow (Gen 9) |
| Poison | Can't be poisoned; its Toxic never misses (Gen 6+); removes Toxic Spikes when it switches in grounded |
| Steel | Can't be poisoned; no damage from sandstorm |
| Grass | Immune to powder and spore moves (Spore, Sleep Powder, Rage Powder) and Leech Seed |
| Ghost | Can't be trapped (Mean Look, Shadow Tag, Arena Trap) |
| Dark | Immune to status moves boosted by the opponent's Prankster (Gen 7+) |
| Ground | No damage from sandstorm; Electric immunity also blocks Thunder Wave |
| Rock | No damage from sandstorm; Sp. Def ×1.5 in sandstorm |
| Flying | Ungrounded: unaffected by Spikes, Toxic Spikes, Sticky Web and terrain |
| Normal, Water, Fighting, Psychic, Bug, Dragon, Fairy | None |

What the status immunities are worth is in [status immunities](status-immunities.md).

# Why it matters for ranking

- A damage-only model leaves these out. They tilt close results towards Steel, Fire and Poison (status immunities) and Ghost (escape).
- They are hard to score on the same scale as damage. A footnote, or a separate "hidden benefits" table, is probably the honest treatment.
- Weather traits (Rock in sand, Ice in snow) only apply when that [weather](../damage/weather.md) is up, so leave them out unless the simulation models weather.
- None of this is in PokéAPI as data. It has to be coded by hand.

[^bulba-type]: Bulbapedia: Type
