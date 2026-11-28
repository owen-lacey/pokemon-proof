---
type: cell
x: 4820
y: -233
w: 760
h: 200
command: .venv/bin/python analysis/type_matrix_ranking.py
---
Matrix ranking of the 18 single types, and how it compares with the Monte Carlo round robin (cell rr7q2m4k). Every matchup on the type chart scores points: attacking, super effective +1, not very effective −1, no effect −2; defending, the same from the other side (resist +1, weak −1, immune +2). A type's score is attack + defence, so attack counts as much as defence. ranking.csv has both ranks and the gap; the chart joins each type's two ranks with a line.
