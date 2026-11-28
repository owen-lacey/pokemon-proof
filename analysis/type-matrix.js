// Single-type effectiveness matrix from PokéAPI: rows attack, columns defend.
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import assert from "node:assert/strict";

// Standard chart order, with Dark, Steel, Fairy last.
const TYPES = [
  "normal", "fire", "water", "electric", "grass", "ice", "fighting", "poison", "ground",
  "flying", "psychic", "bug", "rock", "ghost", "dragon", "dark", "steel", "fairy",
];

const COLOURS = {
  normal: "#A8A77A", fire: "#EE8130", water: "#6390F0", electric: "#F7D02C",
  grass: "#7AC74C", ice: "#96D9D6", fighting: "#C22E28", poison: "#A33EA1",
  ground: "#E2BF65", flying: "#A98FF3", psychic: "#F95587", bug: "#A6B91A",
  rock: "#B6A136", ghost: "#735797", dragon: "#6F35FC", dark: "#705746",
  steel: "#B7B7CE", fairy: "#D685AD",
};

const LABEL = { 0: "0", 0.5: "½", 1: "", 2: "2" };

async function fetchRelations(type) {
  const res = await fetch(`https://pokeapi.co/api/v2/type/${type}`);
  if (!res.ok) throw new Error(`PokéAPI ${type}: ${res.status}`);
  const { damage_relations: r } = await res.json();
  const row = Object.fromEntries(TYPES.map((t) => [t, 1]));
  for (const { name } of r.double_damage_to) row[name] = 2;
  for (const { name } of r.half_damage_to) row[name] = 0.5;
  for (const { name } of r.no_damage_to) row[name] = 0;
  return row;
}

const rows = await Promise.all(TYPES.map(fetchRelations));
const matrix = Object.fromEntries(TYPES.map((t, i) => [t, rows[i]]));

// Self-check against well-known matchups.
assert.ok(matrix.fire.grass === 2 && matrix.normal.ghost === 0 && matrix.dragon.fairy === 0);

const cap = (t) => t[0].toUpperCase() + t.slice(1);
const head = (t, tag) => `<${tag} style="background:${COLOURS[t]}">${cap(t)}</${tag}>`;
const html = `<!doctype html><meta charset="utf-8">
<style>
  body { margin: 0; font: 12px system-ui, sans-serif; background: #1e1e1e; color: #e6e6e6; }
  table { border-collapse: collapse; }
  th, td { border: 1px solid #3a3a3a; padding: 3px 5px; text-align: center; min-width: 22px; }
  th { color: #fff; text-shadow: 0 0 2px #000; font-weight: 600; }
  thead th { writing-mode: vertical-rl; transform: rotate(180deg); padding: 6px 3px; }
  .corner { background: #1e1e1e; color: #999; text-shadow: none; writing-mode: horizontal-tb; transform: none; font-weight: 400; }
  .v2 { font-weight: 700; } .v0\\.5 { color: #8a8a8a; } .v0 { color: #ff6b6b; font-weight: 700; }
</style>
<table>
  <thead><tr><th class="corner">ATK ↓ / DEF →</th>${TYPES.map((t) => head(t, "th")).join("")}</tr></thead>
  <tbody>${TYPES.map((a) => `<tr>${head(a, "th")}${TYPES.map((d) => `<td class="v${matrix[a][d]}">${LABEL[matrix[a][d]]}</td>`).join("")}</tr>`).join("\n")}</tbody>
</table>
<script>
  new ResizeObserver(() => parent.postMessage({ type: "post-lab:height", height: document.documentElement.getBoundingClientRect().height }, "*")).observe(document.documentElement);
</script>
`;
writeFileSync(join(process.env.POST_LAB_OUT, "matrix.html"), html);
