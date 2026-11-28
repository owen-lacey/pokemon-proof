// Species excluded alongside PokéAPI's is_legendary and is_mythical flags, which these lack.
// The list lives in data/excluded-species.csv so src/build_roster.py reads the same one.
// See docs/mechanics/decisions/legendary-exclusion.md.
import { readFileSync } from "node:fs";

const rows = readFileSync(new URL("../data/excluded-species.csv", import.meta.url), "utf8").trim().split("\n").slice(1);

export const EXCLUDED_SPECIES = new Set(rows.map((row) => row.split(",")[0]));
