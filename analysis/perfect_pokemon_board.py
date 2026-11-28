"""Board view of the perfect-Pokémon search (src/perfect_pokemon.py).

Reads data/results/perfect_pokemon/champions.csv and writes to $POST_LAB_OUT:
  champions.csv      every champion so far, newest first
  champions.vl.json  each champion's win rate against the real Pokémon, by
                     the candidate number it was found at, with the best
                     real Pokémon as a reference line

    .venv/bin/python analysis/perfect_pokemon_board.py
"""
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHAMPIONS = ROOT / "data" / "results" / "perfect_pokemon" / "champions.csv"
LEADERBOARD = ROOT / "data" / "results" / "leaderboard_best4.csv"
OUT = Path(os.environ["POST_LAB_OUT"])


def main():
    if not CHAMPIONS.exists():
        sys.exit(f"{CHAMPIONS.relative_to(ROOT)} not found; run src/perfect_pokemon.py first")
    with open(CHAMPIONS, newline="") as f:
        rows = list(csv.DictReader(f))
    with open(LEADERBOARD, newline="") as f:
        best_real = next(csv.DictReader(f))

    with open(OUT / "champions.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(reversed(rows))

    latest = rows[-1]
    print(f"{len(rows)} champions so far. Latest: candidate #{int(latest['candidate']):,}, "
          f"{latest['types']} with {latest['ability']}, "
          f"{float(latest['field_win_rate']):.1%} against the real Pokémon "
          f"(best real Pokémon: {best_real['name']}, {float(best_real['win_rate']):.1%})")

    points = [{"candidate": int(r["candidate"]), "win_rate": float(r["field_win_rate"]),
               "champion": int(r["champion"]), "types": r["types"], "ability": r["ability"],
               "moves": r["moves"],
               "stats": " / ".join(r[s] for s in ("hp", "atk", "def", "spa", "spd", "spe"))}
              for r in rows]
    best = float(best_real["win_rate"])
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": {"text": "Perfect-Pokémon search: champion strength over time",
                  "subtitle": f"Win rate against the real Pokémon. Dashed line: the best real "
                              f"Pokémon ({best_real['name']}, {best:.1%})."},
        "width": 480, "height": 260,
        "layer": [
            {"data": {"values": points},
             "mark": {"type": "line", "interpolate": "step-after", "strokeWidth": 2,
                      "color": "#2370cd", "point": {"size": 60, "filled": True}},
             "encoding": {
                 "x": {"field": "candidate", "type": "quantitative",
                       "title": "Candidates tried"},
                 "y": {"field": "win_rate", "type": "quantitative",
                       "title": "Champion's win rate", "axis": {"format": ".0%"},
                       "scale": {"zero": False}},
                 "tooltip": [{"field": "champion"}, {"field": "candidate"},
                             {"field": "types"}, {"field": "ability"},
                             {"field": "stats", "title": "base HP/Atk/Def/SpA/SpD/Spe"},
                             {"field": "moves"},
                             {"field": "win_rate", "format": ".1%"}]}},
            {"data": {"values": [{"best": best}]},
             "mark": {"type": "rule", "strokeDash": [4, 4], "color": "#666666"},
             "encoding": {"y": {"field": "best", "type": "quantitative"}}},
        ],
        "config": {"view": {"stroke": None}, "axis": {"labelColor": "#666666",
                                                     "titleColor": "#666666",
                                                     "gridColor": "#e7e7e7",
                                                     "domainColor": "#c2c2c2"}},
    }
    (OUT / "champions.vl.json").write_text(json.dumps(spec, indent=1))


if __name__ == "__main__":
    main()
