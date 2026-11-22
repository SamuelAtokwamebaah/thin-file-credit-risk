"""The same figures as flat tables, for a reader who works in Power BI.

    python src/export_powerbi.py      ->  powerbi/*.csv

WHY THIS EXISTS AND WHAT IT IS NOT

docs/index.html is the finished dashboard and it is the one a non-technical
reader should open. This is for a different person: someone who wants the
numbers in their own tool, to slice differently or to drop into a pack of their
own.

It exports what the pipeline already computed. **It computes nothing**, for the
same reason build_dashboard.py computes nothing: a second implementation of the
analysis in a reporting tool is a second set of numbers that will eventually
disagree with the first, and the one in the reporting tool is the one nobody
re-checks.

THE ONE DESIGN DECISION

Rates are exported alongside the counts they came from wherever counts exist.
That is deliberate. A rate column averaged across rows in a pivot gives the
wrong answer, silently, and it is the single most common way a correct dataset
becomes a wrong dashboard. The measures in powerbi/README.md divide a sum by a
sum rather than averaging a rate, and the counts are there so they can.

Where no count exists, because the figure is itself a ratio or an interval
bound, the column name says so and README.md says not to aggregate it.
"""
from __future__ import annotations

from pathlib import Path
import csv
import json
import sys

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
OUT = ROOT / "powerbi"

PRIMARY = "THIN_FILE"
SECONDARY = "THIN_FILE_SECONDARY"
MODELS = {
    "scorecard": ("scorecard", "banded logistic regression", "yes"),
    "scorecard, no external scores": ("scorecard_noext", "banded logistic regression", "yes"),
    "scorecard + alternative features": ("scorecard_plus", "banded logistic regression", "yes"),
    "challenger": ("challenger", "gradient boosting", "no"),
}
COHORTS = {PRIMARY: "no bureau records at all", SECONDARY: "two bureau records or fewer"}


def store(name: str) -> dict:
    path = REPORTS / name
    if not path.exists():
        raise SystemExit(
            f"{path.relative_to(ROOT)} is missing. Run the pipeline first:\n"
            f"    python src/run_all.py"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def write(name: str, rows: list[dict]) -> int:
    if not rows:
        raise SystemExit(f"{name} would be empty, which means a store changed shape")
    path = OUT / name
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"  {name:<28}{len(rows):>4} rows  {', '.join(rows[0])[:64]}")
    return len(rows)


def main() -> int:
    OUT.mkdir(exist_ok=True)
    inc = store("inclusion_metrics.json")
    bus = store("business_metrics.json")
    ev = store("evaluation_metrics.json")
    lim = store("limits_metrics.json")
    der = store("derived_metrics.json")

    print(f"  writing to {OUT.relative_to(ROOT)}/ from the stores, computing nothing\n")

    # ---- dim_model -------------------------------------------------------
    # n_features comes from each model's own metrics file. inclusion_metrics
    # does not carry it, and defaulting to blank rather than noticing that is
    # how a dimension table ends up with an empty column nobody questions.
    write("dim_model.csv", [
        {"model_key": key, "model_label": label, "family": family,
         "explainable": expl,
         "n_features": store(f"{key}_metrics.json")["n_features"]}
        for label, (key, family, expl) in MODELS.items()
    ])

    # ---- fact_cohort: one row per cohort definition, model and side ------
    rows = []
    for flag, definition in COHORTS.items():
        for label, (key, _f, _e) in MODELS.items():
            b = inc[flag][label]
            for side in ("thin", "thick"):
                s = b[side]
                good = round(s["n"] * (1 - s["default_rate"]))
                bad = s["n"] - good
                rows.append({
                    "cohort_definition": definition,
                    "model_key": key,
                    "side": side,
                    "applicants": s["n"],
                    "defaulters": bad,
                    "good_borrowers": good,
                    "good_refused": round(good * s["false_positive_rate"]),
                    "defaulters_refused": round(bad * s["true_positive_rate"]),
                    "default_rate_do_not_average": s["default_rate"],
                    "auc_do_not_average": s["auc"],
                    "ks_do_not_average": s["ks"],
                    "calibration_gap_pp_do_not_average":
                        s["mean_abs_calibration_gap_pp"],
                    "cutoff_pd": b["cutoff_pd"],
                })
    write("fact_cohort.csv", rows)

    # ---- fact_gap: one row per cohort definition and model ---------------
    write("fact_gap.csv", [
        {"cohort_definition": COHORTS[flag],
         "model_key": MODELS[label][0],
         "auc_gap_thick_minus_thin": inc[flag][label]["auc_gap"]["gap"],
         "ci_low": inc[flag][label]["auc_gap"]["ci_low"],
         "ci_high": inc[flag][label]["auc_gap"]["ci_high"],
         "interval_excludes_zero":
             "yes" if inc[flag][label]["auc_gap"]["excludes_zero"] else "no",
         "false_positive_rate_ratio_thin_over_thick":
             inc[flag][label]["false_positive_rate_ratio"],
         "move_against_the_scorecard":
             0.0 if label == "scorecard" else der[flag][label]["gap_move"]}
        for flag in COHORTS for label in MODELS
    ])

    # ---- fact_cutoff -----------------------------------------------------
    write("fact_cutoff.csv", [
        {"decline_rate": c["decline_rate"],
         "cutoff_pd": "" if c["cutoff_pd"] is None else c["cutoff_pd"],
         "refused": c["refused_n"],
         "good_refused": c["good_refused_n"],
         "defaulters_refused": c["bad_refused_n"],
         "approved": c["approved_n"],
         "realised_loss_avoided_m": c["realised_loss_avoided_m"],
         "good_lending_turned_away_m": c["good_lending_turned_away_m"],
         "approved_exposure_m": c["approved_ead_m"],
         "approved_expected_loss_m": c["approved_expected_loss_m"],
         "approved_realised_loss_m": c["approved_realised_loss_m"]}
        for c in bus["cutoffs"]
    ])

    # ---- fact_band -------------------------------------------------------
    cal = {b["band"]: b for b in ev["scorecard_calibration"]}
    write("fact_band.csv", [
        {"band": b["band"],
         "applicants": b["applicants"],
         "predicted_rate_do_not_average": b["predicted"],
         "actual_rate_do_not_average": b["actual"],
         "defaulters": round(b["applicants"] * b["actual"]),
         "gap_pp_do_not_average": cal[b["band"]]["gap_pp"],
         "exposure_m": b["ead_m"],
         "expected_loss_m": b["expected_loss_m"],
         "realised_loss_m": b["realised_loss_m"],
         "shortfall_m": b["shortfall_m"]}
        for b in bus["band_losses"]
    ])

    # ---- fact_shortfall_split -------------------------------------------
    d = bus["decomposition"]["total"]
    write("fact_shortfall_split.csv", [
        {"component": "predicted risk against loan size inside the band",
         "millions": d["pd_size_tilt_m"], "share": d["pd_size_tilt_share_pct"] / 100},
        {"component": "the rate being wrong, which calibration measures",
         "millions": d["rate_error_m"], "share": d["rate_error_share_pct"] / 100},
        {"component": "the defaulters being the bigger loans",
         "millions": d["default_size_m"], "share": d["default_size_share_pct"] / 100},
    ])

    # ---- fact_cause ------------------------------------------------------
    write("fact_cause.csv", [
        {"cause": c["label"],
         "institutions_citing_it": c["cited_in"],
         "institutions_total": lim["institutions"],
         "observed_by_this_model": c["observed"],
         "reason": c["reason"]}
        for c in lim["causes"]
    ])

    # ---- fact_limits_rollup ---------------------------------------------
    # Phase 8's headline, 9 of 23, counts INSTITUTIONS and fact_cause counts
    # causes, so it cannot be derived from the table above by any measure. One
    # wide row, because every figure in it is a scalar a card wants to show.
    write("fact_limits_rollup.csv", [{
        "institutions": lim["institutions"],
        "causes_total": len(lim["causes"]),
        "causes_partly_observed": lim["causes_partly_observed"],
        "causes_not_observed": lim["causes_not_observed"],
        "institutions_with_a_cause_observed":
            lim["institutions_with_a_cause_this_model_observes"],
        "institutions_with_none": lim["institutions_with_none"],
        "bad_book_without_related_party":
            lim["related_party"]["high_npl_among_the_rest"],
        "related_party_cited": lim["related_party"]["cited_in"],
        "misreporting_among_related_party":
            lim["related_party"]["misreporting_among_them"],
        "mean_causes_per_institution": lim["mean_causes_per_institution"],
    }])

    print(f"\n  {len(list(OUT.glob('*.csv')))} tables written. "
          f"powerbi/README.md has the build steps and the measures.")
    print(f"  Columns ending _do_not_average are rates: sum the counts beside "
          f"them instead.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
