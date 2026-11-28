---
type: Open Decision
title: Legendary exclusion
description: Whether excluding PokéAPI's is_legendary and is_mythical flags is enough, given Ultra Beasts and Paradox Pokémon carry neither.
tags: [decision, exclusions]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
---

**Question:** which Pokémon count as legendary for the exclusion?

**What is known:** the [species endpoint](../pokeapi/pokemon-species-endpoint.md) flags box legendaries and sub-legendaries (Articuno, Wo-Chien, Okidogi, Type: Null, Kubfu) as `is_legendary`, and Mew-style Pokémon as `is_mythical`. Ultra Beasts (Nihilego) and Paradox Pokémon (Great Tusk, Iron Valiant) have neither flag, though they have legendary-level [base stats](../stats/base-stats.md).

**Options:**

1. Exclude only the two flags. Simple and reproducible from PokéAPI alone.
2. Also exclude Ultra Beasts and Paradox Pokémon. Needs a hand-kept list.

**Decision (2026-11-28):** option 2. Ultra Beasts and Paradox Pokémon have legendary-level stats and can't breed, so they are excluded with the flagged species. The hand-kept list is `data/excluded-species.csv`: 11 Ultra Beasts and 20 Paradox Pokémon. Both the type analysis (`analysis/excluded-species.js`) and the battle roster (`src/build_roster.py`) read it. Koraidon and Miraidon are Paradox Pokémon too, but already carry `is_legendary`.
