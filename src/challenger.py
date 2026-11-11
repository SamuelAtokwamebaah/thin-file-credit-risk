"""Phase 4: the challenger, LightGBM.

Gradient boosting on the same split, the same seed and the same held-out test
set as the scorecard. If it does not beat the scorecard it is not interesting;
the question is what the gap costs in explainability.

WHAT IS HELD EQUAL, AND WHAT IS NOT

Equal: the split, the seed, the test set, and the metrics.

Not equal, on purpose: the challenger sees raw values rather than bands, and it
is given every column rather than the 21 the scorecard kept. That is not a
handicap imposed on the scorecard, it is how each method is actually used. A
scorecard is deliberately pruned so a human can read it. Boosting is given
everything because it does its own selection. Matching the feature sets would
compare neither method as anyone would deploy it.

Early stopping uses a slice carved out of TRAIN, never the test set. Tuning
against test is how a model comes to look better than it is.

    python src/challenger.py
"""
from pathlib import Path
import json
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks  # noqa: E402
from artefacts import confirm  # noqa: E402
from scorecard import NOT_FEATURES, ks_statistic  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
MODELS = ROOT / "models"

SEED = 42
VALID_SIZE = 0.15        # carved out of train, for early stopping only

PARAMS = {
    "objective": "binary",
    "metric": "auc",
    "learning_rate": 0.05,
    "num_leaves": 31,
    "min_child_samples": 100,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "lambda_l2": 1.0,
    "verbosity": -1,
    "seed": SEED,
}


def as_categorical(df: pd.DataFrame) -> pd.DataFrame:
    """LightGBM handles categories natively; it just needs them typed."""
    out = df.copy()
    for col in out.columns:
        if out[col].dtype == object:
            out[col] = out[col].astype("category")
    return out


def main() -> int:
    if not (PROCESSED / "train.parquet").exists():
        print("Run src/prepare.py first.")
        return 1

    train = pd.read_parquet(PROCESSED / "train.parquet")
    test = pd.read_parquet(PROCESSED / "test.parquet")

    checks.split_disjoint(train, test)
    checks.binary(train)
    checks.binary(test)

    X = as_categorical(train.drop(columns=NOT_FEATURES))
    y = train["TARGET"]
    X_te = as_categorical(test.drop(columns=NOT_FEATURES))

    # The challenger sees 121 raw columns rather than 26 bands, so it is the
    # model with the most room to pick up a flag it should not have.
    checks.no_cohort_leak(X, "challenger training matrix")
    checks.no_cohort_leak(X_te, "challenger test matrix")
    # the test frame must carry the same category vocabulary as train
    for col in X.columns:
        if str(X[col].dtype) == "category":
            X_te[col] = X_te[col].astype(
                pd.CategoricalDtype(categories=X[col].cat.categories))
    y_te = test["TARGET"]

    X_fit, X_val, y_fit, y_val = train_test_split(
        X, y, test_size=VALID_SIZE, random_state=SEED, stratify=y)

    print(f"  {X.shape[1]} columns, {len(X_fit):,} fitting rows, "
          f"{len(X_val):,} for early stopping")

    model = lgb.train(
        PARAMS,
        lgb.Dataset(X_fit, y_fit),
        num_boost_round=3000,
        valid_sets=[lgb.Dataset(X_val, y_val)],
        callbacks=[lgb.early_stopping(100, verbose=False)],
    )
    print(f"  stopped at {model.best_iteration} rounds")

    p_tr = model.predict(X, num_iteration=model.best_iteration)
    p_te = model.predict(X_te, num_iteration=model.best_iteration)

    imp = pd.DataFrame({
        "feature": model.feature_name(),
        "gain": model.feature_importance("gain"),
    }).sort_values("gain", ascending=False)
    imp["share_pct"] = (100 * imp["gain"] / imp["gain"].sum()).round(2)

    out = {
        "n_features": int(X.shape[1]),
        "best_iteration": int(model.best_iteration),
        "train": {"auc": roc_auc_score(y, p_tr), "ks": ks_statistic(y, p_tr)},
        "test": {"auc": roc_auc_score(y_te, p_te), "ks": ks_statistic(y_te, p_te)},
        # The share of the challenger's gain that comes from the external
        # scores. This figure carries the Phase 4 hypothesis and the Phase 6
        # refutation of it, and until src/reconcile.py went looking it existed
        # only as a per-feature column in a CSV and a sentence in three
        # documents. A headline claim needs somewhere a script writes it down.
        "ext_source_gain_share_pct": float(
            imp.loc[imp["feature"].str.contains("EXT_SOURCE"), "share_pct"].sum()
        ),
    }
    for part in ("train", "test"):
        out[part]["gini"] = 2 * out[part]["auc"] - 1

    print("\n  --- challenger ---")
    print(f"  {'':<8}{'AUC':>8}{'Gini':>8}{'KS':>8}")
    for part in ("train", "test"):
        m = out[part]
        print(f"  {part:<8}{m['auc']:>8.4f}{m['gini']:>8.4f}{m['ks']:>8.4f}")

    champion = json.loads((REPORTS / "scorecard_metrics.json").read_text())
    gap = out["test"]["auc"] - champion["test"]["auc"]
    out["champion_test_auc"] = champion["test"]["auc"]
    out["auc_gap"] = gap

    print(f"\n  champion (scorecard, {champion['n_features']} features): "
          f"test AUC {champion['test']['auc']:.4f}")
    print(f"  challenger ({out['n_features']} features):            "
          f"test AUC {out['test']['auc']:.4f}")
    print(f"  gap: {gap:+.4f}")

    (REPORTS / "challenger_metrics.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8")
    np.save(REPORTS / "challenger_test_pred.npy", p_te)

    MODELS.mkdir(parents=True, exist_ok=True)
    model.save_model(str(MODELS / "challenger.txt"),
                     num_iteration=model.best_iteration)
    confirm(MODELS / "challenger.txt", expect_under=MODELS)
    print(f"  saved models/challenger.txt")

    imp.to_csv(REPORTS / "challenger_importance.csv", index=False)

    print("\n  --- what the challenger leans on ---")
    print(imp.head(10)[["feature", "share_pct"]].to_string(index=False))

    return 0


if __name__ == "__main__":
    sys.exit(main())
