---
type: Game Mechanic
title: Status conditions
description: How the battle simulator gives and applies burn, paralysis, poison, sleep, freeze and confusion, and what rampage moves cost.
tags: [moves, status, simulator]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T22:30:00Z" }
sources:
  - id: bulba-status
    resource: https://bulbapedia.bulbagarden.net/wiki/Status_condition
    title: "Bulbapedia: Status condition"
  - id: bulba-outrage
    resource: https://bulbapedia.bulbagarden.net/wiki/Outrage_(move)
    title: "Bulbapedia: Outrage (move)"
  - id: showdown-conditions
    resource: https://github.com/smogon/pokemon-showdown/blob/master/data/conditions.ts
    title: "Pokémon Showdown: data/conditions.ts (sleep, freeze, confusion and rampage counters)"
---

The simulator never uses status moves such as Toxic or Will-O-Wisp. A Pokémon can still get a status in two ways: from a damaging move's secondary effect (Flamethrower's 10% burn, Nuzzle's certain paralysis), or by confusing itself at the end of a rampage.

# Rules (Gen 9)

| Condition | Effect |
|---|---|
| Burn | Physical damage halved. Loses 1/16 max HP each turn. |
| Paralysis | Speed halved. 25% chance to lose each turn. |
| Poison | Loses 1/8 max HP each turn. |
| Bad poison | Loses n/16 max HP, with n = 1, 2, 3... rising each turn (Poison Fang, Malignant Chain). |
| Sleep | Loses 1–3 turns, then wakes and moves. |
| Freeze | 20% chance to thaw each turn. A move with the defrost flag (Scald, Flare Blitz, Sacred Fire...) thaws the user. |
| Confusion | Lasts 2–5 turns. On the last it snaps out and moves. On each turn before that, a 1 in 3 chance to hit itself with a 40-power typeless physical hit instead. |

These follow Bulbapedia.[^bulba-status] The sleep and confusion counters follow Showdown's code, which counts the turn the Pokémon wakes or snaps out.[^showdown-conditions]

- A secondary effect happens only if the hit lands and the target survives it.
- A Pokémon with a status can't get a second one. Confusion is separate and can come on top of one.
- Tri Attack (20%) burns, paralyses or freezes, and Dire Claw (50%) poisons, paralyses or puts to sleep, each picked at random. `move_info.ailments` lists a move's possible statuses.
- Type immunities are listed in [status immunities](../types/status-immunities.md).
- Ability effects are in `src/abilities.py`: immunities (Limber, Insomnia, Water Veil, Own Tempo...), Guts, Marvel Scale, Quick Feet, Magic Guard, Shield Dust, Sheer Force, Serene Grace, Early Bird, Poison Heal, Shed Skin, Comatose and Purifying Salt.

# Rampage moves

Thrash, Petal Dance, Outrage and Raging Fury attack for 2–3 turns, and then the user is confused.[^bulba-outrage] If a turn is lost or the move misses, the rampage ends early, and the user is not confused.

When choosing its moves, the simulator gives a rampage move 5/6 of its expected damage, so Outrage (120 power) is compared fairly with Dragon Claw (80):

- A rampage lasts 2.5 turns on average.
- Confusion then puts 2.5 turns at risk on average, and 1 in 3 of those is lost.
- So 2.5 / 3 ≈ 0.83 turns are lost in every 5, and the move attacks on 1 − 0.83 / 5 = 5/6 of turns.

The same 5/6 sits in the `best4` moveset score in `src/build_roster.py` and in the simulator's move choice. It is `move_info.turn_share`, next to the ½ for moves that take two turns.

This is an approximation. Under the simulator's own rules, the Pokémon keeps using the move while confused. That starts a new rampage, which can carry on past the end of the confusion and confuse the user again sooner. A long simulation of those rules gives 0.81, not 0.83. The cost of a self-hit's damage is not counted either.

# Not modelled

- Status moves, and abilities that give a status on contact (Static, Flame Body, Poison Point, Effect Spore). `abilities.NOT_MODELLED` lists the rest.
- Gen 8–9 moves have no secondary-effect data in PokéAPI. `move_info` adds the status effects of nine of them by hand (Axe Kick, Mortal Spin, Barb Barrage...).
