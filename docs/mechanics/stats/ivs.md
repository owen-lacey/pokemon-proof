---
type: Game Mechanic
title: Individual values (IVs)
description: Per-stat 0–31 values fixed at birth that add up to 31 to a stat at level 100.
tags: [stats, phase-3]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
sources:
  - id: bulba-iv
    resource: https://bulbapedia.bulbagarden.net/wiki/Individual_values
    title: "Bulbapedia: Individual values"
---

- 0–31 per stat, set at random when the Pokémon is generated. At level 100 a 31-IV Pokémon has up to 31 more in that stat than a 0-IV one; at level 50, up to 15 more.[^bulba-iv]
- Competitive Pokémon have 31 in every stat they use. Hyper Training (Bottle Caps, level 50+) sets an IV to 31 in Scarlet/Violet.
- Sometimes 0 is deliberate: 0 Attack on special attackers (less damage from Foul Play and confusion), 0 Speed for Trick Room.

IVs are the `IV` input to the [stat formula](stat-formula.md).

# Why it matters for ranking

IVs vary by individual, not by type. Fix them at 31 for every type rather than sampling them.

[^bulba-iv]: Bulbapedia: Individual values
