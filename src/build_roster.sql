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
    m.effect_id = 420            AS costs_half_hp,             -- Mind Blown, Steel Beam
    -- Move flags that abilities react to (from PokéAPI's move_flag_map)
    coalesce(f.contact, false)    AS is_contact,               -- Tough Claws, Rough Skin, Fluffy...
    coalesce(f.punch, false)      AS is_punch,                 -- Iron Fist
    coalesce(f.bite, false)       AS is_bite,                  -- Strong Jaw
    coalesce(f.pulse, false)      AS is_pulse,                 -- Mega Launcher
    coalesce(f.sound, false)      AS is_sound,                 -- Punk Rock, Soundproof, Liquid Voice
    coalesce(f.ballistics, false) AS is_ballistic,             -- Bulletproof
    -- PokéAPI has no slicing or wind flags; these lists follow the games.
    m.identifier IN ('aerial-ace', 'air-cutter', 'air-slash', 'aqua-cutter',
        'behemoth-blade', 'bitter-blade', 'ceaseless-edge', 'cross-poison', 'cut',
        'fury-cutter', 'kowtow-cleave', 'leaf-blade', 'mighty-cleave', 'night-slash',
        'population-bomb', 'psyblade', 'psycho-cut', 'razor-leaf', 'razor-shell',
        'sacred-sword', 'secret-sword', 'slash', 'solar-blade', 'stone-axe',
        'tachyon-cutter', 'x-scissor')                   AS is_slicing,   -- Sharpness
    m.identifier IN ('aeroblast', 'air-cutter', 'bleakwind-storm', 'blizzard',
        'fairy-wind', 'gust', 'heat-wave', 'hurricane', 'icy-wind', 'petal-blizzard',
        'sandsear-storm', 'springtide-storm', 'twister', 'wildbolt-storm')
                                                         AS is_wind,      -- Wind Rider
    -- Has a chance of a side effect on the target: Sheer Force boosts these.
    coalesce(mm.ailment_chance > 0 OR mm.flinch_chance > 0
             OR (mm.stat_chance > 0 AND mm.stat_chance < 100), false) AS has_secondary
FROM moves m
JOIN move_damage_classes dc ON dc.id = m.damage_class_id
LEFT JOIN move_meta mm ON mm.move_id = m.id
LEFT JOIN (
    SELECT fm.move_id,
           bool_or(fl.identifier = 'contact')    AS contact,
           bool_or(fl.identifier = 'punch')      AS punch,
           bool_or(fl.identifier = 'bite')       AS bite,
           bool_or(fl.identifier = 'pulse')      AS pulse,
           bool_or(fl.identifier = 'sound')      AS sound,
           bool_or(fl.identifier = 'ballistics') AS ballistics
    FROM move_flag_map fm JOIN move_flags fl ON fl.id = fm.move_flag_id
    GROUP BY fm.move_id
) f ON f.move_id = m.id;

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
-- Movesets
------------------------------------------------------------------------
-- 'best4': the four strongest usable damaging moves it could have learned
--          by level 50, scored by expected damage per turn:
--          power x accuracy x hits x same-type bonus x attacking stat,
--          halved for moves that take two turns.
--          Type variety: each extra move of a type the Pokémon already
--          has scores half as much again (x1, x0.5, x0.25, ...). The
--          simulator always uses the strongest move against each foe, so
--          a second move of the same type is rarely used; a move of a new
--          type can be used whenever it hits harder. Ranking by
--          score x 0.5^(rank within its type - 1) picks the same four as
--          choosing one move at a time and penalising repeats.
--          (`rule` is kept as a column so result files stay named
--          leaderboard_best4*.csv.)
CREATE OR REPLACE TABLE moveset AS
WITH scored AS (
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
                              ORDER BY score * pow(0.5, type_rank - 1) DESC,
                                       move_id) AS slot
    FROM (
        SELECT s.*,
               row_number() OVER (PARTITION BY s.pokemon_id, mi.type_id
                                  ORDER BY s.score DESC, s.move_id) AS type_rank
        FROM scored s JOIN move_info mi USING (move_id)
    )
)
SELECT * FROM best4 WHERE slot <= 4;

------------------------------------------------------------------------
-- Entrants: one per Pokémon per ability it can have (hidden included)
------------------------------------------------------------------------
CREATE OR REPLACE TABLE entrant AS
SELECT row_number() OVER (ORDER BY r.pokemon_id, pa.slot) AS entrant_id,
       r.pokemon_id, r.name, pa.ability_id, a.identifier AS ability,
       pa.is_hidden, pa.slot AS ability_slot
FROM roster r
JOIN pokemon_abilities pa USING (pokemon_id)
JOIN abilities a ON a.id = pa.ability_id;

------------------------------------------------------------------------
-- Form-change abilities: level-50 stats of the form they switch to
--   Stance Change (Aegislash): Blade Forme when attacking
--   Schooling (Wishiwashi): School Form while above 1/4 HP
------------------------------------------------------------------------
CREATE OR REPLACE TABLE alt_form_stats AS
SELECT base.id AS pokemon_id, p.identifier AS form,
       ((2 * max(ps.base_stat) FILTER (WHERE ps.stat_id = 2) + 31) * 50) // 100 + 5 AS atk,
       ((2 * max(ps.base_stat) FILTER (WHERE ps.stat_id = 3) + 31) * 50) // 100 + 5 AS def,
       ((2 * max(ps.base_stat) FILTER (WHERE ps.stat_id = 4) + 31) * 50) // 100 + 5 AS spa,
       ((2 * max(ps.base_stat) FILTER (WHERE ps.stat_id = 5) + 31) * 50) // 100 + 5 AS spd,
       ((2 * max(ps.base_stat) FILTER (WHERE ps.stat_id = 6) + 31) * 50) // 100 + 5 AS spe
FROM pokemon p
JOIN pokemon_stats ps ON ps.pokemon_id = p.id
JOIN pokemon base ON base.species_id = p.species_id AND base.is_default
WHERE p.identifier IN ('aegislash-blade', 'wishiwashi-school')
GROUP BY base.id, p.identifier;

------------------------------------------------------------------------
-- Type chart as a multiplier (2, 1, 0.5, 0)
------------------------------------------------------------------------
CREATE OR REPLACE TABLE type_chart AS
SELECT damage_type_id AS attack_type_id, target_type_id AS defend_type_id,
       damage_factor / 100.0 AS multiplier
FROM type_efficacy;
