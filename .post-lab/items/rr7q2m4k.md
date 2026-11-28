---
type: cell
x: 940
y: -233
w: 640
h: 200
command: node analysis/type-round-robin.js
---
Monte Carlo round robin of the 18 single types. Each pair meets once; the type whose attack hits the other harder wins, equal hits are a coin flip. Repeats until every type's mean wins is stable (standard error < 0.01).
