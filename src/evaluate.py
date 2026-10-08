"""Phase 5: evaluation the way a credit risk team does it.

Four things, and the first is a refusal.

WHY ACCURACY NEVER APPEARS HERE

8.07% of these borrowers defaulted. A model that predicts "nobody defaults" for
every single applicant is therefore 91.93% accurate, and it is worthless: it
would approve every application ever made. Accuracy rewards guessing the common
answer, and in credit the common answer is always "this one repays". Every
metric below is chosen because it cannot be gamed that way.

DISCRIMINATION, which is ranking

AUC is the chance that a randomly chosen defaulter scores riskier than a
randomly chosen non-defaulter. Gini is 2*AUC - 1, the same fact on a scale where
0 is useless. KS is the widest gap between the two cumulative distributions:
where in the score range the two populations separate most.

CALIBRATION, which is the level

Discrimination only says the ordering is right. Calibration asks whether the
numbers are true: of the applicants the model gave an 11% chance of default, did
about 11% actually default? A model can rank perfectly and still be badly
calibrated, and expected loss in Phase 7 is PD times LGD times EAD, so a PD that
is right in order but wrong in level produces a loss figure that is simply wrong.

STABILITY, which is whether it will keep working

The population stability index compares the score distribution the model was
built on against a distribution it meets later. It needs no labels, which is why
it is the standard monitoring metric: you can run it the day the new applicants
arrive, long before anyone finds out who repaid. The conventional reading is
below 0.10 stable, 0.10 to 0.25 worth investigating, above 0.25 a material shift.

WHAT CANNOT BE DONE HERE, AND WHY

True out-of-time validation means fitting on one period and testing on a later
one. **This dataset carries no application date.** Verified, not assumed: the
only time-like columns are WEEKDAY_APPR_PROCESS_START, a day name, and
HOUR_APPR_PROCESS_START, an hour. Neither orders applications in time. So the
test set here is a random hold-out, which measures whether the model generalises
to other applicants but says nothing about whether it survives next year.

PSI against application_test is the available substitute and a weaker one. The
two files were split at random from the same population, so a low PSI confirms
the plumbing works rather than proving the model is stable over time.

    python src/evaluate.py
"""
from pathlib import Path
import json
import pickle
import sys

import duckdb
import lightgbm as lgb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import brier_score_loss, roc_auc_score  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from challenger import as_categorical  # noqa: E402
from prepare import treat  # noqa: E402
from scorecard import NOT_FEATURES, ks_statistic  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
MODELS = ROOT / "models"

BANDS = 10
PSI_BANDS = 10


# ---------------------------------------------------------------- calibration

def calibration(y: np.ndarray, p: np.ndarray, bands: int = BANDS) -> pd.DataFrame:
    """Predicted against actual default rate, by equal-sized score band."""
    df = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(p)})
    df["band"] = pd.qcut(df["p"].rank(method="first"), bands, labels=False) + 1
    t = df.groupby("band").agg(
        applicants=("y", "size"),
        predicted=("p", "mean"),
        actual=("y", "mean"),
    ).reset_index()
    t["gap_pp"] = (t["actual"] - t["predicted"]) * 100
    return t


# ----------------------------------------------------------------- stability

def psi(expected: np.ndarray, actual: np.ndarray, bands: int = PSI_BANDS) -> float:
    """Population stability index between two distributions of a score.

    The bands come from the EXPECTED distribution, which is the one the model
    was built on. Re-cutting on the new data would hide exactly the shift the
    index exists to detect.
    """
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, bands + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, bins=edges)[0] / len(expected)
    a = np.histogram(actual, bins=edges)[0] / len(actual)
    eps = 1e-6
    e, a = np.clip(e, eps, None), np.clip(a, eps, None)
    return float(np.sum((a - e) * np.log(a / e)))


def psi_label(v: float) -> str:
    return "stable" if v < 0.10 else ("investigate" if v < 0.25 else "material shift")


# ----------------------------------------------------------------- the holdout

def load_application_test() -> pd.DataFrame:
    """application_test, treated exactly as train was. It carries no labels."""
    con = duckdb.connect()
    df = con.sql(f"""
        WITH n AS (
            SELECT SK_ID_CURR, count(*) AS n_bureau
            FROM read_parquet('{(INTERIM / "bureau.parquet").as_posix()}')
            GROUP BY SK_ID_CURR
        )
        SELECT a.*, coalesce(n.n_bureau, 0) AS N_BUREAU
        FROM read_parquet('{(INTERIM / "application_test.parquet").as_posix()}') a
        LEFT JOIN n USING (SK_ID_CURR)
    """).df()
    df["TARGET"] = np.nan          # treat() expects the column to exist
    return treat(df)


def main() -> int:
    for need in (MODELS / "scorecard.pkl", MODELS / "challenger.txt"):
        if not need.exists():
            print(f"Missing {need.name}. Run src/scorecard.py and src/challenger.py.")
            return 1

    train = pd.read_parquet(PROCESSED / "train.parquet")
    test = pd.read_parquet(PROCESSED / "test.parquet")
    y_te = test["TARGET"].to_numpy()

    with open(MODELS / "scorecard.pkl", "rb") as fh:
        sc = pickle.load(fh)
    booster = lgb.Booster(model_file=str(MODELS / "challenger.txt"))

    def score_scorecard(df: pd.DataFrame) -> np.ndarray:
        X = df.drop(columns=[c for c in NOT_FEATURES if c in df.columns])
        W = pd.DataFrame({c: sc["binnings"][c].to_woe(X[c]) for c in sc["features"]})
        return sc["model"].predict_proba(W)[:, 1]

    def score_challenger(df: pd.DataFrame) -> np.ndarray:
        X = as_categorical(df.drop(columns=[c for c in NOT_FEATURES if c in df.columns]))
        X = X[booster.feature_name()]
        for col in X.columns:
            if str(X[col].dtype) == "category":
                X[col] = X[col].astype("category")
        return booster.predict(X)

    preds = {
        "scorecard": {"test": score_scorecard(test), "train": score_scorecard(train)},
        "challenger": {"test": score_challenger(test), "train": score_challenger(train)},
    }

    out: dict = {"note": "no application date exists in this dataset; "
                         "the hold-out is random, not out-of-time"}

    # ---- discrimination and calibration -------------------------------------
    print("  --- discrimination and calibration, on the held-out test set ---")
    print(f"  {'':<12}{'AUC':>8}{'Gini':>8}{'KS':>8}{'Brier':>9}{'worst band gap':>16}")
    for name in ("scorecard", "challenger"):
        p = preds[name]["test"]
        cal = calibration(y_te, p)
        worst = cal["gap_pp"].abs().max()
        m = {
            "auc": roc_auc_score(y_te, p),
            "gini": 2 * roc_auc_score(y_te, p) - 1,
            "ks": ks_statistic(y_te, p),
            "brier": brier_score_loss(y_te, p),
            "worst_band_gap_pp": float(worst),
            "mean_abs_band_gap_pp": float(cal["gap_pp"].abs().mean()),
        }
        out[name] = m
        out[f"{name}_calibration"] = cal.to_dict("records")
        print(f"  {name:<12}{m['auc']:>8.4f}{m['gini']:>8.4f}{m['ks']:>8.4f}"
              f"{m['brier']:>9.5f}{worst:>14.2f}pp")

    print("\n  --- calibration by score band, scorecard ---")
    cal = calibration(y_te, preds["scorecard"]["test"])
    show = cal.copy()
    show["predicted"] = (100 * show["predicted"]).round(2)
    show["actual"] = (100 * show["actual"]).round(2)
    show["gap_pp"] = show["gap_pp"].round(2)
    print(show.to_string(index=False))

    # ---- stability -----------------------------------------------------------
    print("\n  --- population stability index ---")
    holdout = load_application_test()
    for name, fn in (("scorecard", score_scorecard), ("challenger", score_challenger)):
        p_tr = preds[name]["train"]
        v_test = psi(p_tr, preds[name]["test"])
        v_hold = psi(p_tr, fn(holdout))
        out[name]["psi_vs_test"] = v_test
        out[name]["psi_vs_application_test"] = v_hold
        print(f"  {name:<12} train vs hold-out {v_test:>7.4f} ({psi_label(v_test)})"
              f"   train vs application_test {v_hold:>7.4f} ({psi_label(v_hold)})")

    # ---- figure --------------------------------------------------------------
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7, 5), dpi=150)
    lim = 0
    for name, colour in (("scorecard", "#1f4e79"), ("challenger", "#c0702a")):
        c = calibration(y_te, preds[name]["test"])
        ax.plot(100 * c["predicted"], 100 * c["actual"], "o-", color=colour,
                label=name, linewidth=2, markersize=7)
        lim = max(lim, 100 * c[["predicted", "actual"]].max().max())
    ax.plot([0, lim * 1.05], [0, lim * 1.05], "--", color="#888", linewidth=1.2,
            label="perfect calibration")
    ax.set_xlabel("predicted default rate (%)")
    ax.set_ylabel("actual default rate (%)")
    ax.set_title("Calibration by score band, held-out test set")
    ax.legend(frameon=False)
    ax.grid(alpha=0.25, linewidth=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGURES / "calibration.png")
    print(f"\n  figure: reports/figures/calibration.png")

    (REPORTS / "evaluation_metrics.json").write_text(
        json.dumps(out, indent=2, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
