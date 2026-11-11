# Phase 6 — The inclusion test

> **Figures superseded, 11 November 2026.** `src/prepare.py` had no `ORDER BY`,
> so the loader's row order varied between runs and the train/test split moved
> with it despite the fixed seed. The order is now pinned and the pipeline has
> been rebuilt, which changed every measured figure in this document. The
> authoritative values are the ones in `reports/`; run `python src/reconcile.py`
> for the list of figures in this file that have not yet been restated from
> them. The defect, and why a fixed seed was not enough, is entry 1 of
> [docs/verification.md](verification.md).

**State: complete. All three sub-tests run.**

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
| thin file | **+0.0197** |
| thick file | +0.0140 |

> **Corrected 11 November 2026.** <!-- reconcile-allow: this note quotes the superseded pair and the superseded contrast, which is the whole point of it -->
> This pair read +0.0198 and +0.0139, which is
> what you get by rounding each AUC to four places and then subtracting. The
> difference itself rounds to +0.0197 and +0.0140. Found by `src/reconcile.py`,
> which could not match either published figure to anything the code had
> written. The conclusion is unchanged and the contrast is slightly narrower
> than was published: **0.0058**, against the 0.0059 the rounded pair implied.
>
> The first version of this note said 0.0057, by subtracting the two corrected
> four-decimal figures. That is the same mistake again, one level up. The
> contrast is the difference of the two full-precision advantages,
> 0.0057756, which rounds to 0.0058. All three figures are now stored under
> `challenger_advantage_over_scorecard` in `reports/inclusion_metrics.json`, so
> none of them can be arrived at by subtracting something already rounded.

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

## Third sub-test: alternative features lift everyone, and close nothing

The question was whether features that do **not** require a credit bureau file
can narrow the gap. Seventeen were built, in two families:

- **Affordability ratios** from the application form alone: credit to income,
  annuity to income, implied term, goods to credit, income per household member,
  employment as a share of life, document count.
- **In-house behaviour** from `previous_application`: how often this applicant
  applied here before, how often they were approved or refused, how much they
  asked for against how much they got, term, and recency.

The premise checked out. **94.4% of thin-file applicants have prior history with
this lender, against 94.7% of thick-file ones.** Coverage is near identical, and
`sql/06_in_house_history.sql` is the evidence. Compare `EXT_SOURCE_3`, available
for 3.1% of them.

One intended feature was removed. `AMT_REQ_CREDIT_BUREAU_*` was going to supply
an enquiry count, on my reasoning that making an enquiry does not require the
subject to have a credit record. **That was wrong.** The field is bureau-derived
and present for 5.7% of thin-file applicants against 100% of thick-file ones,
almost exactly the `EXT_SOURCE_3` pattern. It is another bureau signal under a
different name, so including it would have contaminated the test. It is computed
and excluded, and `reports/mitigation_coverage.csv` shows why.

### The result

| primary definition | thin AUC | thick AUC | gap | 95% CI | good thin refused |
|---|---|---|---|---|---|
| scorecard | 0.7028 | 0.7487 | +0.0458 | [+0.0266, +0.0659] | 11.0% (1.46x) |
| **+ alternative features** | **0.7138** | **0.7602** | **+0.0463** | [+0.0271, +0.0660] | **10.8% (1.44x)** |

**The features work. The gap does not move.**

Thin-file AUC rises by 0.0110 and thick-file AUC by 0.0115. Both cohorts gain,
by almost exactly the same amount, so the difference between them is unchanged
at +0.046 and still statistically real. The false positive ratio goes from 1.46
to 1.44, which is noise.

The secondary definition agrees: the gap moves from +0.0080 to +0.0119, both
intervals spanning zero.

### What did improve

**Calibration for thin-file applicants roughly halved**, from a 0.56pp mean band
gap to 0.30pp, which is now level with thick-file applicants at 0.31pp. So the
probabilities became more honest for this cohort even though the ranking did not
improve relative to anyone else. For Phase 7, where expected loss is computed
from these probabilities, that is a real gain.

### Reading it honestly

Three remedies have now been tested and none closes the gap:

| | effect on the gap | effect on thin-file harm |
|---|---|---|
| withhold the external scores | closes it | **worse**: refusals 11.0% → 13.3% |
| add alternative features | no change | marginally better: 11.0% → 10.8% |
| use gradient boosting | no change | **worse**: refusals 11.0% → 11.4% |

The first closes the gap by damaging everyone else. The second lifts everyone
equally. The third is the most accurate model and refuses the most good
thin-file borrowers.

**The honest conclusion is that the disadvantage is not an artefact of feature
choice.** It is not that the right columns were missing and could be supplied.
Applicants with no credit file are genuinely harder to assess with the
information a lender holds, and three reasonable attempts to fix that did not.

That is a negative result, and it is the most useful thing this phase produced.
A reader can now be told what does not work, with the numbers, rather than being
left to assume nobody tried.

---

**Next:** Phase 7, expected loss and the approval-cutoff analysis.
