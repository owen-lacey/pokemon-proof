// Cross-references type-only strength (the dual-type round robin, cell dr2v8n5c) with how the best
// real Pokémon of each type combination, with its best ability, does in the battle sim
// (data/results/leaderboard_best4.csv).
// Both are turned into percentiles among the combinations real Pokémon have; the gap between them
// shows types that are strong on paper but lack a strong Pokémon, and the converse.
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import assert from "node:assert/strict";

const TOP = 12; // rows printed and labelled each way

const csv = (file) => {
  const [header, ...lines] = readFileSync(file, "utf8").trim().split("\n");
  const keys = header.split(",");
  // Split on commas outside double quotes (all_abilities is a quoted list).
  const fields = (l) => l.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/);
  return lines.map((l) => Object.fromEntries(fields(l).map((v, i) => [keys[i], v])));
};
const key = (types) => types.filter(Boolean).sort().join("/");

const typeWinPct = new Map(csv(".post-lab/outputs/dr2v8n5c/ranking.csv")
  .map((r) => [key(r.type.split("/")), +r["win %"]]));
assert.equal(typeWinPct.size, 171);

// Best Pokémon per combination, plus how many Pokémon have it.
const best = new Map();
for (const p of csv("data/results/leaderboard_best4.csv")) {
  const k = key([p.type1, p.type2]);
  assert.ok(p.best_ability, `no ability for ${p.name}`);
  const b = best.get(k) ?? { rate: -1, count: 0 };
  b.count++;
  if (+p.win_rate > b.rate) Object.assign(b, { name: p.name, ability: p.best_ability, rate: +p.win_rate });
  best.set(k, b);
}

// Percentile among the combinations real Pokémon have; ties share the midpoint.
const percentile = (values) => values.map((v) => {
  const below = values.filter((w) => w < v).length;
  const equal = values.filter((w) => w === v).length - 1;
  return Math.round((100 * (below + equal / 2)) / (values.length - 1));
});
assert.deepEqual(percentile([1, 2, 2, 3]), [0, 50, 50, 100]);

const combos = [...best.keys()];
const typePct = percentile(combos.map((k) => typeWinPct.get(k)));
const pokePct = percentile(combos.map((k) => best.get(k).rate));
const rows = combos.map((k, i) => ({
  type: k,
  "type win %": typeWinPct.get(k),
  "type percentile": typePct[i],
  "best pokémon": best.get(k).name,
  ability: best.get(k).ability,
  "best win %": +(100 * best.get(k).rate).toFixed(1),
  "pokémon percentile": pokePct[i],
  gap: pokePct[i] - typePct[i],
  "pokémon count": best.get(k).count,
})).sort((a, b) => a.gap - b.gap);
assert.ok(rows.every((r) => r["type win %"] !== undefined));

const out = process.env.POST_LAB_OUT;
const cols = Object.keys(rows[0]);
writeFileSync(join(out, "gap.csv"), `${cols.join(",")}\n${rows.map((r) => cols.map((c) => r[c]).join(",")).join("\n")}\n`);

// Interactive chart: pick a type to highlight every combination containing it, or set a minimum
// number of Pokémon to hide thin combinations.
const extreme = new Set([...rows.slice(0, TOP), ...rows.slice(-TOP)].map((r) => r.type));
const points = rows.map((r) => ({ ...r, extreme: extreme.has(r.type) }));
const types = [...new Set(rows.flatMap((r) => r.type.split("/")))].sort();
// Each name is a faint watermark in its quadrant's centre, drawn behind the points.
const quadrant = (name, x0, y0, fill) => ({ name, x0, x1: x0 + 50, y0, y1: y0 + 50, fill, lx: x0 + 25, ly: y0 + 25 });
const QUADRANTS = [
  quadrant("Buffed", 0, 50, "#2166ac"), // weak typing, strong Pokémon
  quadrant("Strong all round", 50, 50, "#888888"),
  quadrant("Weak all round", 0, 0, "#888888"),
  quadrant("Nerfed", 50, 0, "#b2182b"), // strong typing, weak Pokémon
];
const pointLabels = (side, align, dx) => ({
  transform: [
    { filter: `datum.shown && (datum.extreme || typeFilter != 'all') && ${side}` },
    { calculate: "datum.type + ' (' + datum['best pokémon'] + ')'", as: "label" },
  ],
  mark: { type: "text", align, dx, fontSize: 9 },
  encoding: { text: { field: "label" } },
});
const shown = "(typeFilter == 'all' || indexof(split(datum.type, '/'), typeFilter) >= 0) && datum['pokémon count'] >= minCount";
writeFileSync(join(out, "gap.vl.json"), JSON.stringify({
  $schema: "https://vega.github.io/schema/vega-lite/v6.json",
  width: 700, height: 500,
  params: [
    { name: "typeFilter", value: "all", bind: { input: "select", options: ["all", ...types], name: "Type: " } },
    { name: "minCount", value: 1, bind: { input: "range", min: 1, max: 10, step: 1, name: "Min Pokémon with this type: " } },
  ],
  data: { values: points },
  transform: [{ calculate: shown, as: "shown" }],
  encoding: {
    x: { field: "type percentile", type: "quantitative", title: "Type-only strength (percentile)", scale: { domain: [0, 100] } },
    y: { field: "pokémon percentile", type: "quantitative", title: "Best real Pokémon (percentile)", scale: { domain: [0, 100] } },
  },
  layer: [
    // Quadrants split at the median of each axis, shaded with the gap colours (blue up, red down).
    {
      data: { values: QUADRANTS },
      mark: { type: "rect", opacity: 0.08 },
      encoding: {
        x: { field: "x0", type: "quantitative" }, x2: { field: "x1" },
        y: { field: "y0", type: "quantitative" }, y2: { field: "y1" },
        color: { field: "fill", type: "nominal", scale: null },
      },
    },
    {
      data: { values: QUADRANTS },
      mark: { type: "text", fontSize: 30, fontWeight: "bold", opacity: 0.18 },
      encoding: {
        x: { field: "lx", type: "quantitative" }, y: { field: "ly", type: "quantitative" },
        text: { field: "name" },
        color: { field: "fill", type: "nominal", scale: null },
      },
    },
    { mark: { type: "rule", color: "#888", opacity: 0.5 }, data: { values: [{}] }, encoding: { x: { datum: 50 }, y: { datum: 0 }, y2: { datum: 100 } } },
    { mark: { type: "rule", color: "#888", opacity: 0.5 }, data: { values: [{}] }, encoding: { y: { datum: 50 }, x: { datum: 0 }, x2: { datum: 100 } } },
    { mark: { type: "rule", strokeDash: [4, 4], color: "#888" }, data: { values: [{}] }, encoding: { x: { datum: 0 }, y: { datum: 0 }, x2: { datum: 100 }, y2: { datum: 100 } } },
    {
      mark: { type: "circle", stroke: "#fff", strokeWidth: 0.5 },
      encoding: {
        // Area grows with the number of Pokémon; a lone Pokémon still gets a visible dot.
        size: { field: "pokémon count", type: "quantitative", scale: { range: [40, 900], zero: false }, title: "Pokémon" },
        color: { field: "gap", type: "quantitative", scale: { scheme: "redblue", domainMid: 0 }, title: "gap" },
        opacity: { condition: { test: "datum.shown", value: 0.9 }, value: 0.08 },
        tooltip: cols.map((c) => ({ field: c })),
      },
    },
    // Label the extremes by default, or every match once a type is picked. Points on the right
    // half get their label on the left so it isn't clipped by the chart edge.
    pointLabels("datum['type percentile'] < 50", "left", 6),
    pointLabels("datum['type percentile'] >= 50", "right", -6),
  ],
}, null, 1));

const line = (r) => `  ${r.type.padEnd(17)} type ${String(r["type percentile"]).padStart(3)} → pokémon ${String(r["pokémon percentile"]).padStart(3)}  (best: ${r["best pokémon"]} with ${r.ability}, ${r["best win %"]}%, ${r["pokémon count"]} Pokémon)`;
console.log(`${rows.length} type combinations that real Pokémon have.\n\nStrong on paper, weak in practice:`);
rows.slice(0, TOP).forEach((r) => console.log(line(r)));
console.log("\nWeak on paper, strong in practice:");
rows.slice(-TOP).reverse().forEach((r) => console.log(line(r)));
