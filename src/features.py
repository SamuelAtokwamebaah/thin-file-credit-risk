"""Phase 6, third sub-test: alternative features, and whether they narrow the gap.

THE HYPOTHESIS, AND WHY IT HAS A PREMISE

"Thin file" means no record at the credit BUREAU. It does not mean no record at
all. sql/06_in_house_history.sql establishes that 94.4% of thin-file applicants
have prior applications with this lender, against 94.7% of thick-file ones.
Coverage is essentially identical. Compare EXT_SOURCE_3, available for 3.1% of
them.

So the information needed to judge these people exists. It is simply not bureau
information. This module builds two kinds of feature that do not depend on an
outside credit file:

  RATIOS from the application itself. Affordability is a relationship between
  numbers the applicant supplies, not a lookup. Credit to income, annuity to
  income, the implied term. Everyone has these; nobody needs a bureau for them.

  IN-HOUSE BEHAVIOUR from previous_application. What this lender has already
  seen: how often they applied, how often they were approved or refused, how
  much they asked for against how much they got. That last one is a rationing
  signal, and it is the lender's own earlier judgement made into a number.

Everything is prefixed MIT_ so the mitigation set is identifiable in any later
table, and so that nothing silently leaks into the baseline.

    python src/features.py
"""
from pathlib import Path
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"

EPS = 1e-6


def prev_aggregates() -> pd.DataFrame:
    """One row per applicant, summarising this lender's own history with them."""
    return duckdb.sql(f"""
        SELECT
            SK_ID_CURR,
            count(*)                                      AS MIT_PREV_COUNT,
            avg((NAME_CONTRACT_STATUS = 'Approved')::INT) AS MIT_PREV_APPROVED_RATE,
            avg((NAME_CONTRACT_STATUS = 'Refused')::INT)  AS MIT_PREV_REFUSED_RATE,
            avg(AMT_CREDIT)                               AS MIT_PREV_CREDIT_MEAN,
            max(AMT_CREDIT)                               AS MIT_PREV_CREDIT_MAX,
            avg(AMT_APPLICATION)                          AS MIT_PREV_ASKED_MEAN,
            -- how much they got against how much they asked for: the lender's
            -- own earlier judgement, expressed as a number
            avg(AMT_CREDIT) / nullif(avg(AMT_APPLICATION), 0)
                                                          AS MIT_PREV_GRANTED_RATIO,
            avg(CNT_PAYMENT)                              AS MIT_PREV_TERM_MEAN,
            max(DAYS_DECISION)                            AS MIT_PREV_DAYS_SINCE_LAST,
            min(DAYS_DECISION)                            AS MIT_PREV_DAYS_SINCE_FIRST
        FROM read_parquet('{(INTERIM / "previous_application.parquet").as_posix()}')
        GROUP BY SK_ID_CURR
    """).df()


def add_ratios(df: pd.DataFrame) -> pd.DataFrame:
    """Affordability and completeness, from the application form alone."""
    out = df.copy()
    inc = out["AMT_INCOME_TOTAL"].replace(0, np.nan)

    out["MIT_CREDIT_INCOME"] = out["AMT_CREDIT"] / inc
    out["MIT_ANNUITY_INCOME"] = out["AMT_ANNUITY"] / inc
    out["MIT_CREDIT_TERM"] = out["AMT_ANNUITY"] / out["AMT_CREDIT"].replace(0, np.nan)
    out["MIT_GOODS_CREDIT"] = out["AMT_GOODS_PRICE"] / out["AMT_CREDIT"].replace(0, np.nan)
    out["MIT_INCOME_PER_PERSON"] = out["AMT_INCOME_TOTAL"] / out["CNT_FAM_MEMBERS"].replace(0, np.nan)
    out["MIT_EMPLOYED_TO_AGE"] = out["DAYS_EMPLOYED"] / out["DAYS_BIRTH"]

    # how complete is the file the applicant actually handed over
    docs = [c for c in out.columns if c.startswith("FLAG_DOCUMENT_")]
    out["MIT_DOC_COUNT"] = out[docs].sum(axis=1)

    # NOT included in the mitigation set, and the reason is worth recording.
    # I expected AMT_REQ_CREDIT_BUREAU_* to be available for thin-file
    # applicants, on the reasoning that making an enquiry does not require the
    # subject to have a credit record. That was wrong: the field is itself
    # bureau-derived and is present for 5.7% of thin-file applicants against
    # 100% of thick-file ones, almost exactly the EXT_SOURCE_3 pattern. It is
    # another bureau signal wearing a different name, so including it would
    # contaminate a test whose whole point is features that do NOT need a
    # bureau file. It is computed here only so the coverage table can show why
    # it was excluded.
    reqs = [c for c in out.columns if c.startswith("AMT_REQ_CREDIT_BUREAU_")]
    out["EXCLUDED_ENQUIRIES"] = out[reqs].sum(axis=1, min_count=1)

    return out


def main() -> int:
    for part in ("train", "test"):
        src = PROCESSED / f"{part}.parquet"
        if not src.exists():
            print("Run src/prepare.py first.")
            return 1

    prev = prev_aggregates()
    print(f"  in-house history for {len(prev):,} applicants")

    for part in ("train", "test"):
        df = pd.read_parquet(PROCESSED / f"{part}.parquet")
        df = add_ratios(df).merge(prev, on="SK_ID_CURR", how="left")
        # never borrowed here before: zero applications, not a missing count
        df["MIT_PREV_COUNT"] = df["MIT_PREV_COUNT"].fillna(0)
        out = PROCESSED / f"{part}_plus.parquet"
        df.to_parquet(out, index=False)
        added = [c for c in df.columns if c.startswith("MIT_")]
        print(f"  {part}_plus.parquet: {len(df):,} rows, {len(added)} added features")

    df = pd.read_parquet(PROCESSED / "train_plus.parquet")
    mit = [c for c in df.columns
           if c.startswith("MIT_") or c == "EXCLUDED_ENQUIRIES"]
    cov = pd.DataFrame({
        "feature": mit,
        "thin_file_coverage_pct": [
            100 * df.loc[df.THIN_FILE == 1, c].notna().mean() for c in mit],
        "thick_file_coverage_pct": [
            100 * df.loc[df.THIN_FILE == 0, c].notna().mean() for c in mit],
    })
    cov["gap_pp"] = cov["thick_file_coverage_pct"] - cov["thin_file_coverage_pct"]
    print("\n  --- coverage of the new features, by cohort ---")
    print(cov.round(1).to_string(index=False))
    print("\n  for comparison, EXT_SOURCE_3 coverage: thin 3.1%, thick 93.1%")

    cov.to_csv(ROOT / "reports" / "mitigation_coverage.csv", index=False)

    # The table above was printed before this guard existed, and printing it
    # was not enough: EXCLUDED_ENQUIRIES sat in the mitigation set for a while
    # on a premise that this very table refutes. A number in a 200-line log is
    # not a check. So every MIT_ feature now has to clear coverage parity on
    # the cohort it was built for, and the run stops if one does not.
    for col in (c for c in mit if c.startswith("MIT_")):
        checks.coverage_parity(df, col)

    # And the guard is proved to fire, rather than assumed to. EXCLUDED_ENQUIRIES
    # is the feature it was written for, so if it ever passes, the guard has
    # stopped working and every MIT_ feature above cleared a check that cannot
    # fail. This is the same reasoning as the layer-separation test in
    # microfinance-fraud-detection: a check nobody has seen fail is a comment.
    try:
        checks.coverage_parity(df, "EXCLUDED_ENQUIRIES")
    except checks.CheckFailed:
        print("\n  coverage guard verified: it rejects EXCLUDED_ENQUIRIES, "
              "the bureau-derived field it was written to catch")
    else:
        raise checks.CheckFailed(
            "the coverage guard passed EXCLUDED_ENQUIRIES, which is "
            "bureau-derived and must fail it. The guard is not working, so "
            "no MIT_ feature above has actually been checked."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
