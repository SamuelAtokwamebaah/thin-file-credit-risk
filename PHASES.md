# Phases, and the gate between them

This project is built in eleven phases. Each one stops for review before the next
begins. The point of the gate is that a modelling project accumulates quiet
decisions, and a decision that is never stated is a decision nobody can check
later.

## The rule this project runs on

**No number appears in the README or the dashboard that the code in this
repository does not produce.** Phase 11 exists to enforce it: a clean clone, a
full re-run, and every published figure re-derived from the output. Mismatches
are listed and fixed before anything is pushed.

The sibling repository `ghana-banking-collapse` carries a withdrawn finding,
removed after exactly this kind of check. That is the standard here too.

---

## Phase 1: setup

Folder structure, pinned requirements, licence, citation metadata, and the
instructions for obtaining the data. No data, no code, no results.

**Gate:** the layout and the dependency set are agreed.

## Phase 2: data audit

Missingness, the default rate, class balance, and leakage risks, written as SQL
over DuckDB so the checks are inspectable rather than buried in a notebook.

Defines the thin-file flag from `bureau.csv`:

- **Primary:** the applicant has no rows in `bureau.csv` at all.
- **Secondary:** the applicant has very few rows, with the threshold chosen from
  the observed distribution and stated, not assumed.

Both definitions carry through every later result, so a finding that holds under
one and not the other is reported as such.

Reports how often `EXT_SOURCE_1/2/3` are missing for thin-file against
thick-file applicants. This is the hinge of the whole project: if the external
scores are systematically absent for thin-file borrowers, then a model leaning
on them is leaning on something that is not there.

**Gate:** the audit is read and the thin-file definition is accepted.

## Phase 3: champion model, an explainable scorecard

Logistic regression over weight-of-evidence binned features, with information
value used for selection. Both are explained in plain language before any code
is written, because a scorecard its builder cannot explain is worse than no
scorecard.

**Gate:** the binning is inspected and the selected features make sense.

## Phase 4: challenger model

LightGBM on the same split, the same underlying features, and the same seed.
Compared fairly, and the accuracy against explainability trade-off discussed in
terms a credit committee would actually use.

**Gate:** the comparison is accepted as fair.

## Phase 5: evaluation the way credit risk teams do it

AUC, Gini, the KS statistic, and calibration as predicted against actual default
rate by score band.

Accuracy is never a headline metric here, and the reason is stated in the
README: at roughly an 8% default rate, a model that predicts "no default" for
every applicant is about 92% accurate and completely worthless.

True out-of-time validation is impossible because the dataset carries no
application dates. That is stated rather than faked. In its place, the
population stability index is computed between `application_train` and the
unlabelled `application_test`, which needs no labels.

**Gate:** the metric set is agreed before any number is quoted.

## Phase 6: the inclusion test, which is the actual question

Among approved borrowers only, thin-file against thick-file on:

- discrimination, as AUC within each group
- calibration, meaning whether the predicted rate matches the observed rate in
  each group
- false positive rate at a fixed cutoff, which is the good borrower wrongly
  refused, and the number that matters for financial inclusion

Then the same comparison for a model built without `EXT_SOURCE_1/2/3`, and then
with alternative features, to see whether the gap narrows.

**The reject-inference limit is stated plainly and not worked around.** This
dataset contains only applicants who were approved. Nothing here can say who was
wrongly refused, because the outcome for a refused applicant does not exist.
Every claim in this phase is bounded by that.

**Gate:** the finding is accepted, including if the finding is that there is no
gap.

## Phase 7: business translation

Expected loss as PD x LGD x EAD, with `AMT_CREDIT` as the EAD proxy and 45% LGD,
the Basel foundation-IRB value for senior unsecured exposures. Both are labelled
as assumptions in every table where they appear, and sensitivity is shown at 35%
and 60%.

An approval-cutoff analysis follows: losses avoided against good borrowers
turned away, which is the trade-off a lender actually makes.

**Gate:** the assumptions are visible wherever the money figures are.

## Phase 8: honest limits, tied to the portfolio theme

A borrower-level model sees borrowers. It does not see the institution.

In the Bank of Ghana's stated reasons for the 2019 savings and loans
revocations, the dominant causes were institution-level: related-party lending
in 17 of 23, misreporting alongside it in 14. No borrower credit score observes
either. This phase states what this model would and would not have caught, and
links `ghana-banking-collapse`.

**Gate:** the limits are as prominent as the results.

## Phase 9: dashboard

A static HTML dashboard on GitHub Pages, in the style of
`microfinance-fraud-detection`. Nothing to install, readable by a risk manager
who does not write code.

**Gate:** a non-technical reader can follow it.

## Phase 10: README

The finding in one line, then the numbers, the method, the limits, and how to
reproduce from a clean clone.

**Gate:** the voice matches the sibling repositories.

## Phase 11: verification, before anything is published

Clean clone, full re-run, every number in the README and the dashboard
re-derived from the code. Mismatches listed. Fixed before the push.

**Gate:** zero unexplained mismatches.

**Met.** [docs/PHASE11.md](docs/PHASE11.md) reports what the rebuild found: four
defects in three entries of the ledger, and every stored figure reproducing
exactly from a clean clone once they were fixed.
