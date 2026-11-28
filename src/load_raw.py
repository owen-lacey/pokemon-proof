"""Load every PokéAPI CSV in data/raw/pokeapi-csv into data/pokemon.duckdb.

Each CSV becomes a table of the same name (pokemon.csv -> pokemon).
The database is a build artefact: delete it and re-run to rebuild.

    .venv/bin/python src/load_raw.py
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "pokeapi-csv"
DB = ROOT / "data" / "pokemon.duckdb"


def load_all(con, progress=None) -> int:
    """Load every CSV into `con`. `progress` optionally wraps the file list
    (e.g. tqdm) to show progress. Returns the number of tables loaded."""
    files = sorted(RAW.glob("*.csv"))
    for f in (progress(files) if progress else files):
        # sample_size=-1 reads the whole file before choosing column types,
        # so a column that is empty for the first few thousand rows isn't
        # mistaken for text.
        con.execute(
            f"CREATE OR REPLACE TABLE {f.stem} AS "
            f"SELECT * FROM read_csv(?, header=true, sample_size=-1)",
            [str(f)],
        )
    return len(files)


def main() -> None:
    con = duckdb.connect(str(DB))
    n = load_all(con)
    print(f"loaded {n} tables into {DB.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
