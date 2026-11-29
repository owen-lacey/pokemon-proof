---
type: Game Mechanic
title: Stat-changing moves
description: How damaging moves that raise or lower stats (Draco Meteor, Close Combat, Icy Wind) and moves that use a different stat (Foul Play, Body Press, Psyshock) work in the battle simulator and the best4 moveset score.
tags: [moves, stats, simulator]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T23:50:00Z" }
sources:
  - id: bulba-stat-modifier
    resource: https://bulbapedia.bulbagarden.net/wiki/Stat_modifier
    title: "Bulbapedia: Stat modifier"
  - id: bulba-sheer-force
    resource: https://bulbapedia.bulbagarden.net/wiki/Sheer_Force_(Ability)
    title: "Bulbapedia: Sheer Force (Ability)"
  - id: bulba-foul-play
    resource: https://bulbapedia.bulbagarden.net/wiki/Foul_Play_(move)
    title: "Bulbapedia: Foul Play (move)"
  - id: bulba-body-press
    resource: https://bulbapedia.bulbagarden.net/wiki/Body_Press_(move)
    title: "Bulbapedia: Body Press (move)"
  - id: bulba-psyshock
    resource: https://bulbapedia.bulbagarden.net/wiki/Psyshock_(move)
    title: "Bulbapedia: Psyshock (move)"
  - id: pokeapi-meta
    resource: https://github.com/PokeAPI/pokeapi/blob/master/data/v2/csv/move_meta_stat_changes.csv
    title: "PokéAPI: move_meta_stat_changes.csv"
---

Many damaging moves change a stat stage after they hit. The simulator only uses damaging moves, so this page covers those. Status moves such as Swords Dance are still never used.

# Rules (Gen 9)

- **Drops on the user** happen once the hit lands, every time: Draco Meteor, Overheat and Leaf Storm (Sp. Atk −2), Close Combat (Defence and Sp. Def −1), Superpower (Attack and Defence −1).
- **Raises for the user** happen once the hit lands: Flame Charge (Speed +1), Power-Up Punch (Attack +1), Meteor Mash (20% Attack +1).
- **Drops on the foe** happen once the hit lands and the foe survives: Icy Wind (Speed −1), Crunch (20% Defence −1).

Stages work as in [stat stages](../stats/stat-stages.md).[^bulba-stat-modifier] Abilities change them:

- Serene Grace doubles the chance.
- Sheer Force removes the foe's drops and the user's raises, and the move gets ×1.3. The user's own drops still happen.[^bulba-sheer-force]
- Shield Dust blocks drops from the foe's moves.
- Clear Body, Hyper Cutter, Mirror Armor, Defiant and Competitive react to the foe's drops. Contrary and Simple apply to every change.

# Data

PokéAPI lists each move's changes in `move_meta_stat_changes` and who gets them in `move_meta.meta_category_id`: 6 lowers the foe's stats, 7 changes the user's.[^pokeapi-meta] Gen 9 moves with no `move_meta` row (Armor Cannon, Spin Out, Make It Rain, Lumina Crash...) get their target from a hand-written list in `src/build_roster.sql`. `move_info` holds the result in three columns:

- `stat_changes`: stages for Attack, Defence, Sp. Atk, Sp. Def and Speed. Draco Meteor is `[0, 0, -2, 0, 0]`. Accuracy and evasion are left out.
- `stat_target`: `user` or `foe`.
- `stat_chance`: the % chance.

# Choosing a move

The simulator picks a move at the start of every turn, so after Draco Meteor a Pokémon can switch to a move that now hits harder. Only battles where a stat stage or status changed since the last choice are recomputed, which costs about 20% more time than choosing once. A Pokémon that is charging, recharging or mid-rampage keeps its move.

The best4 score can't see turns. A move that lowers the user's own attacking stat is scored at the average multiplier over three uses in a row. For Draco Meteor (−2 Sp. Atk) that is (1 + ½ + ⅓) / 3 ≈ 0.61. With Simple, the drop doubles. With Contrary, it becomes a raise and the move isn't marked down.

# Moves that use a different stat

- **Foul Play** uses the target's Attack and its stages.[^bulba-foul-play] In the best4 score the foe is unknown, so it uses the roster's mean level-50 Attack (94).
- **Body Press** uses the user's Defence and its Defence stages as its attacking stat.[^bulba-body-press]
- **Psyshock, Psystrike and Secret Sword** are special but hit the target's Defence.[^bulba-psyshock]

Critical hits ignore the attacking stat's drops and the defending stat's raises, whichever stats those are. These are `move_info.attack_stat`, `attack_stat_of_target` and `defense_stat`, keyed on PokéAPI effect ids 298, 466 and 283.

# Not modelled

- Status moves (Swords Dance, Calm Mind, Shell Smash).
- Accuracy and evasion changes (Mud-Slap, Leaf Tornado).
- Mold Breaker ignoring the target's Clear Body or Contrary when its move lowers a stat.
- Syrup Bomb lowers Speed once, not on each of three turns. Electro Shot raises Sp. Atk when it hits, not on its charging turn. Tera Blast's drop needs Terastallizing and is left out.
