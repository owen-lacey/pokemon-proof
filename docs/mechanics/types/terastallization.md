---
type: Game Mechanic
title: Terastallization
description: Gen 9's once-per-battle change of a Pokémon's defensive type to its Tera type, with extra STAB.
tags: [types, gen-9]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-tera
    resource: https://bulbapedia.bulbagarden.net/wiki/Terastal_phenomenon
    title: "Bulbapedia: Terastal phenomenon"
---

Once per battle, a Pokémon can Terastallize into its Tera type, which can be any of the 18 types.[^bulba-tera]

- **Defence:** its types become just the Tera type. The [type chart](type-chart.md) then uses that single type.
- **Attack:** it keeps [STAB](../damage/stab.md) on its original types and gains STAB on the Tera type.
- Tera-type moves with less than 60 power are raised to 60 (not multi-hit or priority moves).

Tera types aren't in PokéAPI for wild species, because any Pokémon can have any Tera type.

# Why it matters for ranking

Terastallization makes "type" a choice in the middle of a battle, not a fixed property. It is a good reason to keep phases 1–3 on base types and treat Tera as an optional extension.

[^bulba-tera]: Bulbapedia: Terastal phenomenon
