-- Builds the level-50 battle roster from the raw PokéAPI tables.
-- Run with: .venv/bin/python src/build_roster.py
--
-- Assumptions (see README / write-up):
--   * Non-legendary, non-mythical species, default form only. Ultra Beasts
--     and Paradox Pokémon (data/excluded-species.csv) are excluded too.
--   * Each Pokémon uses the level-up moveset from the most recent
--     main-series game it appears in (spin-offs with different battle
--     systems are skipped). If it only appears in a spin-off, that is used.
--   * Level 50, IVs 31, EVs 0, neutral nature.

------------------------------------------------------------------------
-- Games we take movesets from
------------------------------------------------------------------------
CREATE OR REPLACE TABLE game_choice AS
SELECT id AS version_group_id, identifier, "order" AS release_order,
       identifier NOT IN (
           'legends-arceus', 'legends-za', 'mega-dimension',
           'lets-go-pikachu-lets-go-eevee', 'colosseum', 'xd',
           'red-green-japan', 'blue-japan'
       ) AS is_main_series
FROM version_groups;

------------------------------------------------------------------------
-- Moves: battle-relevant properties and how the simulator treats them
------------------------------------------------------------------------
CREATE OR REPLACE TABLE move_info AS
SELECT
    m.id                         AS move_id,
    m.identifier                 AS move,
    m.type_id,
    dc.identifier                AS damage_class,            -- physical / special / status
    m.power,
    coalesce(m.accuracy, 101)    AS accuracy,                -- NULL = never misses
    m.priority,
    -- Expected number of hits. 2-5 hit moves follow the game's odds
    -- (35/35/15/15 %, mean 3.1). Triple Kick/Axel escalate 1x,2x,3x power.
    CASE WHEN m.effect_id = 105 THEN 6.0
         WHEN mm.min_hits = 2 AND mm.max_hits = 5 THEN 3.1
         ELSE coalesce(mm.max_hits, 1) END                     AS hit_mult,
    coalesce(mm.min_hits, 1)     AS min_hits,
    coalesce(mm.max_hits, 1)     AS max_hits,
    m.effect_id = 105            AS escalating_hits,
    coalesce(mm.drain, 0)        AS drain,                     -- +% heal, -% recoil
    coalesce(mm.crit_rate, 0)    AS crit_stage,
    m.effect_id = 486            AS always_crit,
    CASE
        WHEN m.power IS NULL OR dc.identifier = 'status' THEN 'no_damage'
        -- fixed/variable-damage moves have no listed power; not modelled
        WHEN m.effect_id IN (
            8,    -- user faints (Explosion, Self-Destruct)
            9,    -- target must be asleep (Dream Eater)
            93,   -- user must be asleep (Snore)
            149,  -- hits two turns later (Future Sight, Doom Desire)
            159,  -- first turn only (Fake Out)
            247,  -- needs all other moves used first (Last Resort)
            293,  -- target must share a type (Synchronoise)
            339,  -- needs a berry (Belch)
            383,  -- first turn only (First Impression)
            408,  -- needs a physical hit first (Shell Trap)
            474,  -- needs terrain (Steel Roller)
            483,  -- target must hold an item (Poltergeist)
            255   -- Struggle
        ) THEN 'unusable'
        WHEN m.effect_id IN (40, 76, 146, 152, 156, 256, 257, 264, 273, 312,
                             332, 333, 475) THEN 'charge'      -- turn 1 charge, turn 2 hit
        WHEN m.effect_id = 81 THEN 'recharge'                   -- hit, then lose a turn
        ELSE 'normal'
    END                          AS kind,
    m.effect_id = 420            AS costs_half_hp              -- Mind Blown, Steel Beam
FROM moves m
JOIN move_damage_classes dc ON dc.id = m.damage_class_id
LEFT JOIN move_meta mm ON mm.move_id = m.id;

------------------------------------------------------------------------
-- Roster: eligible Pokémon, the game their moveset comes from, stats
------------------------------------------------------------------------
CREATE OR REPLACE TABLE roster AS
WITH eligible AS (
    SELECT p.id AS pokemon_id, p.identifier AS name, s.id AS species_id,
           s.generation_id
    FROM pokemon p
    JOIN pokemon_species s ON s.id = p.species_id
    WHERE p.is_default AND NOT s.is_legendary AND NOT s.is_mythical
      AND s.identifier NOT IN (SELECT species FROM excluded_species)
),
games_with_levelup AS (
    SELECT DISTINCT pm.pokemon_id, g.version_group_id, g.identifier,
           g.release_order, g.is_main_series
    FROM pokemon_moves pm
    JOIN game_choice g ON g.version_group_id = pm.version_group_id
    WHERE pm.pokemon_move_method_id = 1            -- level-up
),
chosen_game AS (
    -- main series first, then latest release
    SELECT pokemon_id,
           arg_max(version_group_id, (is_main_series::INT, release_order)) AS version_group_id,
           arg_max(identifier,       (is_main_series::INT, release_order)) AS game
    FROM games_with_levelup
    GROUP BY pokemon_id
),
ptypes AS (
    SELECT pokemon_id,
           max(type_id) FILTER (WHERE slot = 1) AS type1_id,
           max(type_id) FILTER (WHERE slot = 2) AS type2_id
    FROM pokemon_types GROUP BY pokemon_id
),
base AS (
    SELECT pokemon_id,
           max(base_stat) FILTER (WHERE stat_id = 1) AS b_hp,
           max(base_stat) FILTER (WHERE stat_id = 2) AS b_atk,
           max(base_stat) FILTER (WHERE stat_id = 3) AS b_def,
           max(base_stat) FILTER (WHERE stat_id = 4) AS b_spa,
           max(base_stat) FILTER (WHERE stat_id = 5) AS b_spd,
           max(base_stat) FILTER (WHERE stat_id = 6) AS b_spe
    FROM pokemon_stats GROUP BY pokemon_id
)
SELECT
    e.pokemon_id, e.name, e.species_id, e.generation_id,
    c.version_group_id, c.game,
    t.type1_id, t.type2_id,
    t1.identifier AS type1, t2.identifier AS type2,
    b.b_hp, b.b_atk, b.b_def, b.b_spa, b.b_spd, b.b_spe,
    -- Level-50 stat formula with IV 31, EV 0, neutral nature:
    --   HP    = floor((2*Base + 31) * 50/100) + 50 + 10
    --   other = floor((2*Base + 31) * 50/100) + 5
    -- Shedinja always has exactly 1 HP.
    CASE WHEN e.name = 'shedinja' THEN 1
         ELSE ((2 * b.b_hp  + 31) * 50) // 100 + 60 END AS hp,
    ((2 * b.b_atk + 31) * 50) // 100 + 5 AS atk,
    ((2 * b.b_def + 31) * 50) // 100 + 5 AS def,
    ((2 * b.b_spa + 31) * 50) // 100 + 5 AS spa,
    ((2 * b.b_spd + 31) * 50) // 100 + 5 AS spd,
    ((2 * b.b_spe + 31) * 50) // 100 + 5 AS spe
FROM eligible e
JOIN chosen_game c USING (pokemon_id)
JOIN ptypes t USING (pokemon_id)
JOIN types t1 ON t1.id = t.type1_id
LEFT JOIN types t2 ON t2.id = t.type2_id
JOIN base b USING (pokemon_id);

------------------------------------------------------------------------
-- Level-up moves each Pokémon has learned by level 50 in its chosen game
-- (level 0 = learned on evolution, treated as learned before level 1)
------------------------------------------------------------------------
CREATE OR REPLACE TABLE learnset_l50 AS
SELECT pm.pokemon_id, pm.move_id,
       max(pm.level)                          AS level,   -- most recent time learned
       max(coalesce(pm."order", 0))           AS ord
FROM pokemon_moves pm
JOIN roster r ON r.pokemon_id = pm.pokemon_id
             AND r.version_group_id = pm.version_group_id
WHERE pm.pokemon_move_method_id = 1 AND pm.level <= 50
GROUP BY ALL;

------------------------------------------------------------------------
-- Movesets, two rules
------------------------------------------------------------------------
-- 'last4': the game's rule. A Pokémon at level 50 knows the last four
--          level-up moves it learned (status moves included).
-- 'best4': the four strongest usable damaging moves it could have learned
--          by level 50, scored by expected damage per turn:
--          power x accuracy x hits x same-type bonus x attacking stat,
--          halved for moves that take two turns.
CREATE OR REPLACE TABLE moveset AS
WITH last4 AS (
    SELECT 'last4' AS rule, pokemon_id, move_id,
           row_number() OVER (PARTITION BY pokemon_id
                              ORDER BY level DESC, ord DESC, move_id DESC) AS slot
    FROM learnset_l50
),
scored AS (
    SELECT l.pokemon_id, l.move_id,
           mi.power * least(mi.accuracy, 100) / 100.0 * mi.hit_mult
             * CASE WHEN mi.type_id IN (r.type1_id, r.type2_id) THEN 1.5 ELSE 1 END
             * CASE WHEN mi.damage_class = 'physical' THEN r.atk ELSE r.spa END
             * CASE WHEN mi.kind IN ('charge', 'recharge') THEN 0.5 ELSE 1 END AS score
    FROM learnset_l50 l
    JOIN move_info mi USING (move_id)
    JOIN roster r USING (pokemon_id)
    WHERE mi.kind IN ('normal', 'charge', 'recharge')
),
best4 AS (
    SELECT 'best4' AS rule, pokemon_id, move_id,
           row_number() OVER (PARTITION BY pokemon_id
                              ORDER BY score DESC, move_id) AS slot
    FROM scored
)
SELECT * FROM last4 WHERE slot <= 4
UNION ALL
SELECT * FROM best4 WHERE slot <= 4;

------------------------------------------------------------------------
-- Type chart as a multiplier (2, 1, 0.5, 0)
------------------------------------------------------------------------
CREATE OR REPLACE TABLE type_chart AS
SELECT damage_type_id AS attack_type_id, target_type_id AS defend_type_id,
       damage_factor / 100.0 AS multiplier
FROM type_efficacy;
