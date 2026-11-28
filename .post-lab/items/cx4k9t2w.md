---
type: note
x: 1620
y: -784
w: 762
h: 511
color: blue
---
How to read ranking.csv (both round-robin cells)

Each row is one contender, a single or dual type. In one round robin it plays every other contender once: 17 matches in phase 1, 170 in phase 2.

rank: sorted by exact expected wins (decisive wins + half the coin flips), then by more decisive wins, since those don't rely on luck. Rows still level share a rank, shown as "=2". Simulated mean wins can differ from the exact figure by about ±0.02, so that column can look slightly out of order.
type: the contender.
decisive wins: matches it always wins, because its best hit beats the opponent's best hit. Same in every run.
coin flips: matches where both best hits are equal, so the winner is random. It wins each one half the time.
decisive losses: matches it always loses. Decisive wins + coin flips + decisive losses = matches played.
mean wins: its average number of wins per round robin across all the simulated runs. This works out to decisive wins + half the coin flips, and the script checks that it does.
win %: mean wins ÷ matches played.
finished top %: share of runs where it had the most wins, ties included, so the column can add up to more than 100%.

Example, Flying/Ground: 91 sure wins + half of 49 coin flips = 115.5 mean wins, and 115.5 ÷ 170 = 67.9%.
