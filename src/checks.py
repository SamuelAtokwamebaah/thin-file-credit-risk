"""Checks that stop the pipeline, rather than warnings nobody reads.

docs/AUDIT.md records five errors in Phases 1 to 6. Three were found by
checking. Two were not, and both of those would have been caught by an
assertion this project did not have. This module is that missing half.

The rule throughout: a check raises, it does not print. A printed warning in a
200-line log is a check that did not happen. Every function here either returns
quietly or stops the run with the expected and the actual value side by side,
because a failure message that does not say what it wanted is a second puzzle
on top of the first.

Four of these guard faults that have actually occurred in this repository:

  rows()           the cohort size that was 4 points out came from counting over
                   the wrong table. An anchored row count names the table.
  no_cohort_leak() the cohort flags must never reach a feature matrix. If a
                   model is told who is thin-file, asking whether it treats them
                   differently is circular and nothing would crash.
  coverage_parity()MIT_ENQUIRIES was built on the premise that a bureau enquiry
                   does not need a credit record. It is bureau-derived: 5.7%
                   coverage on thin-file against 100% on thick. A feature whose
                   coverage collapses on the cohort under study cannot measure
                   that cohort, and this refuses it at the point of creation
                   rather than at audit.
  split_disjoint() the split happens once, in prepare.py. Everything rests on
                   that, so it is worth proving rather than trusting.

    from checks import rows, no_nulls, binary, no_cohort_leak
"""
from __future__ import annotations

import pandas as pd

# Anchors. These are measured facts about the raw Kaggle download, not
# preferences. If one of them fails, the input changed and every published
# figure in this repository is suspect until someone looks.
APPLICATION_TRAIN_ROWS = 307_511
TRAIN_ROWS = 246_008
TEST_ROWS = 61_503
TARGET_RATE = 0.0807288194568649      # 8.07%, over application_train

# The fingerprint of the loaded row order, ascending by SK_ID_CURR. Every
# published figure in this project is measured on the train/test split that
# this ordering produces. If it changes, the split changes, and the documents
# describe a different model. See row_order() below for how that was found out.
ROW_ORDER_SHA = "668b94c4e53c89ce"
ID = "SK_ID_CURR"
TARGET = "TARGET"
COHORT_FLAGS = ("THIN_FILE", "THIN_FILE_SECONDARY", "N_BUREAU")


class CheckFailed(AssertionError):
    """Raised instead of printing, so a failure cannot be scrolled past."""


def _fail(what: str, expected, actual) -> None:
    raise CheckFailed(f"{what}\n    expected: {expected!r}\n      actual: {actual!r}")


def rows(df: pd.DataFrame, expected: int, what: str = "row count") -> pd.DataFrame:
    """Assert an exact row count, naming the frame in the message.

    The 41.2% that should have been 37.6% was a denominator taken over
    bureau.csv, which carries applicants belonging to application_test, instead
    of over application_train where the model is fitted. Both frames load
    without complaint. Only the count tells them apart.
    """
    if len(df) != expected:
        _fail(what, expected, len(df))
    return df


def no_dupes(df: pd.DataFrame, key: str = ID) -> pd.DataFrame:
    """Assert `key` is unique and complete."""
    if key not in df.columns:
        _fail(f"{key} is missing", key, list(df.columns)[:8])
    n_null = int(df[key].isna().sum())
    if n_null:
        _fail(f"{key} has nulls", 0, n_null)
    n_dupe = len(df) - df[key].nunique()
    if n_dupe:
        _fail(f"{key} is not unique", 0, f"{n_dupe} duplicated")
    return df


def binary(df: pd.DataFrame, col: str = TARGET) -> pd.DataFrame:
    """Assert a column holds only 0 and 1, with nothing missing.

    A target that has quietly become a float, or picked up a null in a merge,
    trains a model that reports a plausible AUC against the wrong thing.
    """
    seen = set(pd.unique(df[col].dropna()))
    if not seen <= {0, 1, 0.0, 1.0, True, False}:
        _fail(f"{col} is not binary", {0, 1}, sorted(map(str, seen))[:6])
    n_null = int(df[col].isna().sum())
    if n_null:
        _fail(f"{col} has nulls", 0, n_null)
    return df


def rate(df: pd.DataFrame, col: str, expected: float, tol: float = 5e-4,
         what: str = "") -> pd.DataFrame:
    """Assert a mean is within `tol` of an expected value.

    Used on the target after a stratified split: the point of stratifying is
    that the rate survives it, which is a claim worth testing rather than
    assuming.
    """
    actual = float(df[col].mean())
    if abs(actual - expected) > tol:
        _fail(what or f"{col} rate outside tolerance (+/-{tol})",
              f"{expected:.6f}", f"{actual:.6f}")
    return df


def in_range(df: pd.DataFrame, col: str, low=None, high=None) -> pd.DataFrame:
    """Assert every non-null value in `col` falls inside [low, high]."""
    s = df[col].dropna()
    if low is not None and (bad := int((s < low).sum())):
        _fail(f"{col} below {low}", 0, f"{bad} rows, min {s.min()}")
    if high is not None and (bad := int((s > high).sum())):
        _fail(f"{col} above {high}", 0, f"{bad} rows, max {s.max()}")
    return df


def split_disjoint(train: pd.DataFrame, test: pd.DataFrame,
                   key: str = ID) -> None:
    """Assert no identifier appears in both halves, and none was lost.

    Leakage discipline in this project rests entirely on the split happening
    once, in prepare.py. That is cheap to prove and expensive to be wrong
    about, so it is proved.
    """
    overlap = set(train[key]) & set(test[key])
    if overlap:
        _fail(f"{key} appears in both train and test", 0,
              f"{len(overlap)} shared, e.g. {sorted(overlap)[:3]}")
    total = len(train) + len(test)
    if total != APPLICATION_TRAIN_ROWS:
        _fail("train + test does not account for every application",
              APPLICATION_TRAIN_ROWS, total)


def no_cohort_leak(X, where: str = "feature matrix") -> None:
    """Assert no cohort flag reached the features.

    This is the circularity guard. The whole project asks whether a model
    treats thin-file applicants differently. A model handed THIN_FILE, or
    N_BUREAU which defines it, answers a different question and reports a
    better number for doing so. Nothing about that failure is visible in the
    output: the AUC simply rises.
    """
    cols = list(getattr(X, "columns", X))
    found = [c for c in cols if c in COHORT_FLAGS]
    if found:
        _fail(f"cohort flag reached the {where}", "none of " + str(COHORT_FLAGS), found)


def nested_cohorts(df: pd.DataFrame) -> pd.DataFrame:
    """Assert the strict thin-file definition sits inside the wider one.

    N_BUREAU == 0 implies N_BUREAU <= 2. If that ever fails, the two cohort
    definitions have drifted apart and every "primary vs secondary" comparison
    in the project is comparing something else.
    """
    broken = int(((df["THIN_FILE"] == 1) & (df["THIN_FILE_SECONDARY"] == 0)).sum())
    if broken:
        _fail("THIN_FILE is not a subset of THIN_FILE_SECONDARY", 0, broken)
    return df


def coverage_parity(df: pd.DataFrame, col: str, cohort: str = "THIN_FILE",
                    min_ratio: float = 0.25) -> pd.DataFrame:
    """Refuse a feature whose coverage collapses on the cohort under study.

    The fault this guards is recorded as error 3 in docs/AUDIT.md.
    MIT_ENQUIRIES was built to help thin-file applicants, on the reasoning that
    a bureau enquiry does not require the subject to have a credit record. The
    enquiry fields turn out to be bureau-derived: present for 5.7% of thin-file
    applicants against 100% of thick-file ones. A feature that is absent for
    the people it was meant to help cannot help them, and nothing in the model
    output says so. It just fails to improve.

    min_ratio 0.25 is a judgement call, not a standard. It passes a feature
    that is thinner on the cohort and stops one that is effectively missing.
    Raise it for a feature the project leans on.
    """
    thin = df.loc[df[cohort] == 1, col].notna().mean()
    thick = df.loc[df[cohort] == 0, col].notna().mean()
    if thick > 0 and (thin / thick) < min_ratio:
        _fail(f"{col} is {thin:.1%} covered on {cohort} against {thick:.1%} off it, "
              f"so it cannot measure the cohort it was built for",
              f"ratio >= {min_ratio:.2f}", f"ratio {thin / thick:.3f}")
    return df


def row_order(df: pd.DataFrame, key: str = ID,
              expected_sha256_16: str | None = None) -> str:
    """Assert the frame is in a fixed, known order, and return its fingerprint.

    This guards the project's worst defect, found on 11 November 2026. The
    loader's query carried no ORDER BY, so a parallel hash join returned rows
    in an order that varied between runs. train_test_split's random_state pins
    which positions go to test, not which rows, so the split silently moved
    whenever the ordering did, and every metric moved with it. Nothing failed.
    The numbers simply differed from the ones in the documents, and a reader
    re-running the pipeline would have had no way to tell a real change from
    this.

    A seed is not reproducibility. A seed plus a pinned input order is.
    """
    import hashlib

    if not df[key].is_monotonic_increasing:
        _fail(f"{key} is not in ascending order, so the split is not "
              f"reproducible however the seed is set",
              "monotonically increasing", "unordered")

    fingerprint = hashlib.sha256(
        df[key].to_numpy().tobytes()).hexdigest()[:16]
    if expected_sha256_16 and fingerprint != expected_sha256_16:
        _fail("the row order changed, so the train/test split will not match "
              "the one every published figure was measured on",
              expected_sha256_16, fingerprint)
    return fingerprint


def fitted_on_train_only(fitted_rows: int, train_rows: int) -> None:
    """Assert a transform saw the training rows and no more.

    Binning fitted on train plus test is the classic leak that improves every
    reported metric and is invisible once the numbers are in a table.
    """
    if fitted_rows != train_rows:
        _fail("a transform was fitted on something other than train alone",
              train_rows, fitted_rows)
