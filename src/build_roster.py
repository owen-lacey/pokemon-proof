"""Build the level-50 roster and movesets in data/pokemon.duckdb.

Requires the raw tables (run src/load_raw.py first).

    .venv/bin/python src/build_roster.py
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "pokemon.duckdb"
SQL = Path(__file__).with_name("build_roster.sql")
EXCLUDED = ROOT / "data" / "excluded-species.csv"  # Ultra Beasts and Paradox Pokémon


def build(con, progress=None) -> None:
    """Create game_choice, move_info, roster, learnset_l50, moveset, type_chart.

    `progress` optionally wraps the list of SQL statements (e.g. tqdm) so
    each table shows up as a step.
    """
    con.execute("CREATE OR REPLACE TABLE excluded_species AS "
                "SELECT * FROM read_csv(?, header=true)", [str(EXCLUDED)])
    statements = con.extract_statements(SQL.read_text())
    for stmt in (progress(statements, desc="building tables", unit="table")
                 if progress else statements):
        con.execute(stmt)


def main() -> None:
    con = duckdb.connect(str(DB))
    build(con)
    n, main_series = con.execute(
        "SELECT count(*), count(*) FILTER (WHERE g.is_main_series) "
        "FROM roster r JOIN game_choice g USING (version_group_id)"
    ).fetchone()
    print(f"roster: {n} Pokémon ({n - main_series} using a spin-off moveset)")
    print(con.sql("SELECT game, count(*) AS pokemon FROM roster GROUP BY 1 ORDER BY 2 DESC"))


if __name__ == "__main__":
    main()
