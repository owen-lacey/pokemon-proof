// Monte Carlo round robin of type contenders: each pair meets once, the side whose best attack
// hits the other harder wins, equal hits are a coin flip. Runs until every mean is stable.
// Default: the 18 single types. --dual: the 18 single types plus all 153 dual types.
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import assert from "node:assert/strict";
import { EXCLUDED_SPECIES } from "./excluded-species.js";

const CSV = "data/raw/pokeapi-csv";
const BATCH = 1000;
const MAX_SE = 0.01; // stop when every contender's mean wins has a standard error below this
const TOP_DUALS = 20; // matrix columns
const DUAL = process.argv.includes("--dual");

const COLOURS = {
  normal: "#A8A77A", fire: "#EE8130", water: "#6390F0", electric: "#F7D02C",
  grass: "#7AC74C", ice: "#96D9D6", fighting: "#C22E28", poison: "#A33EA1",
  ground: "#E2BF65", flying: "#A98FF3", psychic: "#F95587", bug: "#A6B91A",
  rock: "#B6A136", ghost: "#735797", dragon: "#6F35FC", dark: "#705746",
  steel: "#B7B7CE", fairy: "#D685AD",
};

const rows = (file) => readFileSync(join(CSV, file), "utf8").trim().split("\n").slice(1).map((l) => l.split(","));

// Ids 1–18 are the chart types; stellar/unknown/shadow sit outside it.
const names = Object.fromEntries(rows("types.csv").filter(([id]) => +id <= 18).map(([id, name]) => [id, name]));
const TYPES = Object.values(names);
const chart = Object.fromEntries(TYPES.map((t) => [t, {}]));
const efficacy = rows("type_efficacy.csv");
for (const [atk, def, factor] of efficacy) chart[names[atk]][names[def]] = factor / 100;

assert.equal(TYPES.length, 18);
assert.equal(efficacy.length, 324);
assert.ok(chart.fire.grass === 2 && chart.normal.ghost === 0 && chart.dragon.fairy === 0);

// A contender is a list of one or two types.
const PAIRS = TYPES.flatMap((a, i) => TYPES.slice(i + 1).map((b) => [a, b]));
const CONTENDERS = [...TYPES.map((t) => [t]), ...(DUAL ? PAIRS : [])];
const N = CONTENDERS.length;
const label = (c) => c.join("/");
assert.equal(N, DUAL ? 171 : 18);

// Best hit: the attacker's stronger type, its multiplier taken against every defending type.
const hit = (atk, def) => Math.max(...atk.map((a) => def.reduce((m, d) => m * chart[a][d], 1)));
assert.ok(hit(["water"], ["ground", "rock"]) === 4 && hit(["fire"], ["water", "grass"]) === 1);
assert.ok(hit(["electric"], ["water", "ground"]) === 0 && hit(["fire", "water"], ["grass"]) === 2);

// Every match is either decided by the chart or a coin flip, so sort them once.
const decisive = new Int32Array(N);
const losses = new Int32Array(N);
const coinFlips = new Int32Array(N);
const flipPairs = [];
for (let i = 0; i < N; i++) for (let j = i + 1; j < N; j++) {
  const [x, y] = [hit(CONTENDERS[i], CONTENDERS[j]), hit(CONTENDERS[j], CONTENDERS[i])];
  if (x === y) {
    flipPairs.push(i, j);
    coinFlips[i]++;
    coinFlips[j]++;
    continue;
  }
  const [w, l] = x > y ? [i, j] : [j, i];
  decisive[w]++;
  losses[l]++;
}
const flips = Int32Array.from(flipPairs);

const sum = new Float64Array(N);
const sumSq = new Float64Array(N);
const top = new Int32Array(N);
let runs = 0;
const se = (i) => Math.sqrt((sumSq[i] / runs - (sum[i] / runs) ** 2) / runs);

function roundRobin() {
  const wins = Int32Array.from(decisive);
  for (let k = 0; k < flips.length; k += 2) wins[flips[k + (Math.random() < 0.5 ? 0 : 1)]]++;
  const best = Math.max(...wins);
  for (let i = 0; i < N; i++) {
    sum[i] += wins[i];
    sumSq[i] += wins[i] ** 2;
    if (wins[i] === best) top[i]++;
  }
  runs++;
}

const started = performance.now();
do for (let i = 0; i < BATCH; i++) roundRobin();
while (CONTENDERS.some((_, i) => se(i) >= MAX_SE));

// Rank on exact expected wins so simulation noise can't reorder contenders with equal expectations.
// Ties go to more decisive wins (less reliance on coin flips); rows still level share a rank.
const expected = (i) => decisive[i] + coinFlips[i] / 2;
const order = CONTENDERS.map((_, i) => i).sort((a, b) => expected(b) - expected(a) || decisive[b] - decisive[a]);
const level = (a, b) => expected(a) === expected(b) && decisive[a] === decisive[b];
const rank = (k) => {
  const first = order.findIndex((i) => level(i, order[k]));
  const shared = level(order[k], order[first + 1] ?? -1) || first !== k;
  return `${shared ? "=" : ""}${first + 1}`;
};

const ranking = order.map((i, k) => {
  const c = CONTENDERS[i];
  const meanWins = sum[i] / runs;
  // The simulated mean must match the exact expectation: decisive wins plus half the coin flips.
  assert.ok(Math.abs(meanWins - expected(i)) < 0.05, label(c));
  return {
    rank: rank(k),
    type: label(c),
    decisiveWins: decisive[i],
    coinFlips: coinFlips[i],
    decisiveLosses: losses[i],
    meanWins: +meanWins.toFixed(2),
    winPct: +((meanWins / (N - 1)) * 100).toFixed(1),
    topPct: +((top[i] / runs) * 100).toFixed(1),
  };
});

const out = process.env.POST_LAB_OUT;
const header = "rank,type,decisive wins,coin flips,decisive losses,mean wins,win %,finished top %";
const csv = ranking.map((r) => Object.values(r).join(",")).join("\n");
writeFileSync(join(out, "ranking.csv"), `${header}\n${csv}\n`);

writeFileSync(join(out, "ranking.vl.json"), JSON.stringify({
  $schema: "https://vega.github.io/schema/vega-lite/v5.json",
  title: `Mean wins in a ${DUAL ? "single + dual" : "single"}-type round robin (${runs.toLocaleString("en")} runs, ${N - 1} matches each)`,
  width: 520,
  height: { step: DUAL ? 10 : 20 },
  data: { values: ranking },
  // Single types keep their type colour; dual types share one grey.
  transform: [{ calculate: "indexof(datum.type, '/') < 0 ? datum.type : 'dual'", as: "colour" }],
  mark: "bar",
  encoding: {
    y: { field: "type", type: "nominal", sort: null, title: null }, // keep the ranking's order
    x: { field: "meanWins", type: "quantitative", title: "Mean wins", scale: { domain: [0, N - 1] } },
    color: {
      field: "colour",
      scale: { domain: [...TYPES, "dual"], range: [...TYPES.map((t) => COLOURS[t]), "#6b6b6b"] },
      legend: null,
    },
    tooltip: Object.keys(ranking[0]).map((field) => ({ field })),
  },
}, null, 2));

if (DUAL) {
  writeFileSync(join(out, "matrix.html"), matrixHtml());
  writeFileSync(join(out, "pokemon.csv"), pokemonCsv());
}

console.log(`Stable after ${runs.toLocaleString("en")} round robins (every standard error < ${MAX_SE} wins) in ${((performance.now() - started) / 1000).toFixed(1)}s.`);
for (const r of ranking.slice(0, 5)) console.log(`${r.type}: ${r.meanWins} wins (top in ${r.topPct}% of runs)`);

// Every dual type in ranking order, with the Pokémon that have it, minus legendaries, mythicals,
// Ultra Beasts and Paradox Pokémon. Regional and other permanent forms count; battle-only forms
// (Mega, Gigantamax, Castform weather) don't.
function pokemonCsv() {
  const english = (file) => rows(file).filter((r) => r[1] === "9");
  const speciesName = Object.fromEntries(english("pokemon_species_names.csv").map(([id, , name]) => [id, name]));
  const formName = Object.fromEntries(english("pokemon_form_names.csv").map(([id, , , name]) => [id, name]));
  const species = rows("pokemon_species.csv");
  const excluded = new Set(species.filter((r) => r[16] === "1" || r[17] === "1" || EXCLUDED_SPECIES.has(r[1])).map((r) => r[0]));
  assert.equal(species.filter((r) => EXCLUDED_SPECIES.has(r[1])).length, EXCLUDED_SPECIES.size); // no typos in the list
  const defaultForm = Object.fromEntries(rows("pokemon_forms.csv").filter((r) => r[5] === "1").map((r) => [r[3], r]));
  const typesOf = {};
  for (const [pokemon, type] of rows("pokemon_types.csv")) (typesOf[pokemon] ??= []).push(names[type]);

  const byType = {};
  for (const [id, identifier, species, , , , , isDefault] of rows("pokemon.csv")) {
    const form = defaultForm[id];
    // Totem Pokémon are boss copies of a species already listed.
    if (excluded.has(species) || form[6] === "1" || identifier.includes("-totem") || typesOf[id].length !== 2) continue;
    const key = [...typesOf[id]].sort().join("/");
    (byType[key] ??= []).push(isDefault === "1" ? speciesName[species] : formName[form[0]]);
  }
  assert.ok(byType["flying/steel"].includes("Skarmory") && byType["fire/ghost"].includes("Alolan Marowak"));
  assert.ok(!byType["flying/steel"].includes("Celesteela") && !byType["ground/steel"].includes("Iron Treads"));
  assert.ok(!byType["dragon/flying"].includes("Mega Charizard X") && !byType["flying/psychic"]?.includes("Lugia"));

  const duals = ranking.filter((r) => r.type.includes("/"));
  const list = duals.map((r) => {
    const mons = byType[r.type.split("/").sort().join("/")] ?? [];
    assert.ok(mons.every((m) => !m.includes(",")), r.type);
    return [r.rank, r.type, r.meanWins, mons.length, mons.join("; ")].join(",");
  });
  return `rank,type,mean wins,pokémon count,pokémon\n${list.join("\n")}\n`;
}

// Rows: the 18 single types. Columns: the best-ranked dual types. Cell: the row type's result.
function matrixHtml() {
  const duals = ranking.filter((r) => r.type.includes("/")).slice(0, TOP_DUALS).map((r) => r.type.split("/"));
  const MULT = { 0: "0", 0.25: "¼", 0.5: "½", 1: "1", 2: "2", 4: "4" };
  const cap = (c) => c.map((t) => t[0].toUpperCase() + t.slice(1)).join("/");
  const bg = (c) => (c.length === 1 ? COLOURS[c[0]] : `linear-gradient(${COLOURS[c[0]]} 50%, ${COLOURS[c[1]]} 50%)`);
  const head = (c, tag) => `<${tag} style="background:${bg(c)}">${cap(c)}</${tag}>`;
  const cell = (t, d) => {
    const [x, y] = [hit([t], d), hit(d, [t])];
    const [cls, sym] = x > y ? ["win", "W"] : x < y ? ["loss", "L"] : ["flip", "="];
    return `<td class="${cls}" title="${cap([t])} hits ${MULT[x]}×, ${cap(d)} hits ${MULT[y]}×">${sym}</td>`;
  };
  return `<!doctype html><meta charset="utf-8">
<style>
  body { margin: 0; font: 12px system-ui, sans-serif; background: #1e1e1e; color: #e6e6e6; }
  table { border-collapse: collapse; }
  th, td { border: 1px solid #3a3a3a; padding: 3px 5px; text-align: center; min-width: 22px; }
  th { color: #fff; text-shadow: 0 0 2px #000; font-weight: 600; }
  thead th { writing-mode: vertical-rl; transform: rotate(180deg); padding: 6px 3px; }
  .corner { background: #1e1e1e; color: #999; text-shadow: none; writing-mode: horizontal-tb; transform: none; font-weight: 400; }
  .win { color: #6bcf7f; font-weight: 700; } .loss { color: #ff6b6b; font-weight: 700; } .flip { color: #8a8a8a; }
  p { color: #999; margin: 6px 0 0; }
</style>
<table>
  <thead><tr><th class="corner">SINGLE ↓ / DUAL →</th>${duals.map((d) => head(d, "th")).join("")}</tr></thead>
  <tbody>${TYPES.map((t) => `<tr>${head([t], "th")}${duals.map((d) => cell(t, d)).join("")}</tr>`).join("\n")}</tbody>
</table>
<p>Top ${TOP_DUALS} dual types by mean wins, best on the left. Each cell is the row type's result: W win, L loss, = coin flip. Hover for both best hits.</p>
<script>
  new ResizeObserver(() => parent.postMessage({ type: "post-lab:height", height: document.documentElement.getBoundingClientRect().height }, "*")).observe(document.documentElement);
</script>
`;
}
