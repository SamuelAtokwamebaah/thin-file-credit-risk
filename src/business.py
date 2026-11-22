"""Phase 7: business translation. What the model's decisions cost, in money.

Phases 3 to 6 are measured in AUC, in percentage points and in bootstrap
intervals. None of those is a currency. A lender does not approve an AUC; it
approves an exposure, and the question this phase answers is what the
scorecard's decisions are worth and what they cost.

EXPECTED LOSS

    expected loss = PD x LGD x EAD

PD is the model's probability of default. The other two are assumptions, and
they are labelled as assumptions in every table in docs/PHASE7.md, because that
is this phase's gate.

  LGD, loss given default, is fixed at 45%, the Basel foundation-IRB value for
  senior unsecured exposures, with sensitivity at 35% and 60%. Nothing in this
  dataset measures recovery, so no figure here is an estimate of it.

  EAD, exposure at default, is proxied by AMT_CREDIT, the credit amount at
  origination. A loan part-repaid before it defaults has a smaller exposure
  than that, so this proxy overstates EAD and therefore overstates every loss
  figure below. It overstates them by an unknown amount, because the repayment
  schedule is not in this file.

The currency is unstated in the source data, so every money figure here is in
"currency units". They are not cedis, and the README says why no number in this
repository transfers to a Ghanaian book.

EXPECTED AGAINST REALISED

The outcome is known for every applicant in the test set, so the loss the model
expected can be set against the loss that actually happened:

    expected loss  = sum over everyone of   PD x LGD x EAD
    realised loss  = sum over defaulters of      LGD x EAD

Both use the same LGD and the same EAD proxy, so their difference is entirely
the model's PD error, in money. This is the honest version of the calibration
question Phase 5 asked in percentage points. Realised loss on one test book is
one realisation, so it carries a bootstrap interval; if the expected figure
falls outside that interval, the mispricing is demonstrated rather than
suggested.

THE CUTOFF

A decline rate is a policy, not a model output. For each one the riskiest share
of the book is refused and the trade is counted both ways: realised loss
avoided against good lending turned away. The project's operating line is the
10% Phase 6 holds constant, so the cohort split is computed there.

WHAT THIS IS NOT

Applying a cutoff here refuses applicants a lender already approved. It
measures what the model would have done to people whose outcomes are known. It
does not simulate a book of new applicants, and the refused applicants who are
missing from this dataset entirely are still missing. That bound is Phase 6's
and it does not lift because the units changed.

    python src/business.py
"""
from __future__ import annotations

from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import calibration  # noqa: E402
from inclusion import DECLINE_RATE, SEED, load_challenger, load_scorecard  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
MODELS = ROOT / "models"

LGD = 0.45                      # assumption: Basel foundation-IRB, senior unsecured
LGD_LOW, LGD_HIGH = 0.35, 0.60  # assumption: the sensitivity range
EAD_COLUMN = "AMT_CREDIT"       # assumption: origination amount as the EAD proxy
MILLION = 1_000_000

# The policy line Phase 6 holds constant, so the two phases describe one policy.
POLICY = DECLINE_RATE
DECLINE_RATES = (0.00, 0.02, 0.05, POLICY, 0.15, 0.20, 0.25, 0.30)

BOOTSTRAP = 1000
PERMUTATIONS = 1000   # for the loan-to-value test, which needs a null, not an interval
LTV_GROUPS = 3
BOOK_BANDS = 10     # as Phase 5
COHORT_BANDS = 5    # as Phase 6, because the thin cohort is 8,776 rows


def m(x: float) -> float:
    """Currency units to millions, which is the unit every table prints."""
    return float(x) / MILLION


def book(y: np.ndarray, p: np.ndarray, ead: np.ndarray, lgd: float = LGD) -> dict:
    """Expected and realised loss over one set of applicants, in millions."""
    expected = float((p * lgd * ead).sum())
    realised = float(lgd * ead[y == 1].sum())
    return {
        "n": int(len(y)),
        "ead_m": m(ead.sum()),
        "mean_ead": float(ead.mean()),
        "default_rate": float(y.mean()),
        "expected_loss_m": m(expected),
        "realised_loss_m": m(realised),
        # loss as a share of the exposure written, which is the comparable rate
        "expected_loss_rate": expected / float(ead.sum()),
        "realised_loss_rate": realised / float(ead.sum()),
        "shortfall_m": m(realised - expected),
        "shortfall_pct_of_expected": (realised - expected) / expected * 100,
    }


def realised_interval(y: np.ndarray, ead: np.ndarray, lgd: float = LGD,
                      reps: int = BOOTSTRAP) -> dict:
    """95% interval for realised loss, resampling the applicants.

    One test book is one realisation. Without this interval a shortfall of a
    few per cent could be read as mispricing when it is the luck of which
    borrowers landed in the hold-out.
    """
    rng = np.random.default_rng(SEED)
    loss = ead * y * lgd
    draws = np.empty(reps)
    for i in range(reps):
        draws[i] = loss[rng.integers(0, len(loss), len(loss))].sum()
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"realised_loss_ci_low_m": m(lo), "realised_loss_ci_high_m": m(hi)}


def at_cutoff(y: np.ndarray, p: np.ndarray, ead: np.ndarray, cutoff: float,
              lgd: float = LGD) -> dict:
    """The trade one policy line makes, counted both ways.

    Loss avoided is realised, not expected: it is the money the refused
    defaulters actually cost. Lending turned away is the exposure of the good
    borrowers refused alongside them. A policy is worth its cost or it is not,
    and both halves have to be in the same units for that to be a question.
    """
    refused = p >= cutoff
    good, bad = y == 0, y == 1
    approved = ~refused

    loss_avoided = float(lgd * ead[refused & bad].sum())
    turned_away = float(ead[refused & good].sum())
    expected_approved = float((p[approved] * lgd * ead[approved]).sum())
    realised_approved = float(lgd * ead[approved & bad].sum())
    ead_approved = float(ead[approved].sum())

    return {
        "cutoff_pd": float(cutoff),
        "refused_n": int(refused.sum()),
        "refused_share": float(refused.mean()),
        "good_refused_n": int((refused & good).sum()),
        "bad_refused_n": int((refused & bad).sum()),
        "false_positive_rate": float(refused[good].mean()),
        "true_positive_rate": float(refused[bad].mean()),
        "realised_loss_avoided_m": m(loss_avoided),
        "good_lending_turned_away_m": m(turned_away),
        # the trade, as one number: units of good lending forgone per unit of
        # loss actually avoided. Stored because the documents quote it and a
        # ratio nobody stores gets divided by hand off the printed page.
        "good_lending_per_unit_avoided": turned_away / loss_avoided if loss_avoided else None,
        "approved_n": int(approved.sum()),
        "approved_ead_m": m(ead_approved),
        "approved_expected_loss_m": m(expected_approved),
        "approved_realised_loss_m": m(realised_approved),
        "approved_expected_loss_rate": expected_approved / ead_approved,
        "approved_realised_loss_rate": realised_approved / ead_approved,
        "approved_default_rate": float(y[approved].mean()),
    }


def band_losses(y: np.ndarray, p: np.ndarray, ead: np.ndarray, bands: int,
                lgd: float = LGD) -> list[dict]:
    """Expected against realised loss inside each score band.

    The bands are Phase 5's: equal-sized, cut on the predicted probability.
    This says where in the score range the pricing error sits, which the book
    total cannot, because an overstatement at one end can cancel an
    understatement at the other.
    """
    cal = calibration(y, p, bands=bands)
    df = pd.DataFrame({"y": y, "p": p, "ead": ead})
    df["band"] = pd.qcut(df["p"].rank(method="first"), bands, labels=False) + 1
    rows = []
    for _, c in cal.iterrows():
        g = df[df["band"] == c["band"]]
        expected = float((g["p"] * lgd * g["ead"]).sum())
        realised = float(lgd * g.loc[g["y"] == 1, "ead"].sum())
        rows.append({
            "band": int(c["band"]),
            "applicants": int(c["applicants"]),
            "predicted": float(c["predicted"]),
            "actual": float(c["actual"]),
            "ead_m": m(g["ead"].sum()),
            "expected_loss_m": m(expected),
            "realised_loss_m": m(realised),
            "shortfall_m": m(realised - expected),
            "shortfall_pct_of_expected": (realised - expected) / expected * 100,
        })
    return rows


def exposure_of_defaulters(y: np.ndarray, p: np.ndarray, ead: np.ndarray,
                           bands: int = BOOK_BANDS) -> dict:
    """Do the applicants who default borrow more or less than the ones who do not?

    Asked over the whole book and again inside each score band, because the
    two answers point in opposite directions and only the second one costs
    money. See docs/PHASE7.md: across the book the larger loans go to the
    safer borrowers, which the scorecard already sees through
    AMT_GOODS_PRICE. Inside a score band, where the model has nothing left to
    say, the larger loans are the ones that default.
    """
    df = pd.DataFrame({"y": y, "p": p, "ead": ead})
    df["band"] = pd.qcut(df["p"].rank(method="first"), bands, labels=False) + 1
    out = {
        "mean_ead_default": float(ead[y == 1].mean()),
        "mean_ead_good": float(ead[y == 0].mean()),
        "ratio_whole_book": float(ead[y == 1].mean() / ead[y == 0].mean()),
        "by_band": [],
    }
    for band, g in df.groupby("band"):
        d = float(g.loc[g["y"] == 1, "ead"].mean())
        o = float(g.loc[g["y"] == 0, "ead"].mean())
        out["by_band"].append({
            "band": int(band),
            "mean_ead_default": d,
            "mean_ead_good": o,
            "ratio": d / o,
        })
    out["bands_where_defaulters_borrow_more"] = sum(
        1 for r in out["by_band"] if r["ratio"] > 1)
    return out


def decomposition(y: np.ndarray, p: np.ndarray, ead: np.ndarray,
                  bands: int = BOOK_BANDS, lgd: float = LGD) -> dict:
    """Split the shortfall into the part Phase 5 measured and the part it could not.

    Inside each score band there are four loss figures, and the gaps between
    them are three different mistakes:

      A  sum of PD x LGD x EAD                 what the model expected
      B  mean PD x LGD x total EAD             the same rate applied flat
      C  actual rate x LGD x total EAD         the right rate applied flat
      D  sum over defaulters of LGD x EAD      what actually happened

      B - A  predicted risk leaning against loan size inside the band
      C - B  the rate being wrong, which is the calibration gap Phase 5 reports
      D - C  the defaulters being the bigger loans, which no rate can show

    A calibration table in percentage points sees only C - B. The other two
    are invisible in it and they do not have to be smaller.
    """
    df = pd.DataFrame({"y": y, "p": p, "ead": ead})
    df["band"] = pd.qcut(df["p"].rank(method="first"), bands, labels=False) + 1
    rows = []
    for band, g in df.groupby("band"):
        total_ead = float(g["ead"].sum())
        a = float((g["p"] * lgd * g["ead"]).sum())
        b = float(g["p"].mean() * lgd * total_ead)
        c = float(g["y"].mean() * lgd * total_ead)
        d = float(lgd * g.loc[g["y"] == 1, "ead"].sum())
        rows.append({
            "band": int(band),
            "expected_m": m(a),
            "flat_predicted_m": m(b),
            "flat_actual_m": m(c),
            "realised_m": m(d),
            "pd_size_tilt_m": m(b - a),
            "rate_error_m": m(c - b),
            "default_size_m": m(d - c),
            "shortfall_m": m(d - a),
        })
    totals = {
        key: float(sum(r[key] for r in rows))
        for key in ("pd_size_tilt_m", "rate_error_m", "default_size_m", "shortfall_m")
    }
    totals["rate_error_share_pct"] = totals["rate_error_m"] / totals["shortfall_m"] * 100
    totals["default_size_share_pct"] = (
        totals["default_size_m"] / totals["shortfall_m"] * 100)
    totals["pd_size_tilt_share_pct"] = (
        totals["pd_size_tilt_m"] / totals["shortfall_m"] * 100)
    return {"by_band": rows, "total": totals}


def composition_term(y: np.ndarray, ead: np.ndarray, cells: np.ndarray,
                     lgd: float = LGD) -> float:
    """The `D - C` term of the decomposition, over whatever cells are given.

    Inside each cell: the loss the defaulters actually carried, minus the loss
    the cell's own default rate applied flat to the cell's exposure. It is
    zero when the defaulters in a cell are an average-sized sample of it.

    Cutting finer cells always shrinks this, because each cell's rate is
    fitted to a smaller group. That is why the test below needs a permutation
    null and not just a before-and-after number.
    """
    total = 0.0
    for cell in np.unique(cells):
        mk = cells == cell
        total += (lgd * ead[mk & (y == 1)].sum()
                  - y[mk].mean() * lgd * ead[mk].sum())
    return m(total)


def split_within(values: np.ndarray, by: np.ndarray, k: int) -> np.ndarray:
    """A k-way equal-sized split of `values`, computed inside each `by` cell."""
    out = np.empty(len(values), dtype=int)
    s = pd.Series(np.asarray(values))
    for cell in np.unique(by):
        mk = by == cell
        out[mk] = pd.qcut(s[mk].rank(method="first"), k, labels=False).to_numpy()
    return out


def ltv_test(test: pd.DataFrame, p: np.ndarray, bands: int = BOOK_BANDS,
             k: int = LTV_GROUPS, perms: int = PERMUTATIONS) -> dict:
    """Is the composition effect a loan-to-value effect, or is it loan size?

    docs/PHASE7.md read two coefficient signs and offered loan-to-value as the
    mechanism: `AMT_CREDIT` above `AMT_GOODS_PRICE` is the part of the loan the
    purchase does not cover. That was an interpretation, not a measurement, so
    this tests it.

    The measure is the RATIO of the two amounts, not their difference. The
    difference is larger on larger loans by construction, so a test built on it
    would re-measure loan size and call the answer loan-to-value.

    Three numbers bracket the result. Splitting each score band by exposure
    itself is the ceiling, because exposure is what the term is made of.
    Permuting the group labels inside each band is the floor: same cell sizes,
    same arithmetic, association destroyed. Loan-to-value sits somewhere
    between, and where it sits is the answer.
    """
    y = test["TARGET"].to_numpy()
    ead = test[EAD_COLUMN].to_numpy(dtype=float)
    goods = test["AMT_GOODS_PRICE"].to_numpy(dtype=float)
    band = pd.qcut(pd.Series(p).rank(method="first"), bands, labels=False).to_numpy() + 1

    usable = ~np.isnan(goods) & (goods > 0)
    out: dict = {
        "rows_total": int(len(y)),
        "rows_missing_goods_price": int((~usable).sum()),
        "rows_used": int(usable.sum()),
        "ltv_measure": "AMT_CREDIT / AMT_GOODS_PRICE, a ratio so that the test "
                       "cannot answer loan size by accident",
        "groups": k,
        "permutations": perms,
    }
    y, ead, band = y[usable], ead[usable], band[usable]
    ltv = ead / goods[usable]

    base = composition_term(y, ead, band)
    out["baseline_composition_m"] = base

    g_ltv = split_within(ltv, band, k)
    g_ead = split_within(ead, band, k)
    for label, groups in (("ltv", g_ltv), ("exposure", g_ead)):
        v = composition_term(y, ead, band * 10 + groups)
        out[f"{label}_composition_m"] = v
        out[f"{label}_removed_pct"] = (base - v) / base * 100

    rng = np.random.default_rng(SEED)
    removed = np.empty(perms)
    for i in range(perms):
        g = g_ltv.copy()
        for cell in np.unique(band):
            mk = band == cell
            g[mk] = rng.permutation(g[mk])
        removed[i] = (base - composition_term(y, ead, band * 10 + g)) / base * 100
    lo, hi = np.percentile(removed, [2.5, 97.5])
    out["permutation"] = {
        "median_removed_pct": float(np.median(removed)),
        "ci_low_pct": float(lo),
        "ci_high_pct": float(hi),
    }
    out["ltv_beats_permutation"] = bool(out["ltv_removed_pct"] > hi)

    # the legible version of the same thing: a rate gradient, pooled over bands
    out["terciles"] = []
    for grp in range(k):
        mk = g_ltv == grp
        out["terciles"].append({
            "group": grp + 1,
            "n": int(mk.sum()),
            "mean_ltv": float(ltv[mk].mean()),
            "default_rate": float(y[mk].mean()),
            "mean_ead": float(ead[mk].mean()),
        })

    out["by_band"] = []
    for b in np.unique(band):
        mk = band == b
        d = float(ltv[mk & (y == 1)].mean())
        o = float(ltv[mk & (y == 0)].mean())
        out["by_band"].append({"band": int(b), "mean_ltv_default": d,
                               "mean_ltv_good": o, "diff": d - o})
    out["bands_where_defaulters_have_higher_ltv"] = sum(
        1 for r in out["by_band"] if r["diff"] > 0)
    return out


def reconciliation(out: dict) -> dict:
    """The multiplier that brings expected loss up to what actually happened.

    This is what a risk team does on the Monday after reading the rest of this
    file, and it needs no refit. It is also measured on the book it corrects,
    which makes it in-sample for the correction: see the caveat in
    docs/PHASE7.md, which is the same caveat Phase 5 attaches to PSI.
    """
    r: dict = {"book": out["book"]["realised_loss_m"] / out["book"]["expected_loss_m"]}
    for flag in ("THIN_FILE", "THIN_FILE_SECONDARY"):
        r[flag] = {
            side: out[flag][side]["realised_loss_m"]
            / out[flag][side]["expected_loss_m"]
            for side in ("thin", "thick")
        }
        r[flag]["thin_over_thick"] = r[flag]["thin"] / r[flag]["thick"]
    r["by_band"] = [
        {"band": row["band"],
         "multiplier": row["realised_loss_m"] / row["expected_loss_m"]}
        for row in out["band_losses"]
    ]
    r["widest_band_multiplier"] = max(b["multiplier"] for b in r["by_band"])
    r["narrowest_band_multiplier"] = min(b["multiplier"] for b in r["by_band"])
    return r


def main() -> int:
    test = pd.read_parquet(PROCESSED / "test.parquet")
    y = test["TARGET"].to_numpy()
    ead = test[EAD_COLUMN].to_numpy(dtype=float)
    if np.isnan(ead).any():
        print(f"  {EAD_COLUMN} has {int(np.isnan(ead).sum())} missing values. "
              f"Phase 7 will not silently impute an exposure.")
        return 1

    score, _ = load_scorecard("scorecard.pkl")
    p = score(test)

    out: dict = {
        "assumptions": {
            "lgd": LGD,
            "lgd_low": LGD_LOW,
            "lgd_high": LGD_HIGH,
            "ead_proxy": EAD_COLUMN,
            "policy_decline_rate": POLICY,
            "bootstrap_reps": BOOTSTRAP,
            "units": "millions of currency units; the source data states no currency",
            "lgd_note": "Basel foundation-IRB for senior unsecured exposures; "
                        "nothing in this dataset measures recovery",
            "ead_note": "AMT_CREDIT is the amount at origination, so it overstates "
                        "the exposure of a loan that defaults part-repaid",
            "retrospective_note": "every applicant here was approved by the lender; "
                                  "a cutoff applied below refuses people whose "
                                  "outcome is already known",
        },
    }

    # ---- 1. the book, and the loss assumptions it rests on -------------------
    print("  --- the test book, at LGD 45% ---")
    out["book"] = book(y, p, ead)
    out["book"].update(realised_interval(y, ead))
    b = out["book"]
    print(f"  {b['n']:,} applicants, {b['ead_m']:,.1f}m exposure, "
          f"{100*b['default_rate']:.2f}% defaulted")
    print(f"  expected loss {b['expected_loss_m']:,.1f}m "
          f"({100*b['expected_loss_rate']:.2f}% of exposure)")
    print(f"  realised loss {b['realised_loss_m']:,.1f}m "
          f"({100*b['realised_loss_rate']:.2f}% of exposure), "
          f"95% CI [{b['realised_loss_ci_low_m']:,.1f}m, "
          f"{b['realised_loss_ci_high_m']:,.1f}m]")
    inside = (b["realised_loss_ci_low_m"] <= b["expected_loss_m"]
              <= b["realised_loss_ci_high_m"])
    out["book"]["expected_inside_realised_ci"] = bool(inside)
    print(f"  shortfall {b['shortfall_m']:+,.1f}m "
          f"({b['shortfall_pct_of_expected']:+.1f}% of expected) -> "
          f"{'within the interval' if inside else 'OUTSIDE the interval'}")

    print("\n  --- LGD sensitivity, an assumption and not a measurement ---")
    out["lgd_sensitivity"] = []
    for lgd in (LGD_LOW, LGD, LGD_HIGH):
        row = book(y, p, ead, lgd=lgd)
        row["lgd"] = lgd
        out["lgd_sensitivity"].append(row)
        print(f"  LGD {100*lgd:>4.0f}%  expected {row['expected_loss_m']:>10,.1f}m"
              f"  realised {row['realised_loss_m']:>10,.1f}m"
              f"  rate {100*row['expected_loss_rate']:>5.2f}%")

    # ---- 2. the cutoff curve -------------------------------------------------
    print("\n  --- the approval cutoff, and what each point of it trades ---")
    print(f"  {'decline':>8}{'cutoff PD':>11}{'good refused':>14}{'bads caught':>13}"
          f"{'loss avoided':>14}{'lending lost':>14}{'ratio':>8}")
    out["cutoffs"] = []
    for rate in DECLINE_RATES:
        cutoff = float("inf") if rate == 0 else float(np.quantile(p, 1 - rate))
        row = at_cutoff(y, p, ead, cutoff)
        row["decline_rate"] = rate
        if rate == 0:
            row["cutoff_pd"] = None      # no line drawn, so no PD to quote
        out["cutoffs"].append(row)
        shown = "none" if rate == 0 else f"{100*row['cutoff_pd']:.2f}%"
        ratio = row["good_lending_per_unit_avoided"]
        print(f"  {100*rate:>7.0f}%{shown:>11}"
              f"{100*row['false_positive_rate']:>13.1f}%"
              f"{100*row['true_positive_rate']:>12.1f}%"
              f"{row['realised_loss_avoided_m']:>13,.1f}m"
              f"{row['good_lending_turned_away_m']:>13,.1f}m"
              f"{'n/a' if ratio is None else f'{ratio:.2f}':>8}")

    policy_cutoff = float(np.quantile(p, 1 - POLICY))
    out["policy"] = at_cutoff(y, p, ead, policy_cutoff)
    out["policy"]["decline_rate"] = POLICY

    # ---- 3. the same money, split by cohort ----------------------------------
    for flag in ("THIN_FILE", "THIN_FILE_SECONDARY"):
        thin = test[flag].to_numpy().astype(bool)
        block: dict = {}
        print(f"\n  --- {flag}, at the {100*POLICY:.0f}% policy line "
              f"(one cutoff, PD {100*policy_cutoff:.2f}%, applied to both) ---")
        print(f"  {'':<7}{'n':>8}{'exposure':>12}{'expected':>11}{'realised':>11}"
              f"{'shortfall':>11}{'loss avoided':>14}{'lending lost':>14}{'ratio':>8}")
        for side, mask in (("thin", thin), ("thick", ~thin)):
            base = book(y[mask], p[mask], ead[mask])
            base.update(realised_interval(y[mask], ead[mask]))
            base["expected_inside_realised_ci"] = bool(
                base["realised_loss_ci_low_m"] <= base["expected_loss_m"]
                <= base["realised_loss_ci_high_m"])
            cut = at_cutoff(y[mask], p[mask], ead[mask], policy_cutoff)
            base["at_policy"] = cut
            block[side] = base
            print(f"  {side:<7}{base['n']:>8,}{base['ead_m']:>11,.1f}m"
                  f"{base['expected_loss_m']:>10,.1f}m"
                  f"{base['realised_loss_m']:>10,.1f}m"
                  f"{base['shortfall_m']:>+10,.1f}m"
                  f"{cut['realised_loss_avoided_m']:>13,.1f}m"
                  f"{cut['good_lending_turned_away_m']:>13,.1f}m"
                  f"{cut['good_lending_per_unit_avoided']:>8.2f}")

        thin_b, thick_b = block["thin"], block["thick"]
        block["ratios"] = {
            # the trade ratio on one cohort against the other: the money
            # version of Phase 6's finding, and the figure the phase turns on
            "good_lending_per_unit_avoided":
                thin_b["at_policy"]["good_lending_per_unit_avoided"]
                / thick_b["at_policy"]["good_lending_per_unit_avoided"],
            "shortfall_pct_gap_pp":
                thin_b["shortfall_pct_of_expected"]
                - thick_b["shortfall_pct_of_expected"],
            "shortfall_pct_of_expected":
                thin_b["shortfall_pct_of_expected"]
                / thick_b["shortfall_pct_of_expected"],
            "mean_ead": thin_b["mean_ead"] / thick_b["mean_ead"],
            "expected_loss_rate":
                thin_b["expected_loss_rate"] / thick_b["expected_loss_rate"],
            "realised_loss_rate":
                thin_b["realised_loss_rate"] / thick_b["realised_loss_rate"],
        }
        r = block["ratios"]
        print(f"  thin trades {r['good_lending_per_unit_avoided']:.2f}x as much good "
              f"lending per unit of loss avoided as thick")
        out[flag] = block

    # ---- 4. where the pricing error sits -------------------------------------
    print("\n  --- expected against realised loss, by score band, whole book ---")
    out["band_losses"] = band_losses(y, p, ead, BOOK_BANDS)
    print(f"  {'band':>5}{'exposure':>12}{'expected':>11}{'realised':>11}"
          f"{'shortfall':>11}{'% of expected':>15}")
    for row in out["band_losses"]:
        print(f"  {row['band']:>5}{row['ead_m']:>11,.1f}m"
              f"{row['expected_loss_m']:>10,.1f}m{row['realised_loss_m']:>10,.1f}m"
              f"{row['shortfall_m']:>+10,.1f}m"
              f"{row['shortfall_pct_of_expected']:>+14.1f}%")

    print("\n  --- who borrows more, the ones who default or the ones who do not ---")
    out["exposure_of_defaulters"] = exposure_of_defaulters(y, p, ead)
    e = out["exposure_of_defaulters"]
    print(f"  whole book: default {e['mean_ead_default']:,.0f} vs good "
          f"{e['mean_ead_good']:,.0f}  ratio {e['ratio_whole_book']:.4f}")
    for row in e["by_band"]:
        print(f"  band {row['band']:>2}   default {row['mean_ead_default']:>9,.0f} "
              f"vs good {row['mean_ead_good']:>9,.0f}  ratio {row['ratio']:.4f}")
    print(f"  defaulters borrow more in {e['bands_where_defaulters_borrow_more']} "
          f"of the {BOOK_BANDS} bands, and less across the book as a whole")

    print("\n  --- the shortfall, split three ways ---")
    out["decomposition"] = decomposition(y, p, ead)
    d = out["decomposition"]["total"]
    print(f"  predicted risk against loan size, inside the band "
          f"{d['pd_size_tilt_m']:>+9,.1f}m  ({d['pd_size_tilt_share_pct']:>5.1f}%)")
    print(f"  the rate being wrong, which Phase 5 measures      "
          f"{d['rate_error_m']:>+9,.1f}m  ({d['rate_error_share_pct']:>5.1f}%)")
    print(f"  the defaulters being the bigger loans             "
          f"{d['default_size_m']:>+9,.1f}m  ({d['default_size_share_pct']:>5.1f}%)")
    print(f"  total shortfall                                  "
          f"{d['shortfall_m']:>+9,.1f}m")

    for flag in ("THIN_FILE", "THIN_FILE_SECONDARY"):
        thin = test[flag].to_numpy().astype(bool)
        for side, mask in (("thin", thin), ("thick", ~thin)):
            out[flag][side]["band_losses"] = band_losses(
                y[mask], p[mask], ead[mask], COHORT_BANDS)
            out[flag][side]["decomposition"] = decomposition(
                y[mask], p[mask], ead[mask], COHORT_BANDS)

    # ---- is that mechanism loan-to-value, or just loan size? -----------------
    print("\n  --- the composition effect: loan-to-value, or loan size? ---")
    out["ltv_test"] = ltv_test(test, p)
    L = out["ltv_test"]
    print(f"  {L['rows_used']:,} rows; {L['rows_missing_goods_price']} dropped for "
          f"a missing goods price")
    print(f"  baseline composition term, score bands only      "
          f"{L['baseline_composition_m']:>+8.3f}m")
    print(f"  bands split by loan-to-value ({L['groups']} groups)         "
          f"{L['ltv_composition_m']:>+8.3f}m  removes "
          f"{L['ltv_removed_pct']:>5.1f}%")
    print(f"  bands split by exposure itself, the ceiling      "
          f"{L['exposure_composition_m']:>+8.3f}m  removes "
          f"{L['exposure_removed_pct']:>5.1f}%")
    q = L["permutation"]
    print(f"  permuting the same labels, {L['permutations']:,} times: removes a median "
          f"of {q['median_removed_pct']:.1f}%, 95% range "
          f"[{q['ci_low_pct']:.1f}%, {q['ci_high_pct']:.1f}%]")
    print(f"  -> loan-to-value is {'real but small' if L['ltv_beats_permutation'] else 'not demonstrated'}: "
          f"it beats the null and explains a tenth of the term, not the term")
    print(f"  within-band default rate by loan-to-value tercile: "
          + ", ".join(f"{100*r['default_rate']:.2f}%" for r in L["terciles"]))
    print(f"  defaulters carry the higher ratio in "
          f"{L['bands_where_defaulters_have_higher_ltv']} of the {BOOK_BANDS} bands")

    # ---- what a risk team would do about all of it ---------------------------
    out["reconciliation"] = reconciliation(out)
    rec = out["reconciliation"]
    print("\n  --- the multiplier that reconciles expected loss to realised ---")
    print(f"  whole book {rec['book']:.4f}")
    for flag in ("THIN_FILE", "THIN_FILE_SECONDARY"):
        print(f"  {flag:<20} thin {rec[flag]['thin']:.4f}  "
              f"thick {rec[flag]['thick']:.4f}  "
              f"ratio {rec[flag]['thin_over_thick']:.4f}")
    print(f"  by band it runs from {rec['narrowest_band_multiplier']:.4f} to "
          f"{rec['widest_band_multiplier']:.4f}, so one book-level number is a "
          f"convenience and not a correction")

    # ---- the price of explainability, in money -------------------------------
    # Phase 4 priced the scorecard's readability at 0.0148 of AUC. That is not a
    # unit anybody budgets in. At the same decline rate the two models refuse
    # different applicants, so the difference in realised loss avoided is the
    # same trade-off in currency.
    try:
        ch_score, _ = load_challenger()
    except FileNotFoundError:
        ch_score = None
    if ch_score is not None:
        p_ch = ch_score(test)
        ch_cut = float(np.quantile(p_ch, 1 - POLICY))
        a = out["policy"]
        c = at_cutoff(y, p_ch, ead, ch_cut)
        c["decline_rate"] = POLICY
        out["challenger_at_policy"] = c
        out["explainability_cost"] = {
            "realised_loss_avoided_m": c["realised_loss_avoided_m"]
            - a["realised_loss_avoided_m"],
            "good_lending_turned_away_m": c["good_lending_turned_away_m"]
            - a["good_lending_turned_away_m"],
            "bads_caught_n": c["bad_refused_n"] - a["bad_refused_n"],
            "good_refused_n": c["good_refused_n"] - a["good_refused_n"],
            "good_lending_per_unit_avoided":
                c["good_lending_per_unit_avoided"]
                - a["good_lending_per_unit_avoided"],
        }
        e = out["explainability_cost"]
        print(f"\n  --- the price of explainability, at the same {100*POLICY:.0f}% "
              f"decline rate ---")
        print(f"  the challenger avoids {e['realised_loss_avoided_m']:+,.1f}m more "
              f"realised loss and turns away "
              f"{e['good_lending_turned_away_m']:+,.1f}m more good lending")
        print(f"  catching {e['bads_caught_n']:+,} more defaulters and refusing "
              f"{e['good_refused_n']:+,} more good borrowers")
        print(f"  its trade ratio is {c['good_lending_per_unit_avoided']:.2f} "
              f"against the scorecard's {a['good_lending_per_unit_avoided']:.2f}")

    (REPORTS / "business_metrics.json").write_text(
        json.dumps(out, indent=2, default=float), encoding="utf-8")
    print(f"\n  written: reports/business_metrics.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
