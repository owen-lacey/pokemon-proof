"""Top of the level-50 battle leaderboard (best ability per Pokémon).

Reads data/results/leaderboard_best4.csv, written by notebooks/battles.ipynb.
Writes top25.csv and top20.vl.json to $POST_LAB_OUT.

    .venv/bin/python analysis/leaderboard.py
"""
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEADERBOARD = ROOT / "data" / "results" / "leaderboard_best4.csv"
OUT = Path(os.environ["POST_LAB_OUT"])

COLOURS = {
    "normal": "#A8A77A", "fire": "#EE8130", "water": "#6390F0", "electric": "#F7D02C",
    "grass": "#7AC74C", "ice": "#96D9D6", "fighting": "#C22E28", "poison": "#A33EA1",
    "ground": "#E2BF65", "flying": "#A98FF3", "psychic": "#F95587", "bug": "#A6B91A",
    "rock": "#B6A136", "ghost": "#735797", "dragon": "#6F35FC", "dark": "#705746",
    "steel": "#B7B7CE", "fairy": "#D685AD",
}


def main():
    with open(LEADERBOARD, newline="") as f:
        board = list(csv.DictReader(f))
    if not board or "best_ability" not in board[0]:
        sys.exit(f"{LEADERBOARD.relative_to(ROOT)} is from before abilities were modelled; "
                 "run notebooks/battles.ipynb first")

    battles = int(board[0]["wins"]) + int(board[0]["losses"]) + int(board[0]["draws"])
    opponents = int(board[0]["opponents"])
    top = []
    for r in board[:25]:
        stat_total = sum(int(r[s]) for s in ("hp", "atk", "def", "spa", "spd", "spe"))
        top.append({"rank": int(r["rank"]), "pokemon": r["name"], "best_ability": r["best_ability"],
                    "types": r["type1"] + (f"/{r['type2']}" if r["type2"] else ""),
                    "type1": r["type1"], "win_rate": float(r["win_rate"]),
                    "opponents_beaten": int(r["opponents_beaten"]),
                    "level50_stat_total": stat_total, "all_abilities": r["all_abilities"]})

    with open(OUT / "top25.csv", "w", newline="") as f:
        cols = [c for c in top[0] if c != "type1"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(top)

    print(f"{len(board)} Pokémon, each with every ability it can have; "
          f"{battles:,} battles per entrant against {opponents:,} opponents")
    for r in top[:5]:
        print(f"  {r['rank']}. {r['pokemon']} ({r['best_ability']}): {r['win_rate']:.1%}, "
              f"beat {r['opponents_beaten']:,} of {opponents:,} opponents")

    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": {"text": "Best Pokémon at level 50: top 20 by battle win rate",
                  "subtitle": "Best ability per Pokémon, best-4 movesets. Bar colour: first type."},
        "data": {"values": top[:20]},
        "width": 480, "height": {"step": 22},
        "mark": {"type": "bar", "cornerRadiusEnd": 4},
        "encoding": {
            "y": {"field": "pokemon", "type": "nominal", "sort": None, "title": None},
            "x": {"field": "win_rate", "type": "quantitative", "title": "Win rate",
                  "scale": {"domain": [0.8, 1]},
                  "axis": {"format": ".0%", "gridColor": "#e7e7e7"}},
            "color": {"field": "type1", "legend": None,
                      "scale": {"domain": list(COLOURS), "range": list(COLOURS.values())}},
            "tooltip": [{"field": "rank"}, {"field": "pokemon"}, {"field": "types"},
                        {"field": "best_ability"},
                        {"field": "win_rate", "format": ".1%"},
                        {"field": "opponents_beaten"}, {"field": "all_abilities"}],
        },
        "config": {"view": {"stroke": None}, "axis": {"labelColor": "#666666",
                                                     "titleColor": "#666666",
                                                     "domainColor": "#c2c2c2"}},
    }
    (OUT / "top20.vl.json").write_text(json.dumps(spec, indent=1))


if __name__ == "__main__":
    main()
