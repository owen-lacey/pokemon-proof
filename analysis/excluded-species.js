// Species excluded alongside PokéAPI's is_legendary and is_mythical flags, which these lack.
// See docs/mechanics/decisions/legendary-exclusion.md.
const ULTRA_BEASTS = [
  "nihilego", "buzzwole", "pheromosa", "xurkitree", "celesteela", "kartana", "guzzlord",
  "poipole", "naganadel", "stakataka", "blacephalon",
];
// Koraidon and Miraidon are Paradox Pokémon too, but already flagged legendary.
const PARADOX = [
  "great-tusk", "scream-tail", "brute-bonnet", "flutter-mane", "slither-wing", "sandy-shocks",
  "roaring-moon", "walking-wake", "gouging-fire", "raging-bolt",
  "iron-treads", "iron-bundle", "iron-hands", "iron-jugulis", "iron-moth", "iron-thorns",
  "iron-valiant", "iron-leaves", "iron-boulder", "iron-crown",
];

export const EXCLUDED_SPECIES = new Set([...ULTRA_BEASTS, ...PARADOX]);
