"""What each modelled ability does in the battle simulator.

Every ability named in this file is implemented in simulate.py. Any other
ability a Pokémon has is ignored; `NOT_MODELLED` explains why, by group,
for the write-up. Effects follow the current (Gen 9) games, with the
approximations noted inline.

Stats are referred to by index: 0 Attack, 1 Defense, 2 Sp. Atk, 3 Sp. Def,
4 Speed. Stat changes are "stages" from -6 to +6, as in the games: +1 is
x1.5, +2 is x2, -1 is x2/3, and so on.
"""
import numpy as np

ATK, DEF, SPA, SPD, SPE = range(5)
STATS = ["atk", "def", "spa", "spd", "spe"]

# Status conditions. A Pokémon has at most one of NONE..TOX. CONFUSION is
# separate (it can come on top of another status) and is used as a code
# only for moves that confuse and for immunities.
NONE, PAR, SLP, FRZ, BRN, PSN, TOX, CONFUSION = range(8)
ALL_STATUS = {PAR, SLP, FRZ, BRN, PSN, TOX}

# Move properties an ability (or freezing) reacts to. Codes are used in arrays.
FLAGS = ["none", "contact", "punch", "bite", "pulse", "sound", "slicing",
         "wind", "ballistic", "recoil", "secondary", "defrost"]
FLAG = {name: i for i, name in enumerate(FLAGS)}

# ----------------------------------------------------------------------
# Attacking: boosts to the Pokémon's own moves
# ----------------------------------------------------------------------
ATTACK_STAT_MULT = {            # multiplies Attack for physical moves
    "huge-power": 2.0, "pure-power": 2.0, "hustle": 1.5, "gorilla-tactics": 1.5,
}
PHYSICAL_ACCURACY_MULT = {"hustle": 0.8}
ACCURACY_MULT = {"compound-eyes": 1.3, "victory-star": 1.1}
NO_GUARD = {"no-guard"}          # every move by or against it hits
STAB_MULT = {"adaptability": 2.0}  # same-type bonus x2 instead of x1.5
# Protean/Libero change the user's type to its move's type, so every move
# gets the same-type bonus. (Approximation: its defensive type is unchanged.)
STAB_ON_ALL_MOVES = {"protean", "libero"}
TECHNICIAN = {"technician"}      # moves of 60 power or less x1.5
TYPE_POWER = {                   # moves of this type boosted
    "steelworker": ("steel", 1.5), "steely-spirit": ("steel", 1.5),
    "transistor": ("electric", 1.3), "dragons-maw": ("dragon", 1.5),
    "rocky-payload": ("rock", 1.5), "water-bubble": ("water", 2.0),
}
PINCH_TYPE = {                   # this type x1.5 at 1/3 HP or less
    "blaze": "fire", "torrent": "water", "overgrow": "grass", "swarm": "bug",
}
FLAG_POWER = {                   # moves with this property boosted
    "iron-fist": ("punch", 1.2), "strong-jaw": ("bite", 1.5),
    "mega-launcher": ("pulse", 1.5), "sharpness": ("slicing", 1.5),
    "tough-claws": ("contact", 1.3), "punk-rock": ("sound", 1.3),
    "reckless": ("recoil", 1.2), "sheer-force": ("secondary", 1.3),
}
ATE = {                          # Normal moves become this type, x1.2
    "pixilate": "fairy", "aerilate": "flying",
    "refrigerate": "ice", "galvanize": "electric",
}
NORMALIZE = {"normalize"}        # every move becomes Normal, x1.2
LIQUID_VOICE = {"liquid-voice"}  # sound moves become Water
SKILL_LINK = {"skill-link"}      # 2-5 hit moves always hit 5 times
SUPER_LUCK = {"super-luck"}      # critical-hit ratio +1 stage
SNIPER = {"sniper"}              # critical hits x2.25 instead of x1.5
TINTED_LENS = {"tinted-lens"}    # not-very-effective hits x2
NEUROFORCE = {"neuroforce"}      # super-effective hits x1.25
SCRAPPY = {"scrappy", "minds-eye"}  # Normal and Fighting moves hit Ghosts
# Ignores the target's defensive abilities (immunities, damage cuts,
# Sturdy, Disguise...).
MOLD_BREAKER = {"mold-breaker", "teravolt", "turboblaze"}
NO_RECOIL = {"rock-head", "magic-guard"}
MAGIC_GUARD = {"magic-guard"}    # also no Rough Skin / Aftermath / burn / poison damage
LONG_REACH = {"long-reach"}      # its moves don't make contact
ANALYTIC = {"analytic"}          # x1.3 when moving after the target
DEFEATIST = {"defeatist"}        # Attack and Sp. Atk halved at half HP or less

SHEER_FORCE = {"sheer-force"}    # its moves' secondary effects never happen (they get x1.3 above)
SERENE_GRACE = {"serene-grace"}  # its moves' secondary effects twice as likely

# ----------------------------------------------------------------------
# Status conditions
# ----------------------------------------------------------------------
TYPE_STATUS_IMMUNITY = {         # Pokémon of this type can't get these
    "electric": {PAR}, "fire": {BRN}, "ice": {FRZ},
    "poison": {PSN, TOX}, "steel": {PSN, TOX},
}
STATUS_IMMUNITY = {              # Pokémon with this ability can't get these
    "limber": {PAR}, "insomnia": {SLP}, "vital-spirit": {SLP}, "sweet-veil": {SLP},
    "water-veil": {BRN}, "water-bubble": {BRN}, "thermal-exchange": {BRN},
    "immunity": {PSN, TOX}, "pastel-veil": {PSN, TOX}, "magma-armor": {FRZ},
    "own-tempo": {CONFUSION}, "oblivious": {CONFUSION},
    "comatose": ALL_STATUS, "purifying-salt": ALL_STATUS,
}
# x1.5 to this stat while it has a status. Guts also ignores burn's halving
# of physical damage; Quick Feet ignores paralysis halving Speed.
STATUS_BOOST = {"guts": ATK, "marvel-scale": DEF, "quick-feet": SPE}
SHIELD_DUST = {"shield-dust"}    # foe's secondary effects never happen to it
EARLY_BIRD = {"early-bird"}      # sleep counter runs down twice as fast
POISON_HEAL = {"poison-heal"}    # poisoned: heals 1/8 max HP a turn instead of losing HP
SHED_SKIN = {"shed-skin"}        # 30% chance each turn to cure its status

# ----------------------------------------------------------------------
# Turn order
# ----------------------------------------------------------------------
TRUANT = {"truant"}              # can only act every other turn
SPEED_BOOST = {"speed-boost"}    # Speed +1 at the end of every turn
QUICK_DRAW = {"quick-draw"}      # 30% chance to move first in its priority bracket
STALL = {"stall"}                # always moves last in its priority bracket
GALE_WINGS = {"gale-wings"}      # Flying moves +1 priority at full HP
TRIAGE = {"triage"}              # draining moves +3 priority

# ----------------------------------------------------------------------
# Defending
# ----------------------------------------------------------------------
TYPE_IMMUNITY = {
    "levitate": "ground", "earth-eater": "ground",
    "volt-absorb": "electric", "lightning-rod": "electric", "motor-drive": "electric",
    "water-absorb": "water", "storm-drain": "water", "dry-skin": "water",
    "flash-fire": "fire", "well-baked-body": "fire",
    "sap-sipper": "grass",
}
FLAG_IMMUNITY = {"bulletproof": "ballistic", "soundproof": "sound", "wind-rider": "wind"}
WONDER_GUARD = {"wonder-guard"}  # only super-effective moves hurt it
PRIORITY_BLOCK = {"queenly-majesty", "dazzling", "armor-tail"}  # foe's priority moves fail
TYPE_TAKEN = {                   # damage taken from these types
    "thick-fat": {"fire": 0.5, "ice": 0.5}, "heatproof": {"fire": 0.5},
    "water-bubble": {"fire": 0.5}, "purifying-salt": {"ghost": 0.5},
    "dry-skin": {"fire": 1.25}, "fluffy": {"fire": 2.0},
}
FLAG_TAKEN = {"fluffy": ("contact", 0.5), "punk-rock": ("sound", 0.5)}
CLASS_TAKEN = {"ice-scales": ("special", 0.5), "fur-coat": ("physical", 0.5)}
FILTER = {"filter", "solid-rock", "prism-armor"}  # super-effective hits x0.75
MULTISCALE = {"multiscale", "shadow-shield"}      # damage halved at full HP
STURDY = {"sturdy"}              # survives a knock-out hit from full HP with 1 HP
DISGUISE = {"disguise"}          # first hit does nothing; costs 1/8 max HP
ICE_FACE = {"ice-face"}          # first physical hit does nothing
CRIT_IMMUNE = {"battle-armor", "shell-armor"}

# ----------------------------------------------------------------------
# Reactions to being hit
# ----------------------------------------------------------------------
# ability: (move types that trigger it or None for any, physical only?, stat changes)
ON_HIT = {
    "stamina":          (None,                      False, {DEF: 1}),
    "weak-armor":       (None,                      True,  {DEF: -1, SPE: 2}),
    "justified":        (("dark",),                 False, {ATK: 1}),
    "rattled":          (("bug", "dark", "ghost"),  False, {SPE: 1}),
    "steam-engine":     (("fire", "water"),         False, {SPE: 6}),
    "water-compaction": (("water",),                False, {DEF: 2}),
    "thermal-exchange": (("fire",),                 False, {ATK: 1}),
}
ANGER_POINT = {"anger-point"}    # Attack maxed after taking a critical hit
COTTON_DOWN = {"cotton-down"}    # attacker's Speed -1 when hit
GOOEY = {"gooey", "tangling-hair"}  # attacker's Speed -1 on contact
ROUGH_SKIN = {"rough-skin", "iron-barbs"}  # attacker loses 1/8 max HP on contact
AFTERMATH = {"aftermath"}        # attacker loses 1/4 max HP if it knocks this out with contact
INNARDS_OUT = {"innards-out"}    # attacker takes damage equal to the HP this had left
HALF_HP_TRIGGER = {              # stat changes when a hit drops it to half HP or less
    "berserk": {SPA: 1},
    "anger-shell": {ATK: 1, SPA: 1, SPE: 1, DEF: -1, SPD: -1},
}

# ----------------------------------------------------------------------
# Stat-change rules
# ----------------------------------------------------------------------
SIMPLE = {"simple"}              # stat changes doubled
CONTRARY = {"contrary"}          # stat changes reversed
CLEAR_BODY = {"clear-body", "white-smoke", "full-metal-body"}  # foe can't lower its stats
HYPER_CUTTER = {"hyper-cutter"}  # foe can't lower its Attack
MIRROR_ARMOR = {"mirror-armor"}  # foe's stat drops bounce back
DEFIANT = {"defiant"}            # Attack +2 when a foe lowers its stats
COMPETITIVE = {"competitive"}    # Sp. Atk +2 when a foe lowers its stats
UNAWARE = {"unaware"}            # ignores the foe's stat changes

# ----------------------------------------------------------------------
# On entering battle
# ----------------------------------------------------------------------
INTIMIDATE = {"intimidate"}      # foe's Attack -1
INTIMIDATE_IMMUNE = {"inner-focus", "oblivious", "own-tempo", "scrappy"}
GUARD_DOG = {"guard-dog"}        # Intimidate raises its Attack instead
# Rattled also gives Speed +1 when intimidated (handled with Intimidate).
DOWNLOAD = {"download"}          # +1 Attack or Sp. Atk, whichever the foe's weaker defence favours
IMPOSTER = {"imposter"}          # becomes a copy of the foe (stats except HP, types, moves, ability)

# ----------------------------------------------------------------------
# Form changes
# ----------------------------------------------------------------------
# Approximation: Aegislash fights in Blade Forme throughout, since it
# attacks every turn.
STANCE_CHANGE = {"stance-change"}
SCHOOLING = {"schooling"}        # School Form stats while above 1/4 HP

_GROUPS = [
    ATTACK_STAT_MULT, PHYSICAL_ACCURACY_MULT, ACCURACY_MULT, NO_GUARD, STAB_MULT,
    STAB_ON_ALL_MOVES, TECHNICIAN, TYPE_POWER, PINCH_TYPE, FLAG_POWER, ATE,
    NORMALIZE, LIQUID_VOICE, SKILL_LINK, SUPER_LUCK, SNIPER, TINTED_LENS,
    NEUROFORCE, SCRAPPY, MOLD_BREAKER, NO_RECOIL, MAGIC_GUARD, LONG_REACH,
    ANALYTIC, DEFEATIST, SHEER_FORCE, SERENE_GRACE, STATUS_IMMUNITY, STATUS_BOOST,
    SHIELD_DUST, EARLY_BIRD, POISON_HEAL, SHED_SKIN, TRUANT, SPEED_BOOST, QUICK_DRAW, STALL, GALE_WINGS,
    TRIAGE, TYPE_IMMUNITY, FLAG_IMMUNITY, WONDER_GUARD, PRIORITY_BLOCK,
    TYPE_TAKEN, FLAG_TAKEN, CLASS_TAKEN, FILTER, MULTISCALE, STURDY, DISGUISE,
    ICE_FACE, CRIT_IMMUNE, ON_HIT, ANGER_POINT, COTTON_DOWN, GOOEY, ROUGH_SKIN,
    AFTERMATH, INNARDS_OUT, HALF_HP_TRIGGER, SIMPLE, CONTRARY, CLEAR_BODY,
    HYPER_CUTTER, MIRROR_ARMOR, DEFIANT, COMPETITIVE, UNAWARE, INTIMIDATE,
    INTIMIDATE_IMMUNE, GUARD_DOG, DOWNLOAD, IMPOSTER, STANCE_CHANGE, SCHOOLING,
]
MODELLED = sorted(set().union(*_GROUPS) | {"rattled"})

NOT_MODELLED = {
    "weather and terrain": "Drizzle, Drought, Sand Stream, Snow Warning, the Surge abilities, "
                           "Swift Swim, Chlorophyll, Sand Rush, Solar Power, Protosynthesis, Quark Drive...",
    "status conditions": "Static, Flame Body, Poison Point, Effect Spore, Poison Touch, "
                         "Toxic Chain, Synchronize, Toxic Boost, Flare Boost, Tangled Feet, "
                         "Leaf Guard, Hydration, Flower Veil, Shields Down, Heatproof's burn halving...",
    "held items": "Unburden, Pickpocket, Harvest, Cheek Pouch, Klutz, Magician, Ripen...",
    "switching out": "Regenerator, Natural Cure, Shadow Tag, Arena Trap, Emergency Exit, Zero to Hero...",
    "flinching and stat-change side effects": "Steadfast, Stench, Inner Focus' flinch immunity...",
    "copying or disabling moves": "Cursed Body, Mummy, Trace, Wandering Spirit...",
    "status moves (never used)": "Prankster, Magic Bounce, Good as Gold, Mycelium Might...",
    "double battles only": "Telepathy, Friend Guard, Plus, Minus, Healer, Costar...",
    "other form changes": "Zen Mode, Shields Down, Gulp Missile, Hunger Switch, Battle Bond...",
    "knock-out boosts (battle ends at the first knock-out)": "Moxie, Beast Boost, Chilling Neigh, Grim Neigh...",
}


def status_bits(codes):
    """Set of status codes -> bitmask, so a set can live in an int array."""
    return sum(1 << c for c in codes)


def ability_arrays(abilities, type_index, n_types):
    """Per-entrant effect arrays for a list of ability names.

    `type_index` maps a type name ('fire') to its column in the type chart.
    """
    n = len(abilities)
    ab = np.asarray(abilities, dtype=object)
    t = lambda name: type_index[name]

    def member(group):
        return np.isin(ab, list(group))

    def lookup(table, default, fn=lambda v: v, dtype=float):
        return np.array([fn(table[a]) if a in table else default for a in ab], dtype=dtype)

    taken_type = np.ones((n, n_types))
    for i, a in enumerate(ab):
        for type_name, mult in TYPE_TAKEN.get(a, {}).items():
            taken_type[i, t(type_name)] = mult

    on_hit_delta = np.zeros((n, 5), dtype=np.int64)
    on_hit_types = np.zeros((n, n_types), dtype=bool)
    on_hit_physical = np.zeros(n, dtype=bool)
    half_hp_delta = np.zeros((n, 5), dtype=np.int64)
    for i, a in enumerate(ab):
        if a in ON_HIT:
            types, physical_only, deltas = ON_HIT[a]
            for stat, d in deltas.items():
                on_hit_delta[i, stat] = d
            if types is None:
                on_hit_types[i, :] = True
            else:
                for type_name in types:
                    on_hit_types[i, t(type_name)] = True
            on_hit_physical[i] = physical_only
        for stat, d in HALF_HP_TRIGGER.get(a, {}).items():
            half_hp_delta[i, stat] = d

    return {
        "atk_mult": lookup(ATTACK_STAT_MULT, 1.0),
        "phys_acc_mult": lookup(PHYSICAL_ACCURACY_MULT, 1.0),
        "acc_mult": lookup(ACCURACY_MULT, 1.0),
        "no_guard": member(NO_GUARD),
        "stab_mult": lookup(STAB_MULT, 1.5),
        "stab_all": member(STAB_ON_ALL_MOVES),
        "technician": member(TECHNICIAN),
        "type_power_type": lookup(TYPE_POWER, -1, lambda v: t(v[0]), np.int64),
        "type_power_mult": lookup(TYPE_POWER, 1.0, lambda v: v[1]),
        "pinch_type": lookup(PINCH_TYPE, -1, t, np.int64),
        "flag_power_flag": lookup(FLAG_POWER, 0, lambda v: FLAG[v[0]], np.int64),
        "flag_power_mult": lookup(FLAG_POWER, 1.0, lambda v: v[1]),
        "ate_type": lookup(ATE, -1, t, np.int64),
        "normalize": member(NORMALIZE),
        "liquid_voice": member(LIQUID_VOICE),
        "skill_link": member(SKILL_LINK),
        "super_luck": member(SUPER_LUCK),
        "sniper": member(SNIPER),
        "tinted_lens": member(TINTED_LENS),
        "neuroforce": member(NEUROFORCE),
        "scrappy": member(SCRAPPY),
        "mold_breaker": member(MOLD_BREAKER),
        "no_recoil": member(NO_RECOIL),
        "magic_guard": member(MAGIC_GUARD),
        "sheer_force": member(SHEER_FORCE),
        "serene_grace": member(SERENE_GRACE),
        "status_immune": lookup(STATUS_IMMUNITY, 0, status_bits, np.int64),
        "status_boost": lookup(STATUS_BOOST, -1, dtype=np.int64),
        "shield_dust": member(SHIELD_DUST),
        "early_bird": member(EARLY_BIRD),
        "poison_heal": member(POISON_HEAL),
        "shed_skin": member(SHED_SKIN),
        "long_reach": member(LONG_REACH),
        "analytic": member(ANALYTIC),
        "defeatist": member(DEFEATIST),
        "truant": member(TRUANT),
        "speed_boost": member(SPEED_BOOST),
        "quick_draw": member(QUICK_DRAW),
        "stall": member(STALL),
        "gale_wings": member(GALE_WINGS),
        "triage": member(TRIAGE),
        "immune_type": lookup(TYPE_IMMUNITY, -1, t, np.int64),
        "immune_flag": lookup(FLAG_IMMUNITY, 0, lambda v: FLAG[v], np.int64),
        "wonder_guard": member(WONDER_GUARD),
        "priority_block": member(PRIORITY_BLOCK),
        "taken_type": taken_type,
        "taken_flag": lookup(FLAG_TAKEN, 0, lambda v: FLAG[v[0]], np.int64),
        "taken_flag_mult": lookup(FLAG_TAKEN, 1.0, lambda v: v[1]),
        "taken_class": lookup(CLASS_TAKEN, 0, lambda v: 1 if v[0] == "physical" else 2, np.int64),
        "taken_class_mult": lookup(CLASS_TAKEN, 1.0, lambda v: v[1]),
        "filter": member(FILTER),
        "multiscale": member(MULTISCALE),
        "sturdy": member(STURDY),
        "disguise": member(DISGUISE),
        "ice_face": member(ICE_FACE),
        "crit_immune": member(CRIT_IMMUNE),
        "on_hit_delta": on_hit_delta,
        "on_hit_types": on_hit_types,
        "on_hit_physical": on_hit_physical,
        "anger_point": member(ANGER_POINT),
        "cotton_down": member(COTTON_DOWN),
        "gooey": member(GOOEY),
        "rough_skin": member(ROUGH_SKIN),
        "aftermath": member(AFTERMATH),
        "innards_out": member(INNARDS_OUT),
        "half_hp_delta": half_hp_delta,
        "simple": member(SIMPLE),
        "contrary": member(CONTRARY),
        "clear_body": member(CLEAR_BODY),
        "hyper_cutter": member(HYPER_CUTTER),
        "mirror_armor": member(MIRROR_ARMOR),
        "defiant": member(DEFIANT),
        "competitive": member(COMPETITIVE),
        "unaware": member(UNAWARE),
        "intimidate": member(INTIMIDATE),
        "intimidate_immune": member(INTIMIDATE_IMMUNE),
        "guard_dog": member(GUARD_DOG),
        "rattled": member({"rattled"}),
        "download": member(DOWNLOAD),
        "imposter": member(IMPOSTER),
        "stance_change": member(STANCE_CHANGE),
        "schooling": member(SCHOOLING),
    }


def type_status_immunity(type_index, n_types):
    """Bitmask (1 << status code) of the statuses each type-chart column is immune to."""
    out = np.zeros(n_types, dtype=np.int64)
    for type_name, codes in TYPE_STATUS_IMMUNITY.items():
        out[type_index[type_name]] = status_bits(codes)
    return out
