---
type: Game Mechanic
title: Expected power
description: Power × accuracy × STAB, a fairer number than raw power for comparing moves.
tags: [moves, phase-4]
status: draft
generated: { by: claude-code/claude-opus-5-5, at: "2026-11-28T18:40:36Z" }
---

Raw power overstates inaccurate moves. A fairer number for comparing moves is:

```
expected power = power × accuracy × STAB
```

Fire Blast (110 power, 85% accuracy) has an expected 93.5 before [STAB](../damage/stab.md), barely above Flamethrower's 90 × 100% = 90. Its 15% chance to miss altogether is a separate risk.

This is the analysis's own measure, not a game mechanic. The inputs are in [move properties](move-properties.md).

# Why it matters for ranking

In phase 4, rank each Pokémon's moves by expected power to pick its best STAB move and best [coverage](coverage.md) moves. The Monte Carlo method can roll accuracy directly instead.
