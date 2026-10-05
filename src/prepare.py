"""Build the modelling table: apply the Phase 2 treatments, then split.

Three jobs, in order.

1. Apply what the audit decided. The DAYS_EMPLOYED sentinel becomes null plus a
   flag, and the two tiny placeholder categories fold into their largest
   neighbour. Nothing is dropped.

2. Attach the cohort flags from bureau.csv, both definitions, so every later
   result can be cut either way.

3. Split into train and test, stratified on the target, with a fixed seed.

The split happens HERE and once. Everything after this point fits on train and
is measured on test, and no binning, no threshold and no imputation is ever
computed using a row the model will later be scored against. That is the single
rule that separates a model you can trust from a number you cannot.

    python src/prepare.py
"""
from pathlib import Path
import sys

import duckdb
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parent.parent
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"

SEED = 42
TEST_SIZE = 0.20

SENTINEL_DAYS_EMPLOYED = 365243
SECONDARY_THIN_MAX = 2          # "very few" bureau records; see docs/PHASE2.md


def load() -> pd.DataFrame:
    """application_train, with the bureau record count attached."""
    con = duckdb.connect()
    return con.sql(f"""
        WITH n AS (
            SELECT SK_ID_CURR, count(*) AS n_bureau
            FROM read_parquet('{(INTERIM / "bureau.parquet").as_posix()}')
            GROUP BY SK_ID_CURR
        )
        SELECT a.*, coalesce(n.n_bureau, 0) AS N_BUREAU
        FROM read_parquet('{(INTERIM / "application_train.parquet").as_posix()}') a
        LEFT JOIN n USING (SK_ID_CURR)
    """).df()


def treat(df: pd.DataFrame) -> pd.DataFrame:
    """Everything docs/PHASE2.md said to do, and nothing else."""
    out = df.copy()

    # a thousand years of employment is a placeholder. It marks pensioners and
    # the unemployed, who default LESS, so the fact is kept as a flag and only
    # the impossible number is removed.
    sentinel = out["DAYS_EMPLOYED"] == SENTINEL_DAYS_EMPLOYED
    out["FLAG_NOT_EMPLOYED"] = sentinel.astype(np.int8)
    out.loc[sentinel, "DAYS_EMPLOYED"] = np.nan

    # two placeholder categories, six rows between them, too few to bin
    for col, bad in (("CODE_GENDER", "XNA"), ("NAME_FAMILY_STATUS", "Unknown")):
        biggest = out.loc[out[col] != bad, col].mode().iat[0]
        out.loc[out[col] == bad, col] = biggest

    # cohort flags, both definitions
    out["THIN_FILE"] = (out["N_BUREAU"] == 0).astype(np.int8)
    out["THIN_FILE_SECONDARY"] = (out["N_BUREAU"] <= SECONDARY_THIN_MAX).astype(np.int8)

    return out


def main() -> int:
    if not (INTERIM / "application_train.parquet").exists():
        print("Run src/to_parquet.py first. See docs/GETTING-THE-DATA.md.")
        return 1

    df = treat(load())
    PROCESSED.mkdir(parents=True, exist_ok=True)

    train, test = train_test_split(
        df, test_size=TEST_SIZE, random_state=SEED, stratify=df["TARGET"]
    )
    train.to_parquet(PROCESSED / "train.parquet", index=False)
    test.to_parquet(PROCESSED / "test.parquet", index=False)

    print(f"  seed {SEED}, {int(TEST_SIZE*100)}% held out, stratified on TARGET\n")
    print(f"  {'':<10}{'rows':>9}{'default':>9}{'thin file':>11}{'thin (2-)':>11}")
    for name, part in (("train", train), ("test", test)):
        print(f"  {name:<10}{len(part):>9,}"
              f"{part['TARGET'].mean()*100:>8.2f}%"
              f"{part['THIN_FILE'].mean()*100:>10.1f}%"
              f"{part['THIN_FILE_SECONDARY'].mean()*100:>10.1f}%")

    print(f"\n  FLAG_NOT_EMPLOYED set on {int(df['FLAG_NOT_EMPLOYED'].sum()):,} rows "
          f"({df['FLAG_NOT_EMPLOYED'].mean()*100:.1f}%)")
    print(f"  DAYS_EMPLOYED nulls after treatment: "
          f"{int(df['DAYS_EMPLOYED'].isna().sum()):,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
