"""Phase 6: the inclusion test. The question the project exists to ask.

Among borrowers a lender ALREADY APPROVED, is the model worse at judging those
with thin credit bureau files than those with thick ones?

Three ways of being worse, and they are not the same thing:

  DISCRIMINATION   does it rank them as well? (AUC within the cohort)
  CALIBRATION      are the probabilities true for them? (predicted vs actual)
  FALSE POSITIVES  at one cutoff applied to everybody, what share of the GOOD
                   borrowers in each cohort gets declined?

The third is the one that matters for financial inclusion. A good borrower
wrongly refused is the harm, and it is invisible in an AUC.

THE CUTOFF

One threshold, set on the whole test book, applied to both cohorts. That is how
a lender actually operates: a single policy line, not a different bar per group.
Setting a separate cutoff per cohort would hide the effect being measured.

CONFIDENCE INTERVALS, AND WHY THEY ARE HERE

The thin-file cohort is about 8,900 rows against 52,600. A raw AUC difference
between two groups of unequal size is easy to over-read. Every difference below
carries a bootstrap 95% interval, and if that interval spans zero the honest
reading is that no difference was demonstrated.

THE LIMIT THAT CANNOT BE WORKED AROUND

This dataset contains only applicants who were APPROVED. The outcome of a
refused application does not exist in it and cannot be recovered. So nothing
here can say who was wrongly refused, which is the question financial inclusion
most wants answered. Everything below is bounded by that, and no amount of
modelling removes the bound. It is called the reject-inference problem.

    python src/inclusion.py
"""
from pathlib import Path
import json
import pickle
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from challenger import as_categorical  # noqa: E402
from evaluate import calibration  # noqa: E402
from scorecard import NOT_FEATURES, ks_statistic  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
MODELS = ROOT / "models"

SEED = 42
BOOTSTRAP = 1000
DECLINE_RATE = 0.10        # the policy cutoff: refuse the riskiest 10% of the book


def load_scorecard(name: str):
    with open(MODELS / name, "rb") as fh:
        sc = pickle.load(fh)

    def score(df: pd.DataFrame) -> np.ndarray:
        X = df.drop(columns=[c for c in NOT_FEATURES if c in df.columns])
        W = pd.DataFrame({c: sc["binnings"][c].to_woe(X[c]) for c in sc["features"]})
        return sc["model"].predict_proba(W)[:, 1]

    return score, len(sc["features"])


def load_challenger():
    booster = lgb.Booster(model_file=str(MODELS / "challenger.txt"))

    def score(df: pd.DataFrame) -> np.ndarray:
        X = as_categorical(df.drop(columns=[c for c in NOT_FEATURES if c in df.columns]))
        return booster.predict(X[booster.feature_name()])

    return score, len(booster.feature_name())


def cohort_metrics(y: np.ndarray, p: np.ndarray, cutoff: float) -> dict:
    """Everything measured within one cohort, at the book-wide cutoff."""
    declined = p >= cutoff
    good = y == 0
    bad = y == 1
    return {
        "n": int(len(y)),
        "default_rate": float(y.mean()),
        "auc": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else float("nan"),
        "ks": ks_statistic(y, p),
        # of the good borrowers in this cohort, what share did the policy refuse
        "false_positive_rate": float(declined[good].mean()),
        # of the bad borrowers, what share did it catch
        "true_positive_rate": float(declined[bad].mean()),
        "declined_share": float(declined.mean()),
        "mean_abs_calibration_gap_pp": float(
            calibration(y, p, bands=5)["gap_pp"].abs().mean()),
        "mean_predicted": float(p.mean()),
    }


def bootstrap_auc_gap(y_thin, p_thin, y_thick, p_thick, reps=BOOTSTRAP) -> dict:
    """95% interval for (thick AUC - thin AUC). Positive means thin is worse."""
    rng = np.random.default_rng(SEED)
    gaps = np.empty(reps)
    for i in range(reps):
        a = rng.integers(0, len(y_thin), len(y_thin))
        b = rng.integers(0, len(y_thick), len(y_thick))
        ya, yb = y_thin[a], y_thick[b]
        if len(np.unique(ya)) < 2 or len(np.unique(yb)) < 2:
            gaps[i] = np.nan
            continue
        gaps[i] = roc_auc_score(yb, p_thick[b]) - roc_auc_score(ya, p_thin[a])
    gaps = gaps[~np.isnan(gaps)]
    lo, hi = np.percentile(gaps, [2.5, 97.5])
    return {"gap": float(roc_auc_score(y_thick, p_thick) - roc_auc_score(y_thin, p_thin)),
            "ci_low": float(lo), "ci_high": float(hi),
            "excludes_zero": bool(lo > 0 or hi < 0)}


def main() -> int:
    test = pd.read_parquet(PROCESSED / "test.parquet")
    plus_path = PROCESSED / "test_plus.parquet"
    test_plus = pd.read_parquet(plus_path) if plus_path.exists() else None
    y = test["TARGET"].to_numpy()

    models = {}
    for label, loader in (
        ("scorecard", lambda: load_scorecard("scorecard.pkl")),
        ("scorecard, no external scores", lambda: load_scorecard("scorecard_noext.pkl")),
        ("scorecard + alternative features", lambda: load_scorecard("scorecard_plus.pkl")),
        ("challenger", load_challenger),
    ):
        try:
            fn, n = loader()
        except FileNotFoundError:
            print(f"  (skipping {label}: model not fitted yet)")
            continue
        frame = test_plus if ("alternative" in label and test_plus is not None) else test
        models[label] = {"p": fn(frame), "n_features": n}

    out: dict = {"decline_rate": DECLINE_RATE, "bootstrap_reps": BOOTSTRAP,
                 "reject_inference_note":
                     "approved applicants only; nothing here measures who was "
                     "wrongly refused, because refused applicants have no outcome"}

    for flag, flag_label in (("THIN_FILE", "primary (no bureau records)"),
                             ("THIN_FILE_SECONDARY", "secondary (2 or fewer)")):
        thin = test[flag].to_numpy().astype(bool)
        print(f"\n{'='*78}\n  COHORT DEFINITION: {flag_label}")
        print(f"  thin {thin.sum():,} / thick {(~thin).sum():,} "
              f"({100*thin.mean():.1f}% of the test book)")

        for label, m in models.items():
            p = m["p"]
            cutoff = float(np.quantile(p, 1 - DECLINE_RATE))
            a = cohort_metrics(y[thin], p[thin], cutoff)
            b = cohort_metrics(y[~thin], p[~thin], cutoff)
            gap = bootstrap_auc_gap(y[thin], p[thin], y[~thin], p[~thin])

            print(f"\n  --- {label} ({m['n_features']} features), "
                  f"cutoff = PD {100*cutoff:.2f}% ---")
            print(f"  {'':<10}{'n':>8}{'default':>9}{'AUC':>9}{'KS':>8}"
                  f"{'declined':>10}{'FPR':>8}{'TPR':>8}{'calib gap':>11}")
            for nm, c in (("thin", a), ("thick", b)):
                print(f"  {nm:<10}{c['n']:>8,}{100*c['default_rate']:>8.2f}%"
                      f"{c['auc']:>9.4f}{c['ks']:>8.4f}"
                      f"{100*c['declined_share']:>9.1f}%"
                      f"{100*c['false_positive_rate']:>7.1f}%"
                      f"{100*c['true_positive_rate']:>7.1f}%"
                      f"{c['mean_abs_calibration_gap_pp']:>10.2f}pp")
            verdict = "REAL" if gap["excludes_zero"] else "not demonstrated"
            print(f"  AUC gap (thick - thin): {gap['gap']:+.4f}  "
                  f"95% CI [{gap['ci_low']:+.4f}, {gap['ci_high']:+.4f}]  -> {verdict}")
            print(f"  good borrowers refused: thin "
                  f"{100*a['false_positive_rate']:.1f}% vs thick "
                  f"{100*b['false_positive_rate']:.1f}%  "
                  f"({a['false_positive_rate']/b['false_positive_rate']:.2f}x)")

            out.setdefault(flag, {})[label] = {
                "cutoff_pd": cutoff, "thin": a, "thick": b, "auc_gap": gap,
                # The disparity ratio, which is how Phase 6 states the harm:
                # "1.46x" and "1.68x". Both were correct and neither was
                # stored, so a reader could not check the one figure the
                # section's argument turns on.
                "false_positive_rate_ratio":
                    a["false_positive_rate"] / b["false_positive_rate"],
            }

    # How much the challenger beats the scorecard inside each cohort. Phase 4
    # predicted this advantage would shrink on thin-file applicants and it grew,
    # which is the project's one refuted prediction, so the figure is worth
    # storing rather than leaving a reader to subtract two AUCs.
    #
    # It is stored because of how it was first got wrong. The published pair
    # was +0.0198 and +0.0139, which is what you get by rounding each AUC to
    # four places and subtracting. Rounding the difference instead gives
    # +0.0197 and +0.0140. src/reconcile.py found it on 11 November 2026 by
    # failing to match the documented figures to anything the code had written.
    # The conclusion is unchanged, and the contrast is slightly narrower than
    # was published: 0.0057 rather than 0.0059.
    for flag, models_block in out.items():
        # `out` carries scalars at its top level as well as the per-cohort
        # blocks: decline_rate, bootstrap_reps and a note. Skip anything that
        # is not a block of models.
        if not isinstance(models_block, dict):
            continue
        if "challenger" in models_block and "scorecard" in models_block:
            ch, sc = models_block["challenger"], models_block["scorecard"]
            advantage = {
                cohort: float(ch[cohort]["auc"]) - float(sc[cohort]["auc"])
                for cohort in ("thin", "thick")
            }
            # The contrast between the two advantages, stored rather than left
            # to be subtracted. The first correction of this figure got it
            # wrong a second time by differencing the two corrected
            # four-decimal values, which is the same fault one level up. A
            # derived figure that nobody stores will be derived by hand, and
            # by hand means from whatever is printed on the page.
            advantage["contrast"] = advantage["thin"] - advantage["thick"]
            models_block["challenger_advantage_over_scorecard"] = advantage

    (REPORTS / "inclusion_metrics.json").write_text(
        json.dumps(out, indent=2, default=float), encoding="utf-8")
    print(f"\n  written: reports/inclusion_metrics.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
