# Phase 2: Data audit

**State: complete. Gated on your review of the two decisions at the bottom.**

Every number here comes from a query in `sql/`. Re-run the lot with:

```
python src/audit.py --write
```

which regenerates [reports/phase2-audit.md](../reports/phase2-audit.md). Nothing
in this document is typed by hand except the interpretation.

---

## The finding

**`EXT_SOURCE_3` is missing for 96.9% of thin-file applicants and 6.9% of
everyone else.**

| | thin file | thick file |
|---|---|---|
| applicants | 44,020 (14.3%) | 263,491 (85.7%) |
| default rate | 10.12% | 7.73% |
| `EXT_SOURCE_1` missing | 60.8% | 55.6% |
| `EXT_SOURCE_2` missing | 0.3% | 0.2% |
| **`EXT_SOURCE_3` missing** | **96.9%** | **6.9%** |

`EXT_SOURCE_1/2/3` are normalised scores from outside credit bureaux, and they
were the strongest predictors in the Kaggle competition by a wide margin. The
gap is specific to `EXT_SOURCE_3`: the second shows no gap at all and the first
only a small one. That pattern is consistent with `EXT_SOURCE_3` being derived
from bureau data, so no bureau file means no score.

This is the mechanism by which a model could be systematically worse about thin-
file applicants, and it is present in the data before anything is fitted.

**It is not yet the finding the project claims.** Missing data can be handled
well. Showing harm requires Phases 3 to 6: fit the scorecard, then compare
discrimination, calibration and the false-positive rate between the cohorts,
with and without the external scores.

## Where the thin-file line goes, and why there

The primary definition is "no rows at all in `bureau.csv`". That is not a round
number chosen for convenience. External-score availability collapses at exactly
zero and recovers immediately at one:

| bureau records | applicants | `EXT_SOURCE_3` missing | default rate |
|---|---|---|---|
| **0** | 44,020 | **96.9%** | 10.12% |
| 1 | 36,072 | 23.3% | 8.59% |
| 2 | 35,635 | 11.8% | 7.81% |
| 3 | 32,925 | 6.5% | 7.61% |
| 4 | 28,973 | 4.2% | 7.13% |
| 5 | 24,985 | 3.1% | 7.44% |
| 6 or more | 104,901 | 1.5% | 7.68% |

The line is drawn where the data already breaks.

Default rate also falls as bureau history grows, from 10.12% at zero records to
roughly 7.6% from three records on. The relationship is not perfectly monotonic
past four, so it should not be over-read.

**Secondary definition, for the robustness check:** at most 2 bureau records,
which is the bottom quartile of applicants who have any. Every later result is
reported under both, so a finding that depends on which cut was used is visible
as such rather than hidden.

## Structural integrity

All clean, which is worth having checked rather than assumed:

- 307,511 training rows, 307,511 distinct applicant ids, so no duplicates
- 48,744 test rows, no id appears in both train and test
- `TARGET` takes only 0 and 1, with no nulls
- every applicant in `bureau.csv` appears in train or test, with none left over
- 263,491 training applicants have bureau history, matching the thick-file
  cohort exactly

The overall default rate of 8.07% reconstructs from the two cohort rates
weighted by size, which confirms the join is not duplicating rows.

## Data-quality faults, and what Phase 3 does with each

| fault | rows | % | default rate | treatment |
|---|---|---|---|---|
| `DAYS_EMPLOYED = 365243` | 55,374 | 18.0% | 5.40% | null it, keep a flag |
| `ORGANIZATION_TYPE = 'XNA'` | 55,374 | 18.0% | 5.40% | same people, one flag covers both |
| `AMT_INCOME_TOTAL` > 900,000 | 278 | 0.1% | 5.40% | binning handles it |
| `AMT_INCOME_TOTAL` > 10,000,000 | 3 | 0.0% | 33.3% | kept and binned |
| `CODE_GENDER = 'XNA'` | 4 | 0.0% | 0% | folds into the largest category |
| `NAME_FAMILY_STATUS = 'Unknown'` | 2 | 0.0% | 0% | folds into the largest category |

**The employment sentinel is the one that matters.** 365,243 days is a thousand
years. Left as a number, the model is told these applicants have worked for a
millennium. It is a perfect one-to-one match with `ORGANIZATION_TYPE = 'XNA'`,
and the people behind it are 55,352 pensioners and 22 unemployed applicants.

They default at 5.40% against the book's overall 8.07%, so **the sentinel
carries real signal and must not simply be dropped.** Null the number, add a
flag. Both rates are stored, the first by `sql/04_quality.sql` and the second as
`default_rate_pct` in `reports/prepare_metrics.json`.

They are not disproportionately thin-file (15.1% against 14.1%), so this fault
does not confound the main comparison.

**One number that looks like a mistake and is not.** Three unrelated rows above
report 5.40%. Checked: 2,990/55,374 = 5.3996% and 15/278 = 5.3957%, <!-- reconcile-allow: arithmetic worked in the open; the operands and the quotients are the working, not results the pipeline stores -->
and the two
groups overlap in only 11 rows. Two different fractions that both round to 5.40.

## Missingness

Of 122 columns, the worst are the building-characteristic blocks:
`COMMONAREA_*` at 69.9%, `NONLIVINGAPARTMENTS_*` at 69.4%, `LIVINGAPARTMENTS_*`
and `FONDKAPREMONT_MODE` at 68.4%, `OWN_CAR_AGE` at 66.0%.

High missingness is not disqualifying here. In a weight-of-evidence scorecard,
"missing" is a bin like any other and can carry signal of its own. What matters
is whether a column is missing *unevenly between the cohorts*, which is the
question asked of the external scores specifically.

`EXT_SOURCE_1` is missing for 56.4% of the whole book, which is why the project
cannot simply drop the external scores and move on. They are the strongest
predictors available and they are already patchy for everybody.

---

## Two decisions, both yours

**1. The secondary thin-file threshold. DECIDED: 2 or fewer bureau records**,
the bottom quartile of those with any, covering 37.6% of the training book. The
alternative was 1 or fewer, at 26.0%. The looser cut is the stronger robustness
test because it dilutes the cohort more; if the finding survives it, it is not
an artefact of where the line sits.

*(An earlier draft of this section said 41.2% and 27.8%. <!-- reconcile-allow: superseded figures, kept deliberately so the correction is visible -->
Those came from the
distribution over all of `bureau.csv`, which includes applicants belonging to
`application_test`. Measured against `application_train`, where the model is
actually fitted, the figures are 37.6% and 26.0%.)*

**2. Whether to add the optional files later.** `previous_application`,
`bureau_balance`, `POS_CASH_balance`, `installments_payments` and
`credit_card_balance` are downloaded and sitting in the zip, unused. They are
where most of the competition's accuracy came from. The plan adds them only
after the baseline works, each in its own commit stating what it changed. Say if
you would rather leave them out entirely and keep the project to one table.

**Next:** Phase 3, the weight-of-evidence scorecard. Weight of evidence and
information value get explained in plain language before any code is written.
