# Phase 6 — The inclusion test

**State: two of three sub-tests complete. The third is a scope decision for you,
at the bottom.**

```
python src/inclusion.py
```

Policy cutoff: one threshold set on the whole test book, declining the riskiest
10%, applied to both cohorts. That is how a lender operates, a single policy
line rather than a different bar per group. Every difference carries a bootstrap
95% interval over 1,000 resamples, and where that interval spans zero the
finding is reported as not demonstrated.

---

## The headline

**At the same cutoff, the model declines 46% more good thin-file borrowers than
good thick-file ones, while catching exactly the same share of bad ones.**

| scorecard, primary definition | thin file | thick file |
|---|---|---|
| applicants | 8,923 | 52,580 |
| actual default rate | 9.81% | 7.78% |
| **good borrowers refused** | **11.0%** | **7.5%** |
| bad borrowers caught | 32.7% | 32.5% |

The bad-borrower detection rates are 32.7% and 32.5%, which is the same number.
The model is not finding more risk among thin-file applicants. It is refusing
more of the people who would have repaid.

That is the inclusion harm stated precisely: **same catch rate, more refusals.**

## Discrimination, and where it does and does not hold

| | thin AUC | thick AUC | gap | 95% CI | verdict |
|---|---|---|---|---|---|
| **Primary: zero bureau records** | | | | | |
| scorecard | 0.7028 | 0.7487 | +0.0458 | [+0.0266, +0.0659] | **real** |
| challenger | 0.7226 | 0.7626 | +0.0401 | [+0.0216, +0.0597] | **real** |
| **Secondary: 2 or fewer records** | | | | | |
| scorecard | 0.7370 | 0.7450 | +0.0080 | [-0.0057, +0.0223] | not demonstrated |
| challenger | 0.7533 | 0.7589 | +0.0056 | [-0.0070, +0.0190] | not demonstrated |

**The discrimination gap is real, and it is specific to applicants with literally
zero bureau records.** Widen the definition to include people with one or two
records and it vanishes, with both intervals comfortably spanning zero.

That is exactly what the robustness check was for, and it changes how the
finding may be stated. It is not "the model is worse at people with thin files".
It is "the model is worse at people with **no** file", and the line is sharp.

**The false positive gap is the more robust of the two.** It survives both
definitions: 1.46 times under the primary and 1.32 times under the secondary for
the scorecard. So even where discrimination looks equal, more good borrowers are
still being refused.

## Removing the external scores makes it worse, not better

The obvious remedy is to stop using the inputs thin-file applicants do not have.
It was tested, by refitting the scorecard identically except for withholding
`EXT_SOURCE_1/2/3`.

| scorecard, primary definition | with external scores | without |
|---|---|---|
| thin AUC | 0.7028 | 0.6587 |
| thick AUC | 0.7487 | 0.6775 |
| AUC gap | +0.0458 **real** | +0.0188 *not demonstrated* |
| **good thin-file borrowers refused** | **11.0%** | **13.3%** |
| good thick-file borrowers refused | 7.5% | 7.9% |
| ratio | 1.46x | **1.68x** |

**The gap closes and the harm increases.** The AUC difference stops being
statistically demonstrable, which looks like progress, but only because
thick-file performance collapses from 0.7487 to 0.6775. Meanwhile the thin-file
false positive rate goes **up**, from 11.0% to 13.3%, and the disparity ratio
gets worse, from 1.46 to 1.68.

This is levelling down. Every group is judged worse, the thin-file group most of
all, and the equality statistic improves because the comparison group was
damaged. **Removing the external scores is not a remedy and should not be
proposed as one.**

## A prediction from Phase 4 that was wrong

Phase 4 observed that the challenger draws 43.8% of its gain from the three
external scores, and predicted: *"the challenger's advantage should shrink or
vanish on thin-file applicants specifically."*

It did the opposite.

| | challenger minus scorecard, AUC |
|---|---|
| thin file | **+0.0198** |
| thick file | +0.0139 |

The challenger's edge is **larger** on thin-file applicants, not smaller. Gradient
boosting evidently finds signal in the remaining 121 columns that the banded
linear model does not, and it finds relatively more of it where the external
scores are absent.

`docs/PHASE4.md` has been corrected. The paragraph said it would be rewritten if
the advantage held up, and it did.

## Calibration

Mildly worse for thin-file applicants, and not by enough to matter on its own:
mean absolute band gap 0.56pp against 0.30pp for the scorecard, 0.51pp against
0.20pp for the challenger. Both are well inside the tolerance Phase 5
established. The harm here is in the refusals, not the probabilities.

## The limit that cannot be worked around

**This dataset contains only applicants who were approved.**

The outcome of a refused application does not exist in it and cannot be
recovered. So every number above describes how the model treats thin-file
borrowers *who got through the lender's existing filter*. It cannot say who was
wrongly refused before the model ever saw them, which is the question financial
inclusion most wants answered.

This is the reject-inference problem. There are techniques that attempt to model
around it, and none of them are used here, because all of them require assuming
something about outcomes nobody observed. The honest position is that this
analysis measures a real harm among approved applicants and is silent about the
larger harm among refused ones.

It is also likely that the real disparity is **understated** for that reason: the
thin-file applicants in this data are the ones a human or an earlier model
already judged good enough to approve.

---

## The third sub-test, and a scope decision

The plan had three parts. Two are done: the cohort comparison, and the
with-and-without external scores test. The third was *"test whether alternative
features, such as income stability or application behaviour, narrow the gap"*.

That one has not been run, because it needs features that do not exist in the
data yet and would have to be engineered: ratios such as credit to income and
annuity to income, document-completeness counts, and behavioural signals from
`previous_application` and `installments_payments`, which are two of the five
tables still sitting unused in the zip.

**This is a real piece of work, not a quick addition.** My recommendation is to
do it, because without it the project says "here is a harm" and stops, and with
it the project says "here is a harm, and here is what did and did not reduce
it", which is a considerably better paper and a better interview answer.

The alternative is to close Phase 6 here, state in the README that mitigation
was not tested, and move to Phase 7.

**Next either way:** Phase 7, expected loss and the approval-cutoff analysis.
