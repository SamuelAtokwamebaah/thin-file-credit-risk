"""Convert the raw CSVs to Parquet, once.

Everything downstream reads the Parquet files, not the CSVs. Two reasons, and
only one of them is speed.

The machine this was built on had about 2.4 GB of RAM free. Loading
application_train.csv naively with pandas costs roughly 1.5 to 2 GB, which is
close enough to that ceiling to be unreliable. Parquet is columnar, so a query
that touches four columns reads four columns off the disk and nothing else. The
whole table is never resident.

The second reason is that Parquet carries its types. A CSV does not, so every
tool that opens it guesses again, and two tools can guess differently about the
same column. Converting once fixes the types in one place.

Run from the repository root:

    python src/to_parquet.py
"""
from pathlib import Path
import sys
import time

import duckdb

# run_all.py launches every step with `python -I`, and isolated mode leaves the
# script's own directory OUT of sys.path, so a bare `from artefacts import ...`
# raises ModuleNotFoundError. Every other module here that imports a sibling
# carries this line. This one did not, and the reason nobody noticed is in
# entry 19 of docs/verification.md.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from artefacts import confirm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"

FILES = ["application_train", "application_test", "bureau",
         "previous_application"]


def main() -> int:
    INTERIM.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()

    missing = [f for f in FILES if not (RAW / f"{f}.csv").exists()]
    if missing:
        print("Missing from data/raw/: " + ", ".join(f"{m}.csv" for m in missing))
        print("See docs/GETTING-THE-DATA.md.")
        return 1

    for name in FILES:
        src = RAW / f"{name}.csv"
        dst = INTERIM / f"{name}.parquet"
        t0 = time.time()
        con.execute(
            f"COPY (SELECT * FROM read_csv_auto('{src.as_posix()}', "
            f"sample_size=-1)) TO '{dst.as_posix()}' "
            f"(FORMAT PARQUET, COMPRESSION ZSTD)"
        )
        confirm(dst, expect_under=INTERIM)
        rows, cols = con.execute(
            f"SELECT count(*), count(*) FROM read_parquet('{dst.as_posix()}')"
        ).fetchone()[0], len(
            con.execute(f"DESCRIBE SELECT * FROM read_parquet('{dst.as_posix()}')").fetchall()
        )
        print(
            f"  {name:<20} {rows:>9,} rows x {cols:>3} cols   "
            f"{src.stat().st_size/1e6:>6.1f}MB csv -> "
            f"{dst.stat().st_size/1e6:>6.1f}MB parquet   "
            f"{time.time()-t0:>4.0f}s"
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
