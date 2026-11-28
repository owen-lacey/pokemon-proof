"""Average base stats per type.

Same Pokémon as the battle roster: default forms of non-legendary,
non-mythical species, minus data/excluded-species.csv (Ultra Beasts and
Paradox Pokémon). A dual-type Pokémon counts towards both of its types.

Writes stats.csv and heatmap.vl.json to $POST_LAB_OUT. In the heatmap each
cell is a type's average for one stat, coloured by how far it is above
(blue) or below (red) the average over all these Pokémon.

    .venv/bin/python analysis/type_stats.py
"""
import csv
import json
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "pokeapi-csv"
EXCLUDED = ROOT / "data" / "excluded-species.csv"
OUT = Path(os.environ["POST_LAB_OUT"])

STATS = {"1": "HP", "2": "Attack", "3": "Defense", "4": "Sp. Atk", "5": "Sp. Def", "6": "Speed"}
TYPES = ["normal", "fire", "water", "electric", "grass", "ice", "fighting", "poison", "ground",
         "flying", "psychic", "bug", "rock", "ghost", "dragon", "dark", "steel", "fairy"]


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    excluded = {r["species"] for r in read(EXCLUDED)}
    species = {s["id"]: s for s in read(RAW / "pokemon_species.csv")}
    eligible = {
        p["id"]: p["identifier"] for p in read(RAW / "pokemon.csv")
        if p["is_default"] == "1"
        and species[p["species_id"]]["is_legendary"] == "0"
        and species[p["species_id"]]["is_mythical"] == "0"
        and species[p["species_id"]]["identifier"] not in excluded
    }
    type_name = {t["id"]: t["identifier"] for t in read(RAW / "types.csv")}
    types_of = defaultdict(list)
    for r in read(RAW / "pokemon_types.csv"):
        if r["pokemon_id"] in eligible:
            types_of[r["pokemon_id"]].append(type_name[r["type_id"]])
    stats_of = defaultdict(dict)
    for r in read(RAW / "pokemon_stats.csv"):
        if r["pokemon_id"] in eligible and r["stat_id"] in STATS:
            stats_of[r["pokemon_id"]][STATS[r["stat_id"]]] = int(r["base_stat"])

    def mean(pokemon, stat):
        return sum(stats_of[p][stat] for p in pokemon) / len(pokemon)

    everyone = list(eligible)
    overall = {s: mean(everyone, s) for s in STATS.values()}
    overall_total = sum(overall.values())

    rows = []
    for t in TYPES:
        members = [p for p in everyone if t in types_of[p]]
        means = {s: mean(members, s) for s in STATS.values()}
        rows.append({"type": t, "pokemon": len(members),
                     **{s: round(v, 1) for s, v in means.items()},
                     "total": round(sum(means.values()), 1)})
    rows.sort(key=lambda r: -r["total"])

    with open(OUT / "stats.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    print(f"{len(everyone)} Pokémon; average stat total {overall_total:.0f}")
    print("Highest average total: " + ", ".join(f"{r['type']} {r['total']:.0f}" for r in rows[:3]))
    print("Lowest average total:  " + ", ".join(f"{r['type']} {r['total']:.0f}" for r in rows[-3:]))
    for s in STATS.values():
        top = max(rows, key=lambda r: r[s])
        print(f"  best {s}: {top['type']} ({top[s]:.0f} vs {overall[s]:.0f} overall)")

    cells = [{"type": f"{r['type']} ({r['total']:.0f})", "stat": s, "mean": r[s],
              "vs_average": round(r[s] - overall[s], 1), "pokemon": r["pokemon"]}
             for r in rows for s in STATS.values()]
    span = max(abs(c["vs_average"]) for c in cells)
    span = float(int(span) + 1)
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": {"text": "Average base stats per type",
                  "subtitle": "Blue: above the average of all these Pokémon; red: below. "
                              "Rows sorted by average stat total (in brackets)."},
        "data": {"values": cells},
        "width": {"step": 64}, "height": {"step": 24},
        "encoding": {
            "y": {"field": "type", "type": "nominal", "sort": None, "title": None},
            "x": {"field": "stat", "type": "nominal", "sort": list(STATS.values()),
                  "title": None, "axis": {"orient": "top", "labelAngle": 0}},
        },
        "layer": [
            {"mark": {"type": "rect", "cornerRadius": 2, "stroke": "#ffffff", "strokeWidth": 2},
             "encoding": {
                 "color": {"field": "vs_average", "type": "quantitative",
                           "title": "vs average",
                           "scale": {"domain": [-span, 0, span],
                                     "range": ["#ec4647", "#efefef", "#2370cd"]}},
                 "tooltip": [{"field": "type"}, {"field": "stat"},
                             {"field": "mean", "title": "average"},
                             {"field": "vs_average", "title": "vs all Pokémon"},
                             {"field": "pokemon", "title": "Pokémon of this type"}]}},
            {"mark": {"type": "text", "fontSize": 11},
             "encoding": {
                 "text": {"field": "mean", "format": ".0f"},
                 "color": {"condition": {"test": f"abs(datum.vs_average) > {span * 0.6}",
                                         "value": "#ffffff"},
                           "value": "#191919"}}},
        ],
        "config": {"view": {"stroke": None}, "axis": {"labelColor": "#666666",
                                                     "domain": False, "ticks": False}},
    }
    (OUT / "heatmap.vl.json").write_text(json.dumps(spec, indent=1))


if __name__ == "__main__":
    main()
