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
import json
import sys

import duckdb
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"

SEED = 42
TEST_SIZE = 0.20

SENTINEL_DAYS_EMPLOYED = 365243
SECONDARY_THIN_MAX = 2          # "very few" bureau records; see docs/PHASE2.md


def load() -> pd.DataFrame:
    """application_train, with the bureau record count attached, in a fixed order.

    THE ORDER BY IS LOAD-BEARING. Without it this query returned rows in
    whatever order a parallel hash join happened to produce, and that order
    varied between runs on the same machine with the same inputs. Three
    consecutive runs gave two different orderings.

    train_test_split's random_state pins which POSITIONS go to test, not which
    rows. Feed it a differently ordered frame and it selects different rows, so
    the split moved every time the pipeline ran, and with it every metric in
    the project. Two runs on 11 November 2026 produced test AUCs of 0.7435 and
    0.7412 and dropped a different number of sign-flipped features.

    docs/AUDIT.md listed reproducibility under "what holds up", on the grounds
    that every seed is fixed. Every seed was fixed. The ordering the seeds act
    on was not, which is a different thing and is the one that mattered.
    """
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
        ORDER BY a.SK_ID_CURR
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

    raw = load()
    # load() attaches N_BUREAU, so the raw file's own width is one less. Phase 2
    # and Phase 5 both quote "122 columns" and nothing stored it.
    raw_columns = int(raw.shape[1] - 1)
    df = treat(raw)

    # Before anything is written. The split below, and every figure that comes
    # after it, rests on these being true, and each one has a cheap answer.
    checks.rows(df, checks.APPLICATION_TRAIN_ROWS, "application_train rows")
    checks.no_dupes(df)
    # Before the split, and the most important line in this file. The seed
    # pins which positions are held out; only this pins which rows.
    order = checks.row_order(df, expected_sha256_16=checks.ROW_ORDER_SHA)
    checks.binary(df)
    checks.in_range(df, "DAYS_EMPLOYED", high=0)   # the sentinel is now null
    checks.nested_cohorts(df)

    PROCESSED.mkdir(parents=True, exist_ok=True)

    train, test = train_test_split(
        df, test_size=TEST_SIZE, random_state=SEED, stratify=df["TARGET"]
    )

    # Stratifying is meant to carry the default rate into both halves. That is
    # a claim about the result, so it is tested rather than assumed, and the
    # halves are proved disjoint because all the leakage discipline downstream
    # depends on this one split and nothing re-checks it.
    checks.rows(train, checks.TRAIN_ROWS, "train rows")
    checks.rows(test, checks.TEST_ROWS, "test rows")
    checks.split_disjoint(train, test)
    for part in (train, test):
        checks.rate(part, "TARGET", checks.TARGET_RATE, tol=5e-4,
                    what="the split moved the default rate")

    train.to_parquet(PROCESSED / "train.parquet", index=False)
    test.to_parquet(PROCESSED / "test.parquet", index=False)

    # The split's own facts, written down. Everything below printed to the
    # terminal and nowhere else, so the row counts and default rates that the
    # Phase documents quote had no store to be checked against. src/reconcile.py
    # could not account for 8.07%, the overall default rate, which is the single
    # most quoted number in the project.
    store = {
        "seed": SEED,
        "test_size": TEST_SIZE,
        "application_train_rows": len(df),
        "train_rows": len(train),
        "test_rows": len(test),
        "default_rate": float(df["TARGET"].mean()),
        "default_rate_pct": 100 * float(df["TARGET"].mean()),
        "repaid_rate_pct": 100 * (1 - float(df["TARGET"].mean())),
        "columns": int(df.shape[1]),
        "raw_columns": raw_columns,
        "flag_not_employed_rows": int(df["FLAG_NOT_EMPLOYED"].sum()),
        "days_employed_nulls": int(df["DAYS_EMPLOYED"].isna().sum()),
    }
    for part_name, part in (("train", train), ("test", test)):
        store[part_name] = {
            "rows": len(part),
            "default_rate_pct": 100 * float(part["TARGET"].mean()),
            "thin_file_pct": 100 * float(part["THIN_FILE"].mean()),
            "thin_file_secondary_pct": 100 * float(part["THIN_FILE_SECONDARY"].mean()),
        }
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "prepare_metrics.json").write_text(
        json.dumps(store, indent=2) + "\n", encoding="utf-8", newline="\n")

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
