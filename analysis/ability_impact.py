"""How much a Pokémon's ability changes its battle results.

Reads data/results/leaderboard_best4_by_ability.csv (written by
notebooks/battles.ipynb: one row per Pokémon per ability). For Pokémon
with more than one ability:
  * gaps.csv: best vs worst ability, biggest gaps first; the chart shows
    the top 20 as two dots joined by a line.
  * abilities.csv: for each ability, how much better (or worse) a Pokémon
    does with it than with its other abilities, averaged over the
    Pokémon that can have it (abilities on 3 or more such Pokémon).

    .venv/bin/python analysis/ability_impact.py
"""
import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BY_ABILITY = ROOT / "data" / "results" / "leaderboard_best4_by_ability.csv"
OUT = Path(os.environ["POST_LAB_OUT"])
TOP, MIN_POKEMON = 20, 3


def main():
    if not BY_ABILITY.exists():
        sys.exit(f"{BY_ABILITY.relative_to(ROOT)} not found; run notebooks/battles.ipynb first")
    with open(BY_ABILITY, newline="") as f:
        rows = list(csv.DictReader(f))

    by_pokemon = defaultdict(dict)
    for r in rows:
        by_pokemon[r["name"]][r["ability"]] = float(r["win_rate"])
    multi = {p: a for p, a in by_pokemon.items() if len(a) > 1}

    gaps = []
    for p, a in multi.items():
        best, worst = max(a, key=a.get), min(a, key=a.get)
        gaps.append({"pokemon": p, "best_ability": best, "best": a[best],
                     "worst_ability": worst, "worst": a[worst],
                     "gap": round(a[best] - a[worst], 4)})
    gaps.sort(key=lambda g: -g["gap"])

    effect = defaultdict(list)
    for p, a in multi.items():
        for ability, rate in a.items():
            others = [v for k, v in a.items() if k != ability]
            effect[ability].append(rate - sum(others) / len(others))
    table = sorted(({"ability": k, "pokemon": len(v),
                     "average_effect": round(sum(v) / len(v), 4)}
                    for k, v in effect.items() if len(v) >= MIN_POKEMON),
                   key=lambda r: -r["average_effect"])

    for name, data in (("gaps.csv", gaps), ("abilities.csv", table)):
        with open(OUT / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)

    print(f"{len(multi)} Pokémon have more than one ability")
    for g in gaps[:5]:
        print(f"  {g['pokemon']}: {g['best_ability']} {g['best']:.1%} vs "
              f"{g['worst_ability']} {g['worst']:.1%}")
    print("Abilities that help most (vs the same Pokémon's other abilities): "
          + ", ".join(f"{t['ability']} {t['average_effect']:+.1%}" for t in table[:5]))
    print("Abilities that hurt most: "
          + ", ".join(f"{t['ability']} {t['average_effect']:+.1%}" for t in table[-3:]))

    top = gaps[:TOP]
    points = ([{"pokemon": g["pokemon"], "which": "worst ability", "ability": g["worst_ability"],
                "win_rate": g["worst"]} for g in top]
              + [{"pokemon": g["pokemon"], "which": "best ability", "ability": g["best_ability"],
                  "win_rate": g["best"]} for g in top])
    order = [g["pokemon"] for g in top]
    y = {"field": "pokemon", "type": "nominal", "sort": order, "title": None}
    x = {"field": "win_rate", "type": "quantitative", "title": "Win rate",
         "axis": {"format": ".0%", "gridColor": "#e7e7e7"}}
    colour = {"field": "which", "type": "nominal", "title": None,
              "scale": {"domain": ["worst ability", "best ability"],
                        "range": ["#ec4647", "#2370cd"]},
              "legend": {"orient": "top"}}
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": {"text": f"The {TOP} Pokémon whose ability matters most",
                  "subtitle": "Win rate with their best and worst ability"},
        "data": {"values": points},
        "width": 480, "height": {"step": 22},
        "encoding": {"y": y, "x": x},
        "layer": [
            {"mark": {"type": "rule", "strokeWidth": 2, "color": "#c2c2c2"},
             "encoding": {"detail": {"field": "pokemon"}}},
            {"mark": {"type": "circle", "size": 90, "opacity": 1, "stroke": "#ffffff",
                      "strokeWidth": 2},
             "encoding": {"color": colour,
                          "tooltip": [{"field": "pokemon"}, {"field": "ability"},
                                      {"field": "win_rate", "format": ".1%"}]}},
        ],
        "config": {"view": {"stroke": None}, "axis": {"labelColor": "#666666",
                                                     "titleColor": "#666666",
                                                     "domainColor": "#c2c2c2"},
                   "legend": {"labelColor": "#666666"}},
    }
    (OUT / "gaps.vl.json").write_text(json.dumps(spec, indent=1))


if __name__ == "__main__":
    main()
