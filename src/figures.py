"""Generate every results table that appears in the documents.

The project's governing rule is that no number appears in a document which the
code does not produce. Tables were previously typed into the documents by hand,
which is how a band weight came to be one digit out and how 140 figures came to
be stale when the row order was pinned and the split moved.

This module is the fix. Each table in `docs/` has a generator here, named for
the document and section it belongs to, and the document carries the generated
block. Restating a document after a re-run is then a copy, not a transcription.

    python src/figures.py              # every table
    python src/figures.py phase6       # every table whose name starts "phase6"
    python src/figures.py --list       # the names
    python src/figures.py --write      # reports/derived_metrics.json

Nothing here reads a document or writes one. It reads `reports/` and prints.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"

PRIMARY = "THIN_FILE"
SECONDARY = "THIN_FILE_SECONDARY"
SCORECARD = "scorecard"
NOEXT = "scorecard, no external scores"
PLUS = "scorecard + alternative features"
CHALLENGER = "challenger"


def _json(name: str) -> dict:
    path = REPORTS / name
    if not path.exists():
        raise SystemExit(
            f"{path.relative_to(ROOT)} is missing. Run the pipeline first:\n"
            f"    python src/run_all.py"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def _csv(name: str) -> list[dict]:
    path = REPORTS / name
    if not path.exists():
        raise SystemExit(
            f"{path.relative_to(ROOT)} is missing. Run the pipeline first:\n"
            f"    python src/run_all.py"
        )
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def table(rows: list[list[str]], align: list[str] | None = None) -> str:
    """Render a markdown table. rows[0] is the header."""
    head, body = rows[0], rows[1:]
    if align is None:
        align = ["---"] * len(head)
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(align) + "|"]
    for r in body:
        out.append("| " + " | ".join(r) + " |")
    return "\n".join(out)


def pct(x: float, dp: int = 1) -> str:
    return f"{x * 100:.{dp}f}%"


def pp(x: float, dp: int = 2) -> str:
    return f"{x:+.{dp}f}pp"


def money(x: float, dp: int = 1) -> str:
    """Millions of currency units, which is the only unit Phase 7 prints."""
    return f"{x:,.{dp}f}"


def verdict(gap: dict) -> str:
    return "**real**" if gap["excludes_zero"] else "*not demonstrated*"


def ci(gap: dict) -> str:
    return f"[{gap['ci_low']:+.4f}, {gap['ci_high']:+.4f}]"


# --------------------------------------------------------------------------
# Phase 3, the champion scorecard
# --------------------------------------------------------------------------

def phase3_bands_ext3() -> str:
    """EXT_SOURCE_3 binned, the worked example."""
    rows = [r for r in _csv("bands.csv") if r["column"] == "EXT_SOURCE_3"]
    out = [["band", "rows", "%", "default rate", "WoE", "IV"]]
    for r in rows:
        label = r["bin"]
        if label == "b0":
            label = "b0 (lowest)"
        elif label == rows[-1]["bin"]:
            label = f"{label} (highest)"
        out.append([
            label,
            f"{int(r['n']):,}",
            pct(float(r["pct_of_rows"])),
            pct(float(r["default_rate"]), 2),
            f"{float(r['woe']):+.3f}",
            f"{float(r['iv']):.3f}",
        ])
    return table(out)


def phase3_iv_top() -> str:
    """The strongest variables by information value."""
    rows = _csv("information_value.csv")[:7]
    out = [["", "IV", "strength"]]
    for r in rows:
        out.append([f"`{r['column']}`", f"{float(r['iv']):.4f}", r["strength"]])
    return table(out)


def phase3_selection() -> str:
    """The selection funnel, as a sentence rather than a table."""
    sc = _json("scorecard_metrics.json")
    iv = _csv("information_value.csv")
    binned = sc["n_columns_binned"]
    cleared = sum(1 for r in iv if float(r["iv"]) >= 0.02)
    fitted = len(sc["first_fit_coefs"])
    kept = sc["n_features"]
    dropped_corr = cleared - fitted
    dropped_sign = len(sc["dropped_for_sign"])
    return (
        f"{cleared} of {binned} variables cleared IV 0.02. Of those, "
        f"{dropped_corr} were dropped for correlating above 0.80 with a "
        f"stronger variable. {fitted} were fitted, and {dropped_sign} of those "
        f"were dropped for a positive coefficient, leaving {kept}."
    )


def phase3_performance() -> str:
    """Scorecard train and test discrimination."""
    sc = _json("scorecard_metrics.json")
    out = [["", "AUC", "Gini", "KS"]]
    for label, key in (("train", "train"), ("**test**", "test")):
        b = sc[key]
        bold = "**{}**".format if key == "test" else str
        out.append([
            label,
            bold(f"{b['auc']:.4f}"),
            bold(f"{b['gini']:.4f}"),
            bold(f"{b['ks']:.4f}"),
        ])
    return table(out)


def phase3_sign_flips() -> str:
    """The fitted weights that pointed the wrong way and were dropped."""
    sc = _json("scorecard_metrics.json")
    coefs = sc["dropped_for_sign_coefs"]
    out = [["feature", "coefficient"]]
    for name in sorted(coefs, key=lambda k: -coefs[k]):
        out.append([f"`{name}`", f"{coefs[name]:+.4f}"])
    return table(out)


def phase3_sign_cost() -> str:
    """What the sign discipline cost in AUC."""
    sc = _json("scorecard_metrics.json")
    return (
        f"test AUC {sc['test_auc_before_sign_drop']:.4f} before the drop, "
        f"{sc['test']['auc']:.4f} after, a cost of "
        f"{sc['sign_discipline_auc_cost']:.4f}"
    )


# --------------------------------------------------------------------------
# Phase 4, the challenger
# --------------------------------------------------------------------------

def phase4_comparison() -> str:
    """Scorecard against challenger on the held-out test set."""
    sc = _json("scorecard_metrics.json")
    ch = _json("challenger_metrics.json")
    out = [["", "features", "train AUC", "test AUC", "test Gini", "test KS"]]
    out.append([
        "scorecard", str(sc["n_features"]),
        f"{sc['train']['auc']:.4f}", f"{sc['test']['auc']:.4f}",
        f"{sc['test']['gini']:.4f}", f"{sc['test']['ks']:.4f}",
    ])
    out.append([
        "**challenger**", str(ch["n_features"]),
        f"{ch['train']['auc']:.4f}", f"**{ch['test']['auc']:.4f}**",
        f"{ch['test']['gini']:.4f}", f"{ch['test']['ks']:.4f}",
    ])
    out.append([
        "gap", "", "",
        f"**{ch['test']['auc'] - sc['test']['auc']:+.4f}**",
        f"{ch['test']['gini'] - sc['test']['gini']:+.4f}",
        f"{ch['test']['ks'] - sc['test']['ks']:+.4f}",
    ])
    return table(out)


def phase4_overfit() -> str:
    """Train-to-test fall, which the AUC column hides.

    The gap column is train minus test, so a positive number is the amount of
    apparent strength that does not survive out of sample.
    """
    sc = _json("scorecard_metrics.json")
    ch = _json("challenger_metrics.json")
    out = [["", "train", "test", "train minus test"]]
    for label, m in (("scorecard", sc), ("challenger", ch)):
        out.append([
            label, f"{m['train']['auc']:.4f}", f"{m['test']['auc']:.4f}",
            f"**{m['train']['auc'] - m['test']['auc']:+.4f}**",
        ])
    return table(out)


def phase4_importance() -> str:
    """What the challenger leans on."""
    rows = _csv("challenger_importance.csv")[:6]
    out = [["feature", "share of total gain"]]
    for r in rows:
        out.append([f"`{r['feature']}`", f"{float(r['share_pct']):.2f}%"])
    return table(out)


# --------------------------------------------------------------------------
# Phase 5, evaluation
# --------------------------------------------------------------------------

def phase5_headline() -> str:
    """Discrimination and calibration side by side."""
    ev = _json("evaluation_metrics.json")
    out = [["", "AUC", "Gini", "KS", "Brier", "worst band gap", "mean band gap"]]
    for label, key in (("scorecard", "scorecard"), ("**challenger**", "challenger")):
        m = ev[key]
        out.append([
            label, f"{m['auc']:.4f}", f"{m['gini']:.4f}", f"{m['ks']:.4f}",
            f"{m['brier']:.5f}", f"{m['worst_band_gap_pp']:.2f}pp",
            f"{m['mean_abs_band_gap_pp']:.2f}pp",
        ])
    return table(out)


def _calibration(key: str) -> str:
    ev = _json("evaluation_metrics.json")
    rows = ev[key]
    out = [["band", "applicants", "predicted", "actual", "gap"]]
    for r in rows:
        label = str(r["band"])
        if r["band"] == 1:
            label = "1 (safest)"
        elif r["band"] == len(rows):
            label = f"{r['band']} (riskiest)"
        out.append([
            label, f"{r['applicants']:,}",
            pct(r["predicted"], 2), pct(r["actual"], 2), pp(r["gap_pp"]),
        ])
    return table(out)


def phase5_calibration_scorecard() -> str:
    """Calibration by score band, scorecard."""
    return _calibration("scorecard_calibration")


def phase5_calibration_challenger() -> str:
    """Calibration by score band, challenger."""
    return _calibration("challenger_calibration")


def phase5_psi() -> str:
    """Population stability, which is a check on the split not on the model."""
    ev = _json("evaluation_metrics.json")
    out = [["", "PSI vs test", "PSI vs `application_test`"]]
    for label, key in (("scorecard", "scorecard"), ("challenger", "challenger")):
        m = ev[key]
        out.append([
            label, f"{m['psi_vs_test']:.5f}", f"{m['psi_vs_application_test']:.5f}",
        ])
    return table(out)


# --------------------------------------------------------------------------
# Phase 6, the inclusion test
# --------------------------------------------------------------------------

def phase6_headline() -> str:
    """The scorecard at one policy cutoff, primary definition."""
    inc = _json("inclusion_metrics.json")
    b = inc[PRIMARY][SCORECARD]
    t, k = b["thin"], b["thick"]
    out = [["scorecard, primary definition", "thin file", "thick file"]]
    out.append(["applicants", f"{t['n']:,}", f"{k['n']:,}"])
    out.append([
        "actual default rate",
        pct(t["default_rate"], 2), pct(k["default_rate"], 2),
    ])
    out.append([
        "**good borrowers refused**",
        f"**{pct(t['false_positive_rate'])}**", f"**{pct(k['false_positive_rate'])}**",
    ])
    out.append([
        "bad borrowers caught",
        pct(t["true_positive_rate"]), pct(k["true_positive_rate"]),
    ])
    return table(out)


def phase6_discrimination() -> str:
    """The AUC gap under both cohort definitions, both models."""
    inc = _json("inclusion_metrics.json")
    out = [["", "thin AUC", "thick AUC", "gap", "95% CI", "verdict"]]
    for cohort, heading in (
        (PRIMARY, "**Primary: zero bureau records**"),
        (SECONDARY, "**Secondary: 2 or fewer records**"),
    ):
        out.append([heading, "", "", "", "", ""])
        for model in (SCORECARD, CHALLENGER):
            b = inc[cohort][model]
            g = b["auc_gap"]
            out.append([
                model, f"{b['thin']['auc']:.4f}", f"{b['thick']['auc']:.4f}",
                f"{g['gap']:+.4f}", ci(g), verdict(g),
            ])
    return table(out)


def phase6_false_positive_ratios() -> str:
    """The refusal disparity, every model and both definitions."""
    inc = _json("inclusion_metrics.json")
    out = [["", "primary", "secondary"]]
    for model in (SCORECARD, NOEXT, PLUS, CHALLENGER):
        out.append([
            model,
            f"{inc[PRIMARY][model]['false_positive_rate_ratio']:.2f}x",
            f"{inc[SECONDARY][model]['false_positive_rate_ratio']:.2f}x",
        ])
    return table(out)


def _remedy_contrast(base: str, other: str, cohort: str = PRIMARY) -> str:
    inc = _json("inclusion_metrics.json")
    a, b = inc[cohort][base], inc[cohort][other]
    rows = [
        ("thin AUC", f"{a['thin']['auc']:.4f}", f"{b['thin']['auc']:.4f}"),
        ("thick AUC", f"{a['thick']['auc']:.4f}", f"{b['thick']['auc']:.4f}"),
        ("AUC gap",
         f"{a['auc_gap']['gap']:+.4f} {verdict(a['auc_gap'])}",
         f"{b['auc_gap']['gap']:+.4f} {verdict(b['auc_gap'])}"),
        ("**good thin-file borrowers refused**",
         f"**{pct(a['thin']['false_positive_rate'])}**",
         f"**{pct(b['thin']['false_positive_rate'])}**"),
        ("good thick-file borrowers refused",
         pct(a["thick"]["false_positive_rate"]),
         pct(b["thick"]["false_positive_rate"])),
        ("ratio",
         f"{a['false_positive_rate_ratio']:.2f}x",
         f"**{b['false_positive_rate_ratio']:.2f}x**"),
        ("thin-file calibration gap",
         f"{a['thin']['mean_abs_calibration_gap_pp']:.2f}pp",
         f"{b['thin']['mean_abs_calibration_gap_pp']:.2f}pp"),
    ]
    return rows


def phase6_noext() -> str:
    """Withholding the external scores, the first remedy."""
    rows = _remedy_contrast(SCORECARD, NOEXT)
    out = [["scorecard, primary definition", "with external scores", "without"]]
    out.extend([list(r) for r in rows])
    return table(out)


def phase6_plus() -> str:
    """Adding bureau-free alternative features, the third remedy."""
    rows = _remedy_contrast(SCORECARD, PLUS)
    out = [["scorecard, primary definition", "baseline", "+ alternative features"]]
    out.extend([list(r) for r in rows])
    return table(out)


def phase6_advantage() -> str:
    """The challenger's edge over the scorecard, by cohort."""
    inc = _json("inclusion_metrics.json")
    out = [["", "challenger minus scorecard, AUC"]]
    a = inc[PRIMARY]["challenger_advantage_over_scorecard"]
    out.append(["thin file", f"**{a['thin']:+.4f}**"])
    out.append(["thick file", f"{a['thick']:+.4f}"])
    out.append(["contrast", f"{a['contrast']:.4f}"])
    return table(out)


def phase6_remedies() -> str:
    """Every remedy tested, against the gap and against the harm."""
    inc = _json("inclusion_metrics.json")
    base = inc[PRIMARY][SCORECARD]
    base_gap = base["auc_gap"]["gap"]
    base_fpr = base["thin"]["false_positive_rate"]
    out = [["", "gap", "effect on the gap", "good thin-file refused"]]
    for label, model in (
        ("withhold the external scores", NOEXT),
        ("add alternative features", PLUS),
        ("use gradient boosting", CHALLENGER),
    ):
        b = inc[PRIMARY][model]
        g = b["auc_gap"]
        move = g["gap"] - base_gap
        fpr = b["thin"]["false_positive_rate"]
        direction = "better" if fpr < base_fpr else "**worse**"
        out.append([
            label,
            f"{g['gap']:+.4f} {verdict(g)}",
            f"{move:+.4f}",
            f"{pct(base_fpr)} to {pct(fpr)}, {direction}",
        ])
    return table(out)


def phase6_coverage() -> str:
    """The Phase 6 premise: in-house history reaches both cohorts."""
    aud = _json("audit_metrics.json")
    rows = aud["06_in_house_history.sql"]
    hinge = {r["cohort"]: r for r in aud["01_thin_file_hinge.sql"]}
    out = [["cohort", "applicants", "with in-house history", "`EXT_SOURCE_3` present"]]
    for r in rows:
        name = r["cohort"]
        h = next(
            (v for k, v in hinge.items() if ("thin" in k) == ("thin" in name)), None
        )
        present = f"{100 - h['ext3_missing_pct']:.1f}%" if h else "n/a"
        out.append([
            name, f"{r['applicants']:,}",
            f"{r['pct_with_in_house_history']:.1f}%", present,
        ])
    return table(out)


# --------------------------------------------------------------------------
# The audit's claims table
# --------------------------------------------------------------------------

def audit_claims() -> str:
    """Every headline claim, its value, and the script that writes it."""
    sc = _json("scorecard_metrics.json")
    ch = _json("challenger_metrics.json")
    inc = _json("inclusion_metrics.json")
    aud = _json("audit_metrics.json")
    hinge = {r["cohort"]: r for r in aud["01_thin_file_hinge.sql"]}
    thin_h = next(v for k, v in hinge.items() if "thin" in k)
    thick_h = next(v for k, v in hinge.items() if "thin" not in k)
    house = {r["cohort"]: r for r in aud["06_in_house_history.sql"]}
    thin_ho = next(v for k, v in house.items() if "thin" in k)
    thick_ho = next(v for k, v in house.items() if "thin" not in k)
    p = inc[PRIMARY][SCORECARD]
    s = inc[SECONDARY][SCORECARD]
    out = [["claim", "value", "produced by"]]
    out.append([
        "`EXT_SOURCE_3` missing, thin vs thick",
        f"{thin_h['ext3_missing_pct']:.1f}% vs {thick_h['ext3_missing_pct']:.1f}%",
        "`sql/01_thin_file_hinge.sql`",
    ])
    out.append([
        "external scores' share of challenger gain",
        f"{ch['ext_source_gain_share_pct']:.2f}%", "`src/challenger.py`",
    ])
    out.append([
        "scorecard test AUC", f"{sc['test']['auc']:.4f}", "`src/scorecard.py`",
    ])
    out.append([
        "challenger test AUC", f"{ch['test']['auc']:.4f}", "`src/challenger.py`",
    ])
    out.append([
        "good thin-file borrowers refused",
        f"{pct(p['thin']['false_positive_rate'])} vs {pct(p['thick']['false_positive_rate'])}",
        "`src/inclusion.py`",
    ])
    out.append([
        "bad borrowers caught, thin vs thick",
        f"{pct(p['thin']['true_positive_rate'])} vs {pct(p['thick']['true_positive_rate'])}",
        "`src/inclusion.py`",
    ])
    out.append([
        "AUC gap, primary definition",
        f"{p['auc_gap']['gap']:+.4f} {ci(p['auc_gap'])}", "`src/inclusion.py`",
    ])
    out.append([
        "AUC gap, secondary definition",
        f"{s['auc_gap']['gap']:+.4f} {ci(s['auc_gap'])}", "`src/inclusion.py`",
    ])
    out.append([
        "in-house history coverage",
        f"{thin_ho['pct_with_in_house_history']:.1f}% vs {thick_ho['pct_with_in_house_history']:.1f}%",
        "`sql/06_in_house_history.sql`",
    ])
    return table(out)


# --------------------------------------------------------------------------
# Derived quantities
# --------------------------------------------------------------------------
# A difference between two stored numbers is itself a number in a document, and
# entry 3 of docs/verification.md is what happens when such a figure is left to
# be computed on the page: it was subtracted from two already-rounded values and
# published wrong, twice. So every difference a table or a sentence here relies
# on is written to its own store, and `src/reconcile.py` checks the documents
# against that store like any other.

# --------------------------------------------------------------------------
# Phase 7, the money
# --------------------------------------------------------------------------

def phase7_book() -> str:
    """The test book: what the model expected to lose and what it lost."""
    b = _json("business_metrics.json")["book"]
    out = [["", "millions", "% of exposure"]]
    out.append(["exposure written (EAD proxy, an assumption)", money(b["ead_m"]), ""])
    out.append(["**expected loss**, PD x LGD x EAD",
                f"**{money(b['expected_loss_m'])}**",
                pct(b["expected_loss_rate"], 2)])
    out.append(["**realised loss**, LGD x EAD of the actual defaulters",
                f"**{money(b['realised_loss_m'])}**",
                pct(b["realised_loss_rate"], 2)])
    out.append([f"95% interval on realised loss, {_json('business_metrics.json')['assumptions']['bootstrap_reps']:,} resamples",
                f"{money(b['realised_loss_ci_low_m'])} to {money(b['realised_loss_ci_high_m'])}",
                ""])
    out.append(["**shortfall**, realised minus expected",
                f"**{b['shortfall_m']:+,.1f}**",
                f"{b['shortfall_pct_of_expected']:+.1f}% of expected"])
    return table(out, ["---", "---:", "---:"])


def phase7_lgd_sensitivity() -> str:
    """LGD is an assumption, so the loss figure moves with it."""
    rows = _json("business_metrics.json")["lgd_sensitivity"]
    out = [["LGD (assumed)", "expected loss", "realised loss", "expected as % of exposure"]]
    for r in rows:
        label = pct(r["lgd"], 0)
        if r["lgd"] == 0.45:
            label = f"**{label}**, the Basel foundation-IRB value used throughout"
        out.append([label, money(r["expected_loss_m"]), money(r["realised_loss_m"]),
                    pct(r["expected_loss_rate"], 2)])
    return table(out, ["---", "---:", "---:", "---:"])


def phase7_cutoffs() -> str:
    """Every decline rate, and what it trades. Money in millions."""
    rows = _json("business_metrics.json")["cutoffs"]
    policy = _json("business_metrics.json")["assumptions"]["policy_decline_rate"]
    out = [["decline rate", "cutoff PD", "good refused", "defaulters caught",
            "realised loss avoided", "good lending turned away",
            "lending forgone per unit avoided"]]
    for r in rows:
        rate = pct(r["decline_rate"], 0)
        if r["decline_rate"] == policy:
            rate = f"**{rate}**"
        out.append([
            rate,
            "none" if r["cutoff_pd"] is None else pct(r["cutoff_pd"], 2),
            pct(r["false_positive_rate"]),
            pct(r["true_positive_rate"]),
            money(r["realised_loss_avoided_m"]),
            money(r["good_lending_turned_away_m"]),
            "n/a" if r["good_lending_per_unit_avoided"] is None
            else f"{r['good_lending_per_unit_avoided']:.2f}",
        ])
    return table(out, ["---"] + ["---:"] * 6)


def _cohort_money(flag: str) -> str:
    b = _json("business_metrics.json")[flag]
    out = [["", "applicants", "exposure", "expected loss", "realised loss",
            "shortfall", "loss avoided", "lending forgone", "ratio"]]
    for side in ("thin", "thick"):
        s = b[side]
        a = s["at_policy"]
        out.append([
            side,
            f"{s['n']:,}",
            money(s["ead_m"]),
            money(s["expected_loss_m"]),
            money(s["realised_loss_m"]),
            f"{s['shortfall_m']:+,.1f} ({s['shortfall_pct_of_expected']:+.2f}%)",
            money(a["realised_loss_avoided_m"]),
            money(a["good_lending_turned_away_m"]),
            f"**{a['good_lending_per_unit_avoided']:.2f}**",
        ])
    return table(out, ["---"] + ["---:"] * 8)


def phase7_cohorts() -> str:
    """The money, split by the primary thin-file definition."""
    return _cohort_money(PRIMARY)


def phase7_cohorts_secondary() -> str:
    """The same, on the secondary definition."""
    return _cohort_money(SECONDARY)


def phase7_decomposition() -> str:
    """The shortfall split three ways, only one of which Phase 5 can see."""
    d = _json("business_metrics.json")["decomposition"]["total"]
    out = [["", "millions", "share of the shortfall"]]
    out.append(["predicted risk leaning against loan size inside the band",
                f"{d['pd_size_tilt_m']:+,.1f}",
                pct(d["pd_size_tilt_share_pct"] / 100)])
    out.append(["the rate being wrong, which is Phase 5's calibration gap",
                f"{d['rate_error_m']:+,.1f}",
                pct(d["rate_error_share_pct"] / 100)])
    out.append(["**the defaulters being the bigger loans**",
                f"**{d['default_size_m']:+,.1f}**",
                f"**{pct(d['default_size_share_pct'] / 100)}**"])
    out.append(["total shortfall", f"{d['shortfall_m']:+,.1f}", pct(1.0, 0)])
    return table(out, ["---", "---:", "---:"])


def phase7_exposure_of_defaulters() -> str:
    """Mean exposure of the applicants who defaulted against those who did not."""
    e = _json("business_metrics.json")["exposure_of_defaulters"]
    out = [["", "defaulted", "did not", "ratio"]]
    out.append(["**the whole book**",
                f"{e['mean_ead_default']:,.0f}",
                f"{e['mean_ead_good']:,.0f}",
                f"**{e['ratio_whole_book']:.4f}**"])
    for r in e["by_band"]:
        label = f"band {r['band']}"
        if r["band"] == 1:
            label += " (safest)"
        elif r["band"] == len(e["by_band"]):
            label += " (riskiest)"
        out.append([label, f"{r['mean_ead_default']:,.0f}",
                    f"{r['mean_ead_good']:,.0f}", f"{r['ratio']:.4f}"])
    return table(out, ["---", "---:", "---:", "---:"])


def phase7_band_losses() -> str:
    """Expected against realised loss inside each score band."""
    rows = _json("business_metrics.json")["band_losses"]
    out = [["band", "exposure", "predicted", "actual", "expected loss",
            "realised loss", "shortfall"]]
    for r in rows:
        label = str(r["band"])
        if r["band"] == 1:
            label += " (safest)"
        elif r["band"] == len(rows):
            label += " (riskiest)"
        out.append([
            label, money(r["ead_m"]), pct(r["predicted"], 2), pct(r["actual"], 2),
            money(r["expected_loss_m"]), money(r["realised_loss_m"]),
            f"{r['shortfall_m']:+,.1f} ({r['shortfall_pct_of_expected']:+.1f}%)",
        ])
    return table(out, ["---"] + ["---:"] * 6)


def phase7_explainability() -> str:
    """What the readable model costs at the same decline rate, in money."""
    b = _json("business_metrics.json")
    sc, ch = b["policy"], b["challenger_at_policy"]
    out = [["at the same decline rate", "scorecard", "challenger", "difference"]]
    rows = [
        ("defaulters refused", "bad_refused_n", "{:,}"),
        ("good borrowers refused", "good_refused_n", "{:,}"),
        ("realised loss avoided", "realised_loss_avoided_m", "money"),
        ("good lending turned away", "good_lending_turned_away_m", "money"),
        ("lending forgone per unit avoided", "good_lending_per_unit_avoided", "{:.2f}"),
    ]
    for label, key, fmt in rows:
        a, c = sc[key], ch[key]
        if fmt == "money":
            cells = [money(a), money(c), f"{c - a:+,.1f}"]
        elif fmt == "{:,}":
            cells = [f"{a:,}", f"{c:,}", f"{c - a:+,}"]
        else:
            cells = [f"{a:.2f}", f"{c:.2f}", f"{c - a:+.2f}"]
        out.append([label, *cells])
    return table(out, ["---", "---:", "---:", "---:"])


def phase7_ltv_test() -> str:
    """Is the composition effect loan-to-value, or loan size? The bracket."""
    L = _json("business_metrics.json")["ltv_test"]
    q = L["permutation"]
    out = [["each score band split by", "composition term", "share of it removed"]]
    out.append(["nothing: score bands alone",
                f"{L['baseline_composition_m']:+,.1f}", "0%"])
    out.append([f"**loan-to-value**, the ratio of the two amounts ({L['groups']} groups)",
                f"**{L['ltv_composition_m']:+,.1f}**",
                f"**{pct(L['ltv_removed_pct'] / 100)}**"])
    out.append([f"the same labels permuted inside each band, {L['permutations']:,} times",
                "",
                f"median {pct(q['median_removed_pct'] / 100)}, 95% range "
                f"{pct(q['ci_low_pct'] / 100)} to {pct(q['ci_high_pct'] / 100)}"])
    out.append(["exposure itself, which is the ceiling",
                f"{L['exposure_composition_m']:+,.1f}",
                pct(L["exposure_removed_pct"] / 100)])
    return table(out, ["---", "---:", "---:"])


def phase7_ltv_terciles() -> str:
    """Default rate by within-band loan-to-value tercile, pooled over the bands."""
    L = _json("business_metrics.json")["ltv_test"]
    out = [["within-band tercile", "applicants", "mean ratio", "default rate",
            "mean exposure"]]
    for r in L["terciles"]:
        label = f"{r['group']}"
        if r["group"] == 1:
            label += " (lowest ratio)"
        elif r["group"] == len(L["terciles"]):
            label += " (highest)"
        out.append([label, f"{r['n']:,}", f"{r['mean_ltv']:.4f}",
                    pct(r["default_rate"], 2), f"{r['mean_ead']:,.0f}"])
    return table(out, ["---", "---:", "---:", "---:", "---:"])


def phase7_reconciliation() -> str:
    """The multiplier that brings expected loss up to what happened."""
    r = _json("business_metrics.json")["reconciliation"]
    out = [["", "multiplier"]]
    out.append(["**the whole book**", f"**{r['book']:.4f}**"])
    for flag, label in ((PRIMARY, "no bureau records"),
                        (SECONDARY, "two or fewer")):
        out.append([f"thin-file, {label}", f"{r[flag]['thin']:.4f}"])
        out.append([f"thick-file, against it", f"{r[flag]['thick']:.4f}"])
    out.append(["by score band, the narrowest",
                f"{r['narrowest_band_multiplier']:.4f}"])
    out.append(["by score band, the widest", f"{r['widest_band_multiplier']:.4f}"])
    return table(out, ["---", "---:"])


# --------------------------------------------------------------------------
# Phase 8, the limits
# --------------------------------------------------------------------------

def phase8_causes() -> str:
    """The Bank of Ghana's stated causes, against what this model observes."""
    L = _json("limits_metrics.json")
    n = L["institutions"]
    out = [["stated cause", "cited in", "share", "does this model observe it?"]]
    for r in L["causes"]:
        mark = "**in part**" if r["observed"] == "partly" else "no"
        out.append([r["label"], f"{r['cited_in']} of {n}", pct(r["share"]), mark])
    return table(out, ["---", "---:", "---:", "---"])


def phase8_rollup() -> str:
    """The same thing counted two ways: by cause, and by institution."""
    L = _json("limits_metrics.json")
    n = L["institutions"]
    out = [["", "count"]]
    out.append(["stated causes this model observes in part",
                f"{L['causes_partly_observed']} of {len(L['causes'])}"])
    out.append(["stated causes it does not observe at all",
                f"**{L['causes_not_observed']} of {len(L['causes'])}**"])
    out.append(["institutions with a stated cause it observes in part",
                f"{L['institutions_with_a_cause_this_model_observes']} of {n}"])
    out.append(["**institutions where it observes nothing in the notice**",
                f"**{L['institutions_with_none']} of {n}**"])
    out.append(["institutions with a non-performing book cited and no "
                "related-party exposure beside it",
                f"**{L['related_party']['high_npl_among_the_rest']} of {n}**"])
    out.append(["mean stated causes per institution",
                f"{L['mean_causes_per_institution']:.2f}"])
    return table(out, ["---", "---:"])


def phase8_cooccurrence() -> str:
    """Related-party exposure against the causes cited beside it."""
    L = _json("limits_metrics.json")
    r = L["related_party"]
    out = [["", f"related-party cited ({r['cited_in']})",
            f"not cited ({r['without_it']})"]]
    for label, a, b in (
        ("misreporting or false accounting", "misreporting_among_them",
         "misreporting_among_the_rest"),
        ("liquidity failure", "liquidity_among_them", "liquidity_among_the_rest"),
        ("high non-performing loans", "high_npl_among_them",
         "high_npl_among_the_rest"),
    ):
        out.append([label, f"{r[a]} of {r['cited_in']}",
                    f"{r[b]} of {r['without_it']}"])
    return table(out, ["---", "---:", "---:"])


def derived() -> dict:
    """Every quantity the documents derive from two or more stored values."""
    sc = _json("scorecard_metrics.json")
    ch = _json("challenger_metrics.json")
    ev = _json("evaluation_metrics.json")
    inc = _json("inclusion_metrics.json")
    aud = _json("audit_metrics.json")
    hinge = {("thin" if "thin" in r["cohort"] else "thick"): r
             for r in aud["01_thin_file_hinge.sql"]}

    out: dict = {}

    out["challenger_minus_scorecard"] = {
        k: ch["test"][k] - sc["test"][k] for k in ("auc", "gini", "ks")
    }
    out["train_minus_test_auc"] = {
        "scorecard": sc["train"]["auc"] - sc["test"]["auc"],
        "challenger": ch["train"]["auc"] - ch["test"]["auc"],
    }
    out["ext_source_3_present_pct"] = {
        side: 100 - r["ext3_missing_pct"] for side, r in hinge.items()
    }

    # what each remedy did to the gap, and to each cohort's discrimination
    for cohort in (PRIMARY, SECONDARY):
        base = inc[cohort][SCORECARD]
        block: dict = {}
        for model in (NOEXT, PLUS, CHALLENGER):
            b = inc[cohort][model]
            block[model] = {
                "gap_move": b["auc_gap"]["gap"] - base["auc_gap"]["gap"],
                "thin_auc_lift": b["thin"]["auc"] - base["thin"]["auc"],
                "thick_auc_lift": b["thick"]["auc"] - base["thick"]["auc"],
                "thin_fpr_move_pp": (
                    b["thin"]["false_positive_rate"]
                    - base["thin"]["false_positive_rate"]
                ) * 100,
            }
        # how many remedies of the mildest kind would close the gap, which is
        # a rhetorical figure in PHASE6.md and so is computed rather than guessed
        # the ratio of the two cohorts' calibration gaps, which docs/PHASE7.md
        # sets against the ratio of their money shortfalls. A derived figure
        # the documents quote has to be stored, or it gets divided by hand off
        # whatever is printed on the page.
        block["calibration_gap_ratio_thin_over_thick"] = (
            base["thin"]["mean_abs_calibration_gap_pp"]
            / base["thick"]["mean_abs_calibration_gap_pp"]
        )
        move = block[PLUS]["gap_move"]
        block["remedies_to_close_gap_at_plus_rate"] = (
            abs(base["auc_gap"]["gap"] / move) if move else None
        )
        out[cohort] = block

    # how many bands each fit produced, which docs/verification.md quotes
    for label, name in (
        ("scorecard", "bands.csv"),
        ("scorecard_noext", "bands_noext.csv"),
        ("scorecard_plus", "bands_plus.csv"),
    ):
        rows = _csv(name)
        out.setdefault("bands", {})[label] = {
            "bands": len(rows),
            "variables": len({r["column"] for r in rows}),
        }

    # the top calibration band understates risk; Phase 7 needs the relative size
    for key in ("scorecard", "challenger"):
        band = ev[f"{key}_calibration"][-1]
        out.setdefault("top_band_understatement_pct", {})[key] = (
            band["gap_pp"] / 100 / band["actual"] * 100
        )
    return out


def write_store() -> Path:
    """Write reports/derived_metrics.json."""
    path = REPORTS / "derived_metrics.json"
    path.write_text(json.dumps(derived(), indent=2), encoding="utf-8")
    return path


TABLES = {
    name: fn
    for name, fn in sorted(globals().items())
    if callable(fn)
    and not name.startswith("_")
    and (name.startswith("phase") or name.startswith("audit"))
}


def main(argv: list[str]) -> int:
    if "--write" in argv:
        path = write_store()
        print(f"  wrote {path.relative_to(ROOT)}")
        return 0
    if "--list" in argv:
        for name, fn in TABLES.items():
            print(f"  {name:34s} {(fn.__doc__ or '').splitlines()[0]}")
        return 0
    prefixes = [a for a in argv if not a.startswith("-")]
    chosen = {
        n: f for n, f in TABLES.items()
        if not prefixes or any(n.startswith(p) for p in prefixes)
    }
    if not chosen:
        print(f"no table matches {prefixes}. --list shows the names.")
        return 1
    for name, fn in chosen.items():
        print(f"\n### {name}")
        doc = (fn.__doc__ or "").splitlines()[0]
        if doc:
            print(f"# {doc}")
        print()
        print(fn())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
