"""Top of a level-50 battle leaderboard (best ability per Pokémon).

    .venv/bin/python analysis/leaderboard.py             # best-4 movesets
    .venv/bin/python analysis/leaderboard.py stats-only  # one 80-power move per type

best4 reads data/results/leaderboard_best4.csv (notebooks/battles.ipynb);
stats-only reads the stats-only cell's ranking.csv (src/stats_only.py).
Writes top25.csv and top20.vl.json to $POST_LAB_OUT.
"""
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(os.environ["POST_LAB_OUT"])
SOURCES = {
    "best4": (ROOT / "data" / "results" / "leaderboard_best4.csv", "best-4 movesets"),
    "stats-only": (ROOT / ".post-lab" / "outputs" / "st8k3v6p" / "ranking.csv",
                   "stats only: one 80-power move per type, no real movesets"),
}

COLOURS = {
    "normal": "#A8A77A", "fire": "#EE8130", "water": "#6390F0", "electric": "#F7D02C",
    "grass": "#7AC74C", "ice": "#96D9D6", "fighting": "#C22E28", "poison": "#A33EA1",
    "ground": "#E2BF65", "flying": "#A98FF3", "psychic": "#F95587", "bug": "#A6B91A",
    "rock": "#B6A136", "ghost": "#735797", "dragon": "#6F35FC", "dark": "#705746",
    "steel": "#B7B7CE", "fairy": "#D685AD",
}


def top_row(r):
    row = {"rank": int(r["rank"]), "pokemon": r["name"], "best_ability": r["best_ability"],
           "types": r["type1"] + (f"/{r['type2']}" if r["type2"] else ""),
           "type1": r["type1"], "win_rate": float(r["win_rate"]),
           "opponents_beaten": int(r["opponents_beaten"]),
           "level50_stat_total": sum(int(r[s]) for s in ("hp", "atk", "def", "spa", "spd", "spe"))}
    # best4 lists every ability's win rate; stats-only carries the best4 result to compare
    for col in ("all_abilities", "best4_rank", "best4_ability"):
        if col in r:
            row[col] = r[col]
    return row


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else "best4"
    path, movesets = SOURCES[source]
    with open(path, newline="") as f:
        board = list(csv.DictReader(f))
    if not board or "best_ability" not in board[0]:
        sys.exit(f"{path.relative_to(ROOT)} is from before abilities were modelled; rerun its source")

    top = [top_row(r) for r in board[:25]]
    with open(OUT / "top25.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[c for c in top[0] if c != "type1"], extrasaction="ignore")
        w.writeheader()
        w.writerows(top)

    print(f"{len(board)} Pokémon, each with every ability it can have ({movesets})")
    if "opponents" in board[0]:  # only the best4 leaderboard keeps battle counts
        battles = sum(int(board[0][c]) for c in ("wins", "losses", "draws"))
        print(f"{battles:,} battles per entrant against {int(board[0]['opponents']):,} opponents")
    for r in top[:5]:
        print(f"  {r['rank']}. {r['pokemon']} ({r['best_ability']}): {r['win_rate']:.1%}, "
              f"beat {r['opponents_beaten']:,} opponents")

    extra = [{"field": c} for c in ("best4_rank", "best4_ability", "all_abilities") if c in top[0]]
    # Dot plot, zoomed to the top 20's range: the win rates are close
    # together, and bars from an arbitrary baseline would distort them.
    rates = [r["win_rate"] for r in top[:20]]
    lo = int(min(rates) * 100) / 100
    hi = (int(max(rates) * 100) + 1) / 100
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": {"text": "Best Pokémon at level 50: top 20 by battle win rate",
                  "subtitle": f"Best ability per Pokémon, {movesets}. Dot colour: first type."},
        "data": {"values": top[:20]},
        "width": 320, "height": {"step": 16},
        "encoding": {
            "y": {"field": "pokemon", "type": "nominal", "sort": None, "title": None,
                  "axis": {"grid": True, "gridColor": "#f0f0f0"}},
            "x": {"field": "win_rate", "type": "quantitative", "title": "Win rate",
                  "scale": {"domain": [lo, hi], "zero": False, "nice": False},
                  "axis": {"format": ".0%", "gridColor": "#e7e7e7", "tickCount": 5}},
        },
        "layer": [
            {"mark": {"type": "circle", "size": 80, "opacity": 1,
                      "stroke": "#ffffff", "strokeWidth": 1.5},
             "encoding": {
                 "color": {"field": "type1", "legend": None,
                           "scale": {"domain": list(COLOURS), "range": list(COLOURS.values())}},
                 "tooltip": [{"field": "rank"}, {"field": "pokemon"}, {"field": "types"},
                             {"field": "best_ability"},
                             {"field": "win_rate", "format": ".1%"},
                             {"field": "opponents_beaten"}] + extra}},
            {"mark": {"type": "text", "align": "left", "dx": 8, "fontSize": 10,
                      "color": "#666666"},
             "encoding": {"text": {"field": "win_rate", "format": ".1%"}}},
        ],
        "config": {"view": {"stroke": None}, "axis": {"labelColor": "#666666",
                                                     "titleColor": "#666666",
                                                     "domainColor": "#c2c2c2"}},
    }
    (OUT / "top20.vl.json").write_text(json.dumps(spec, indent=1))


if __name__ == "__main__":
    main()
