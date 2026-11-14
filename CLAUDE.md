# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A data analysis project, written up later as a blog post, that asks which Pokémon type is objectively "best". Two collaborators work in it.

- **Method**: rank the types two ways and compare the results:
  - **Monte Carlo**: simulate thousands of random type-vs-type tournaments.
  - **Matrix**: score every matchup with the type-effectiveness chart and sum the scores into a ranking.
  - If the two agree, that's the result. If they disagree, that's worth writing up as well.
- **Scoring**: defence alone isn't enough. Steel wins on resistances, so attack must be weighted too.
- **Scope order**: single types on type effectiveness alone come first. After that, in order: dual-type combinations, then weighting by average stats per type, then movesets (latest generation only; egg moves and TMs are optional).
- **Exclusions**: legendary Pokémon.
- **Data source**: PokéAPI (types, stats, moves).
- **Workflow**: get the data first, explore it on the board, and only then write.
- **Audience**: an intelligent reader who isn't into maths. Findings must be explainable without heavy notation.

## post-lab board

Exploration and visualisations go on the post-lab board in `.post-lab/`, not in loose scripts or notebooks. post-lab is linked from the sibling repo (`link:../post-lab`).

- Run the board with `pnpm lab`, which serves http://127.0.0.1:4873. The port is pinned because other repos use the default port. Use `pnpm lab`, not `npx post-lab`: the repo pins pnpm through `devEngines`, so npx fails.
- To pick up post-lab changes, run `pnpm build` in `../post-lab` and restart `pnpm lab`.
- Before touching the board, read `.post-lab/README.md`. It is regenerated on every launch and is the source of truth for the item file format. The `post-lab` skill in `.claude/skills/` points to it.
- Code cells run a shell command from the repo root and write their output to `$POST_LAB_OUT`, which is `.post-lab/outputs/<cell-id>/`. Output is committed to git. Output renders by file extension: `.vl.json` as a Vega-Lite chart, `.csv` and `.json` as tables, plus images, `.html` and `.md`.
