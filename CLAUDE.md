# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A data analysis project, written up later as a blog post, that asks which Pokémon is objectively "best". Types are the first input to that question, not the whole of it. Two collaborators work in it.

- **Method**: at every stage, rank the contenders (types first, individual Pokémon last) two ways and compare the results:
  - **Monte Carlo**: simulate thousands of random head-to-head tournaments.
  - **Matrix**: score every matchup and sum the scores into a ranking.
  - If the two agree, that's the result. If they disagree, that's worth writing up as well.
- **Scoring**: defence alone isn't enough. Steel wins on resistances, so attack must be weighted too.
- **Scope order**: single types on type effectiveness alone come first. After that, in order: dual-type combinations, then weighting by average stats per type, then movesets (latest generation only; egg moves and TMs are optional), then individual Pokémon ranked on their own types, stats and movesets.
- **Exclusions**: legendary Pokémon, at every stage.
- **Data source**: PokéAPI (Pokémon, types, stats, moves).
- **Workflow**: get the data first, explore it on the board, and only then write.
- **Audience**: an intelligent reader who isn't into maths. Findings must be explainable without heavy notation.
- **Game mechanics**: `docs/mechanics/` is an [OKF v0.3](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) knowledge bundle of the game rules and open modelling decisions, one concept per file. Start from `docs/mechanics/index.md` before modelling a mechanic. New concepts follow the existing frontmatter pattern, cite sources as `[^id]` footnotes, and get a `log.md` entry.

## post-lab board

Exploration and visualisations go on the post-lab board in `.post-lab/`, not in loose scripts or notebooks. post-lab is an npm dev dependency.

- Run the board with `pnpm lab`, which serves http://127.0.0.1:4873. The port is pinned because other repos use the default port. Use `pnpm lab`, not `npx post-lab`: the repo pins pnpm through `devEngines`, so npx fails.
- To pick up a new post-lab release, run `pnpm update post-lab` and restart `pnpm lab`.
- Before touching the board, read `.post-lab/README.md`. It is regenerated on every launch and is the source of truth for the item file format. The `post-lab` skill in `.claude/skills/` points to it.
- Code cells run a shell command from the repo root and write their output to `$POST_LAB_OUT`, which is `.post-lab/outputs/<cell-id>/`. Output is committed to git. Output renders by file extension: `.vl.json` as a Vega-Lite chart, `.csv` and `.json` as tables, plus images, `.html` and `.md`.
