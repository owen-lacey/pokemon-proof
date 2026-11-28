---
type: cell
x: 1620
y: -233
w: 760
h: 200
command: node analysis/type-round-robin.js --dual
---
Monte Carlo round robin of the 18 single types plus all 153 dual types (171 contenders, 170 matches each). Each side attacks with whichever of its types hits harder; against a dual type the two multipliers are multiplied. Equal hits are a coin flip. Repeats until every mean is stable (standard error < 0.01). The matrix shows each single type against the top 20 dual types. pokemon.csv lists, per dual type in rank order, the Pokémon that have it, excluding legendaries, mythicals, Ultra Beasts and Paradox Pokémon (regional forms count; Mega, Gigantamax and Totem forms don't).
