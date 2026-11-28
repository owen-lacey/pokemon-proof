"""Battle results rolled up by type: a third ranking of the 18 types.

Reads data/results/leaderboard_best4.csv (written by notebooks/battles.ipynb:
one row per Pokémon, using its best ability) and averages win rate over the
Pokémon of each type. A dual-type Pokémon counts for both of its types.

Puts the result next to the two type-only rankings: the matrix ranking
(cell mtxr8k2q) and the Monte Carlo round robin (cell rr7q2m4k).
Writes by_type.csv and by_type.vl.json to $POST_LAB_OUT.

    .venv/bin/python analysis/battle_by_type.py
"""
import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEADERBOARD = ROOT / "data" / "results" / "leaderboard_best4.csv"
MATRIX = ROOT / ".post-lab" / "outputs" / "mtxr8k2q" / "ranking.csv"
MONTE_CARLO = ROOT / ".post-lab" / "outputs" / "rr7q2m4k" / "ranking.csv"
OUT = Path(os.environ["POST_LAB_OUT"])

COLOURS = {
    "normal": "#A8A77A", "fire": "#EE8130", "water": "#6390F0", "electric": "#F7D02C",
    "grass": "#7AC74C", "ice": "#96D9D6", "fighting": "#C22E28", "poison": "#A33EA1",
    "ground": "#E2BF65", "flying": "#A98FF3", "psychic": "#F95587", "bug": "#A6B91A",
    "rock": "#B6A136", "ghost": "#735797", "dragon": "#6F35FC", "dark": "#705746",
    "steel": "#B7B7CE", "fairy": "#D685AD",
}


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    board = read(LEADERBOARD)
    if not board or "best_ability" not in board[0]:
        sys.exit(f"{LEADERBOARD.relative_to(ROOT)} is from before abilities were modelled; "
                 "run notebooks/battles.ipynb first")

    rates = defaultdict(list)
    for r in board:
        for t in (r["type1"], r["type2"]):
            if t:
                rates[t].append(float(r["win_rate"]))
    matrix = {r["type"]: int(r["matrix_rank"]) for r in read(MATRIX)}
    mc = {r["type"]: int(r["rank"].lstrip("=")) for r in read(MONTE_CARLO)}

    rows = sorted(({"type": t, "pokemon": len(v),
                    "mean_win_rate": round(sum(v) / len(v), 4)} for t, v in rates.items()),
                  key=lambda r: -r["mean_win_rate"])
    for i, r in enumerate(rows, 1):
        r.update(battle_rank=i, matrix_rank=matrix[r["type"]], monte_carlo_rank=mc[r["type"]])

    with open(OUT / "by_type.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    print(f"{len(board)} Pokémon; best type in battle: {rows[0]['type']} "
          f"({rows[0]['mean_win_rate']:.1%} average win rate), worst: {rows[-1]['type']} "
          f"({rows[-1]['mean_win_rate']:.1%})")
    print("Top 5 by battles:     " + ", ".join(r["type"] for r in rows[:5]))
    print("Top 5 by matrix:      " + ", ".join(sorted(matrix, key=matrix.get)[:5]))
    print("Top 5 by Monte Carlo: " + ", ".join(sorted(mc, key=mc.get)[:5]))

    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": {"text": "Average battle win rate of Pokémon of each type",
                  "subtitle": "Level-50 battles with abilities (best ability per Pokémon). "
                              "Dual types count for both types."},
        "data": {"values": rows},
        "width": 520, "height": {"step": 20},
        "mark": {"type": "bar", "cornerRadiusEnd": 4},
        "encoding": {
            "y": {"field": "type", "type": "nominal", "sort": None, "title": None},
            "x": {"field": "mean_win_rate", "type": "quantitative", "title": "Average win rate",
                  "axis": {"format": ".0%", "gridColor": "#e7e7e7"}},
            "color": {"field": "type", "legend": None,
                      "scale": {"domain": list(COLOURS), "range": list(COLOURS.values())}},
            "tooltip": [{"field": "type"}, {"field": "pokemon", "title": "Pokémon"},
                        {"field": "mean_win_rate", "title": "average win rate", "format": ".1%"},
                        {"field": "battle_rank"}, {"field": "matrix_rank"},
                        {"field": "monte_carlo_rank"}],
        },
        "config": {"view": {"stroke": None}, "axis": {"labelColor": "#666666",
                                                     "titleColor": "#666666",
                                                     "domainColor": "#c2c2c2"}},
    }
    (OUT / "by_type.vl.json").write_text(json.dumps(spec, indent=1))


if __name__ == "__main__":
    main()
