"""Phase 9: assemble the dashboard a risk manager can read without running anything.

    python src/build_dashboard.py      ->  docs/index.html

WHAT THIS IS FOR

Seven documents in docs/ state this project's findings and they are written for
someone willing to read seven documents. The gate for this phase is that a
non-technical reader can follow the result, which is a different job: one page,
no install, no code, and every figure explained in a sentence beside it rather
than in a section above it.

WHERE THE NUMBERS COME FROM

Only from reports/. This script reads the stores the pipeline wrote and injects
them into src/dashboard_template.html as one JSON payload. It computes nothing
of its own, with no exception, because a dashboard that computes is a second
implementation of the analysis and the two drift. If a figure is not in a store,
it does not appear on the page.

That is also what makes the page checkable: src/reconcile.py reads every number
in every document against the same stores, and the dashboard is built from them
rather than transcribed from the documents.

WHAT THE PAGE IS NOT ALLOWED TO DO

No interpolation. The cutoff panel lets a reader step through the eight decline
rates the pipeline actually computed. It does not slide smoothly between them,
because the values in between were never computed and a smooth slider would
invent them.
"""
from __future__ import annotations

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"
OUT = ROOT / "docs" / "index.html"

PRIMARY = "THIN_FILE"
SECONDARY = "THIN_FILE_SECONDARY"
SCORECARD = "scorecard"
NOEXT = "scorecard, no external scores"
PLUS = "scorecard + alternative features"
CHALLENGER = "challenger"


def store(name: str) -> dict:
    path = REPORTS / name
    if not path.exists():
        raise SystemExit(
            f"{path.relative_to(ROOT)} is missing. Run the pipeline first:\n"
            f"    python src/run_all.py"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def cohort_block(inc: dict, flag: str, label: str, definition: str) -> dict:
    b = inc[flag][SCORECARD]
    return {
        "label": label,
        "definition": definition,
        "cutoff_pd": b["cutoff_pd"],
        "fpr_ratio": b["false_positive_rate_ratio"],
        "gap": b["auc_gap"],
        "sides": [
            {"name": "thin file", **{k: b["thin"][k] for k in (
                "n", "default_rate", "auc", "false_positive_rate",
                "true_positive_rate", "mean_abs_calibration_gap_pp")}},
            {"name": "thick file", **{k: b["thick"][k] for k in (
                "n", "default_rate", "auc", "false_positive_rate",
                "true_positive_rate", "mean_abs_calibration_gap_pp")}},
        ],
    }


def remedies(inc: dict, der: dict, flag: str) -> list[dict]:
    """The three things tried in Phase 6, and what each did to the gap."""
    base = inc[flag][SCORECARD]
    out = []
    for key, label, what in (
        (NOEXT, "drop the external scores",
         "the counterfactual: refit with no credit-bureau score at all"),
        (PLUS, "add alternative features",
         "four features built from data a thin-file applicant does have"),
        (CHALLENGER, "use the stronger model",
         "gradient boosting on every column, explainability given up"),
    ):
        b = inc[flag][key]
        out.append({
            "label": label,
            "what": what,
            "gap": b["auc_gap"]["gap"],
            "ci_low": b["auc_gap"]["ci_low"],
            "ci_high": b["auc_gap"]["ci_high"],
            "real": b["auc_gap"]["excludes_zero"],
            "gap_move": der[flag][key]["gap_move"],
            "thin_fpr": b["thin"]["false_positive_rate"],
        })
    return [{
        "label": "the scorecard as it stands",
        "what": "the champion, unchanged",
        "gap": base["auc_gap"]["gap"],
        "ci_low": base["auc_gap"]["ci_low"],
        "ci_high": base["auc_gap"]["ci_high"],
        "real": base["auc_gap"]["excludes_zero"],
        "gap_move": 0.0,
        "thin_fpr": base["thin"]["false_positive_rate"],
    }] + out


def main() -> int:
    prep = store("prepare_metrics.json")
    sc = store("scorecard_metrics.json")
    ch = store("challenger_metrics.json")
    ev = store("evaluation_metrics.json")
    inc = store("inclusion_metrics.json")
    bus = store("business_metrics.json")
    lim = store("limits_metrics.json")
    der = store("derived_metrics.json")

    primary = inc[PRIMARY][SCORECARD]
    payload = {
        "meta": {
            "test_n": primary["thin"]["n"] + primary["thick"]["n"],
            "default_rate": prep["default_rate_pct"] / 100,
            "thin_n": primary["thin"]["n"],
            "sc_auc": sc["test"]["auc"],
            "ch_auc": ch["test"]["auc"],
            "sc_features": sc["n_features"],
            "ch_features": ch.get("n_features"),
            "decline_rate": inc["decline_rate"],
            "bootstrap": inc["bootstrap_reps"],
        },
        "cohorts": {
            "primary": cohort_block(inc, PRIMARY, "no bureau records at all",
                                    "the applicant has no rows in the credit "
                                    "bureau file"),
            "secondary": cohort_block(inc, SECONDARY, "two bureau records or fewer",
                                      "the wider definition, chosen from the "
                                      "observed distribution"),
        },
        "remedies": {
            "primary": remedies(inc, der, PRIMARY),
            "secondary": remedies(inc, der, SECONDARY),
        },
        "calibration": ev["scorecard_calibration"],
        "cutoffs": bus["cutoffs"],
        "money": {
            "book": bus["book"],
            "lgd": bus["assumptions"]["lgd"],
            "lgd_low": bus["assumptions"]["lgd_low"],
            "lgd_high": bus["assumptions"]["lgd_high"],
            "decomposition": bus["decomposition"]["total"],
            "reconciliation": bus["reconciliation"],
            "cohorts": {
                "primary": {s: {k: bus[PRIMARY][s][k] for k in (
                    "expected_loss_m", "realised_loss_m",
                    "shortfall_pct_of_expected")} for s in ("thin", "thick")},
            },
        },
        "limits": {
            "institutions": lim["institutions"],
            "causes": [{k: c[k] for k in ("label", "cited_in", "share", "observed")}
                       for c in lim["causes"]],
            "partly": lim["causes_partly_observed"],
            "not_observed": lim["causes_not_observed"],
            "with_none": lim["institutions_with_none"],
            "clean_case": lim["related_party"]["high_npl_among_the_rest"],
            "notice": lim["notice"],
        },
    }

    tpl = (HERE / "dashboard_template.html").read_text(encoding="utf-8")
    if "/*__DATA__*/" not in tpl:
        raise SystemExit("the template has no /*__DATA__*/ placeholder to fill")
    html = tpl.replace("/*__DATA__*/", json.dumps(payload, separators=(",", ":")))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8", newline="\n")

    print(f"  figures taken from {len(list(REPORTS.glob('*.json')))} stores, "
          f"none computed here")
    print(f"  cohorts        {', '.join(payload['cohorts'])}")
    print(f"  decline rates  {len(payload['cutoffs'])} computed points, no "
          f"interpolation between them")
    print(f"  causes         {len(payload['limits']['causes'])} stated, "
          f"{payload['limits']['not_observed']} this model does not observe")
    print(f"  written        {OUT.relative_to(ROOT)}  "
          f"({OUT.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
