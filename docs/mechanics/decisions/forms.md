---
type: Open Decision
title: Forms
description: Which alternate forms (regional, Mega, Gigantamax and others) count as separate Pokémon.
tags: [decision, data]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
---

**Question:** which entries from the [Pokémon endpoint](../pokeapi/pokemon-endpoint.md) count?

**What is known:** `/pokemon` lists alternate forms (Megas, regional forms, Gigantamax) as separate entries with their own types and stats. Megas and Gigantamax don't exist in Gen 9.

**Options:**

1. Default forms only.
2. Default forms plus regional forms that exist in Gen 9 (e.g. Alolan, Galarian, Paldean), since they have different types.
