"""Matrix ranking of the 18 single types, compared with the Monte Carlo round robin.

Scores every matchup on the type chart, in points a reader can count:
  attacking:  super effective +1, not very effective -1, no effect -2
  defending:  the same from the defender's side (resisting a type +1,
              being weak to it -1, being immune +2)
A type's score is its attack points plus its defence points, so attack and
defence count equally (defence alone would crown Steel on resistances).

Reads the type chart from data/raw/pokeapi-csv and the Monte Carlo ranking
from the single-type round-robin cell's output (.post-lab/outputs/rr7q2m4k).
Writes ranking.csv and agreement.vl.json to $POST_LAB_OUT.

    .venv/bin/python analysis/type_matrix_ranking.py
"""
import csv
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "pokeapi-csv"
MONTE_CARLO = ROOT / ".post-lab" / "outputs" / "rr7q2m4k" / "ranking.csv"
OUT = Path(os.environ["POST_LAB_OUT"])

COLOURS = {
    "normal": "#A8A77A", "fire": "#EE8130", "water": "#6390F0", "electric": "#F7D02C",
    "grass": "#7AC74C", "ice": "#96D9D6", "fighting": "#C22E28", "poison": "#A33EA1",
    "ground": "#E2BF65", "flying": "#A98FF3", "psychic": "#F95587", "bug": "#A6B91A",
    "rock": "#B6A136", "ghost": "#735797", "dragon": "#6F35FC", "dark": "#705746",
    "steel": "#B7B7CE", "fairy": "#D685AD",
}
POINTS = {200: 1, 100: 0, 50: -1, 0: -2}  # damage_factor -> attacker's points


def read(name):
    with open(RAW / name, newline="") as f:
        return list(csv.DictReader(f))


def competition_rank(values):
    """1, 2, 2, 4 ... for descending values (ties share the best rank)."""
    order = sorted(values, reverse=True)
    return [order.index(v) + 1 for v in values]


def main():
    names = {t["id"]: t["identifier"] for t in read("types.csv") if t["identifier"] in COLOURS}
    attack = {t: 0 for t in names.values()}
    defence = {t: 0 for t in names.values()}
    for row in read("type_efficacy.csv"):
        a, d = names.get(row["damage_type_id"]), names.get(row["target_type_id"])
        if a and d:
            p = POINTS[int(row["damage_factor"])]
            attack[a] += p
            defence[d] -= p
    assert len(attack) == 18

    types = list(attack)
    total = [attack[t] + defence[t] for t in types]
    ranks = competition_rank(total)

    with open(MONTE_CARLO, newline="") as f:
        mc = {r["type"]: int(r["rank"].lstrip("=")) for r in csv.DictReader(f)}

    rows = sorted(
        ({"type": t, "attack": attack[t], "defence": defence[t], "score": s,
          "matrix_rank": r, "monte_carlo_rank": mc[t], "difference": mc[t] - r}
         for t, s, r in zip(types, total, ranks)),
        key=lambda r: (r["matrix_rank"], r["type"]))

    with open(OUT / "ranking.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # Spearman rank correlation, with the plain-language summary printed
    n = len(rows)
    mr = [r["matrix_rank"] for r in rows]
    cr = [r["monte_carlo_rank"] for r in rows]
    mean_m, mean_c = sum(mr) / n, sum(cr) / n
    cov = sum((a - mean_m) * (b - mean_c) for a, b in zip(mr, cr))
    rho = cov / (sum((a - mean_m) ** 2 for a in mr) * sum((b - mean_c) ** 2 for b in cr)) ** 0.5
    within2 = sum(abs(r["difference"]) <= 2 for r in rows)
    print(f"Matrix top 3: {', '.join(r['type'] for r in rows[:3])}")
    print(f"Rank correlation with the Monte Carlo round robin: {rho:.2f}")
    print(f"{within2} of 18 types are within 2 places of their Monte Carlo rank")
    for r in sorted(rows, key=lambda r: -abs(r["difference"]))[:3]:
        print(f"  biggest gap: {r['type']} (matrix {r['matrix_rank']}, Monte Carlo {r['monte_carlo_rank']})")

    long = ([{"type": r["type"], "method": "Matrix", "rank": r["matrix_rank"],
              "score": r["score"]} for r in rows]
            + [{"type": r["type"], "method": "Monte Carlo", "rank": r["monte_carlo_rank"],
                "score": r["score"]} for r in rows])
    colour = {"field": "type", "type": "nominal", "legend": None,
              "scale": {"domain": list(COLOURS), "range": list(COLOURS.values())}}
    y = {"field": "rank", "type": "quantitative", "title": "Rank (1 = best)",
         "scale": {"domain": [18.5, 0.5], "nice": False},
         "axis": {"values": list(range(1, 19)), "grid": False}}
    x = {"field": "method", "type": "nominal", "title": None, "sort": ["Matrix", "Monte Carlo"],
         "scale": {"padding": 1.6}, "axis": {"labelAngle": 0, "labelFontSize": 12, "orient": "top"}}
    tooltip = [{"field": "type"}, {"field": "method"}, {"field": "rank"},
               {"field": "score", "title": "matrix score"}]
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": {"text": "Do the two methods agree? Single-type ranks",
                  "subtitle": f"Rank correlation {rho:.2f}. Lines that stay flat agree; "
                              "steep lines are types the methods disagree on."},
        "width": 420, "height": 460,
        "data": {"values": long},
        "encoding": {"x": x, "y": y},
        "layer": [
            {"mark": {"type": "line", "strokeWidth": 2},
             "encoding": {"detail": {"field": "type"}, "color": colour}},
            {"mark": {"type": "circle", "size": 90, "opacity": 1, "stroke": "#ffffff",
                      "strokeWidth": 2},
             "encoding": {"color": colour, "tooltip": tooltip}},
            {"transform": [{"filter": "datum.method == 'Matrix'"}],
             "mark": {"type": "text", "align": "right", "dx": -10, "fontSize": 11,
                      "color": "#191919"},
             "encoding": {"text": {"field": "type"}}},
            {"transform": [{"filter": "datum.method == 'Monte Carlo'"}],
             "mark": {"type": "text", "align": "left", "dx": 10, "fontSize": 11,
                      "color": "#191919"},
             "encoding": {"text": {"field": "type"}}},
        ],
        "config": {"view": {"stroke": None}, "axis": {"labelColor": "#666666",
                                                     "titleColor": "#666666",
                                                     "domainColor": "#c2c2c2"}},
    }
    (OUT / "agreement.vl.json").write_text(json.dumps(spec, indent=1))


if __name__ == "__main__":
    main()
