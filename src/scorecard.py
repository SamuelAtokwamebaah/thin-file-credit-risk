"""Phase 3: the champion model, an explainable scorecard.

Logistic regression over weight-of-evidence bands. See src/woe.py for what
weight of evidence and information value are and why a bank still uses them.

The order of operations is the part that matters:

  1. bin on TRAIN only
  2. rank variables by information value, drop the ones that carry nothing
  3. drop one of every pair that says the same thing, keeping the stronger
  4. fit
  5. measure on TEST, which no step above has seen

    python src/scorecard.py
"""
from pathlib import Path
import json
import pickle
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
import woe  # noqa: E402
import checks  # noqa: E402
from artefacts import confirm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
MODELS = ROOT / "models"

SEED = 42
IV_FLOOR = 0.02          # below this a variable is conventionally useless
IV_CEILING = 0.50        # above this, suspect leakage and look before trusting
CORR_MAX = 0.80          # two bands this alike are one variable wearing two hats

# the grouping variables for Phase 6. They must never become features: a model
# told who is thin-file cannot then be asked whether it treats them differently.
NOT_FEATURES = ["SK_ID_CURR", "TARGET", "N_BUREAU",
                "THIN_FILE", "THIN_FILE_SECONDARY"]


def ks_statistic(y: np.ndarray, p: np.ndarray) -> float:
    """The widest gap between the two cumulative distributions."""
    order = np.argsort(p)
    y = np.asarray(y)[order]
    good = np.cumsum(1 - y) / max((1 - y).sum(), 1)
    bad = np.cumsum(y) / max(y.sum(), 1)
    return float(np.max(np.abs(good - bad)))


def main() -> int:
    """Pass --no-ext to refit without EXT_SOURCE_1/2/3.

    Phase 6 needs a version of this model that cannot lean on the external
    scores, because those are the inputs thin-file applicants do not have. The
    two models are otherwise fitted identically, so any difference between them
    is attributable to the external scores and nothing else.
    """
    no_ext = "--no-ext" in sys.argv
    plus = "--plus" in sys.argv          # the Phase 6 mitigation features
    name = f"scorecard{'_plus' if plus else ''}{'_noext' if no_ext else ''}.pkl"
    if not (PROCESSED / "train.parquet").exists():
        print("Run src/prepare.py first.")
        return 1

    suffix = "_plus" if plus else ""
    train = pd.read_parquet(PROCESSED / f"train{suffix}.parquet")
    test = pd.read_parquet(PROCESSED / f"test{suffix}.parquet")
    if plus:
        n_mit = len([c for c in train.columns if c.startswith("MIT_")])
        print(f"  --plus: {n_mit} mitigation features included")
    y_tr, y_te = train["TARGET"], test["TARGET"]
    drop = list(NOT_FEATURES) + ["EXCLUDED_ENQUIRIES"]
    if no_ext:
        drop += [c for c in train.columns if c.startswith("EXT_SOURCE")]
        print(f"  --no-ext: withholding "
              f"{', '.join(c for c in drop if c.startswith('EXT_SOURCE'))}")
    drop = [c for c in drop if c in train.columns]
    X_tr = train.drop(columns=drop)
    X_te = test.drop(columns=drop)

    print(f"  binning {X_tr.shape[1]} columns on train only ...")
    binnings = woe.fit_all(X_tr, y_tr)
    iv = woe.iv_summary(binnings)

    REPORTS.mkdir(parents=True, exist_ok=True)
    iv.to_csv(REPORTS / name.replace("scorecard", "information_value").replace(".pkl", ".csv"), index=False)

    print("\n  --- strongest 15 by information value ---")
    top = iv.head(15).copy()
    top["iv"] = top["iv"].round(4)
    print(top.to_string(index=False))

    suspicious = iv[iv["iv"] >= IV_CEILING]
    if len(suspicious):
        print(f"\n  !! {len(suspicious)} variable(s) above IV {IV_CEILING}, "
              f"inspect before trusting:")
        print(suspicious.to_string(index=False))

    kept = iv[(iv["iv"] >= IV_FLOOR) & (iv["iv"] < IV_CEILING)]["column"].tolist()
    print(f"\n  {len(kept)} of {len(iv)} variables clear IV {IV_FLOOR} "
          f"(and sit below {IV_CEILING})")

    # transform to weight of evidence
    W_tr = pd.DataFrame({c: binnings[c].to_woe(X_tr[c]) for c in kept})
    W_te = pd.DataFrame({c: binnings[c].to_woe(X_te[c]) for c in kept})

    # two variables that move together are one variable counted twice, which
    # makes the fitted weights unreadable. Keep the stronger of each pair.
    corr = W_tr.corr().abs()
    rank = {c: i for i, c in enumerate(kept)}          # kept is IV-ordered
    drop: set[str] = set()
    for i, a in enumerate(kept):
        if a in drop:
            continue
        for b in kept[i + 1:]:
            if b not in drop and corr.loc[a, b] > CORR_MAX:
                drop.add(b if rank[b] > rank[a] else a)
    features = [c for c in kept if c not in drop]
    print(f"  {len(drop)} dropped for correlation above {CORR_MAX}, "
          f"{len(features)} features remain")

    # NOT_FEATURES already holds the cohort flags out. This proves they stayed
    # out after selection rather than trusting a list written 80 lines up: a
    # model told who is thin-file answers a different question, reports a
    # better number for doing so, and crashes nothing.
    checks.no_cohort_leak(features, "scorecard feature list")

    # Weight of evidence is built so that higher means safer, so every weight in
    # a model predicting default should be negative. A positive one means the
    # model is using that variable against its own univariate relationship,
    # which happens when two variables share information the correlation filter
    # did not catch. Such a model cannot be explained to a credit committee,
    # which is the only reason to prefer a scorecard in the first place.
    #
    # So: fit, drop the worst offender, refit, until every weight behaves. A
    # flipped variable is by definition one whose information something else
    # already carries, so this usually costs very little discrimination.
    model = LogisticRegression(max_iter=2000, random_state=SEED)
    dropped_for_sign = []
    auc_before_sign_drop = None
    first_fit_coefs: dict[str, float] = {}
    while True:
        model.fit(W_tr[features], y_tr)
        coefs = pd.Series(model.coef_[0], index=features)
        if auc_before_sign_drop is None:
            # The AUC of the first fit, before any backwards weight was
            # dropped. docs/PHASE3.md reports the cost of this discipline as
            # "from 0.7446 to 0.7435", and until now the 0.7446 end of that
            # sentence existed in no file any script wrote. The cost of a
            # decision is exactly the kind of figure a reader checks.
            auc_before_sign_drop = float(roc_auc_score(
                y_te, model.predict_proba(W_te[features])[:, 1]))
            # And the first fit's whole coefficient vector. The table in
            # docs/PHASE3.md lists five backwards weights as they stood in
            # this fit, all at once. `dropped_for_sign_coefs` below holds
            # something different: the value each one had at the moment it was
            # dropped, which is a later fit for every feature but the first.
            # Both are true and only one was stored, so src/reconcile.py could
            # account for +0.704 and for none of the other four.
            first_fit_coefs = {f: float(c) for f, c in
                               zip(features, model.coef_[0])}
        flipped = coefs[coefs > 0]
        if flipped.empty or len(features) <= 2:
            break
        worst = flipped.idxmax()
        dropped_for_sign.append((worst, float(flipped.max())))
        features = [c for c in features if c != worst]

    if dropped_for_sign:
        print()
        print(f"  --- {len(dropped_for_sign)} dropped for a backwards weight ---")
        for dropped_name, dropped_coef in dropped_for_sign:
            print(f"  {dropped_name:<34}{dropped_coef:>+8.4f}")
        print(f"  {len(features)} features remain, all weights negative")
    else:
        print()
        print("  no backwards weights; nothing dropped")

    p_tr = model.predict_proba(W_tr[features])[:, 1]
    p_te = model.predict_proba(W_te[features])[:, 1]

    out = {
        "features": features,
        "n_features": len(features),
        "n_columns_binned": int(X_tr.shape[1]),
        "dropped_for_sign": [n for n, _ in dropped_for_sign],
        "dropped_for_sign_coefs": {n: c for n, c in dropped_for_sign},
        "first_fit_coefs": first_fit_coefs,
        "test_auc_before_sign_drop": auc_before_sign_drop,
        "train": {"auc": roc_auc_score(y_tr, p_tr), "ks": ks_statistic(y_tr, p_tr)},
        "test": {"auc": roc_auc_score(y_te, p_te), "ks": ks_statistic(y_te, p_te)},
    }
    out["sign_discipline_auc_cost"] = auc_before_sign_drop - out["test"]["auc"]
    for part in ("train", "test"):
        out[part]["gini"] = 2 * out[part]["auc"] - 1

    print("\n  --- scorecard ---")
    print(f"  {'':<8}{'AUC':>8}{'Gini':>8}{'KS':>8}")
    for part in ("train", "test"):
        m = out[part]
        print(f"  {part:<8}{m['auc']:>8.4f}{m['gini']:>8.4f}{m['ks']:>8.4f}")

    (REPORTS / name.replace(".pkl", "_metrics.json")).write_text(
        json.dumps(out, indent=2), encoding="utf-8")
    np.save(REPORTS / name.replace(".pkl", "_test_pred.npy"), p_te)

    print("\n  --- the ten heaviest weights ---")
    w = pd.DataFrame({"feature": features, "coef": model.coef_[0]})
    w["abs"] = w["coef"].abs()
    print(w.sort_values("abs", ascending=False).head(10)
          .drop(columns="abs").round(4).to_string(index=False))

    # Every band of every selected variable, as a flat table. docs/PHASE3.md
    # prints one of these by hand, and until src/reconcile.py went looking,
    # none of its counts, rates or weights existed anywhere a script had
    # written them: only the per-variable IV total did. A band table typed
    # into a document is a table that cannot be checked.
    bands = pd.concat(
        [binnings[f].table.assign(column=f) for f in features if f in binnings],
        ignore_index=True,
    )
    bands = bands[["column", "bin", "n", "pct_of_rows", "goods", "bads",
                   "default_rate", "woe", "iv"]]
    bands.to_csv(REPORTS / f"bands{suffix}{'_noext' if no_ext else ''}.csv",
                 index=False)
    print(f"  wrote reports/bands{suffix}{'_noext' if no_ext else ''}.csv "
          f"({len(bands)} bands across {bands['column'].nunique()} variables)")

    # Phase 5 scores the unlabelled application_test with this exact model, so
    # the fitted bands travel with it. Refitting to score new data would mean
    # the bands were drawn using rows the model is then asked about.
    MODELS.mkdir(parents=True, exist_ok=True)
    with open(MODELS / name, "wb") as fh:
        pickle.dump({"binnings": binnings, "features": features,
                     "model": model, "seed": SEED}, fh)
    confirm(MODELS / name, expect_under=MODELS)
    print(f"\n  saved models/{name} ({len(features)} features)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
