# Phase 6: The inclusion test

> **Restated 22 November 2026.** `src/prepare.py` had no `ORDER BY`, so the
> loader's row order varied between runs and the train/test split moved with it
> despite the fixed seed. The order is now pinned, the pipeline has been rebuilt,
> and every figure in this document has been regenerated from `reports/` by
> `python src/figures.py`, which exists so that no table here is ever typed by
> hand again. The defect, and why a fixed seed was not enough, is entry 1 of
> [docs/verification.md](verification.md); what it changed beyond the figures is
> entry 15.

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

**At the same cutoff, the model refuses 40% more good thin-file borrowers than
good thick-file ones.**

| scorecard, primary definition | thin file | thick file |
|---|---|---|
| applicants | 8,776 | 52,727 |
| actual default rate | 10.14% | 7.73% |
| **good borrowers refused** | **10.7%** | **7.6%** |
| bad borrowers caught | 34.3% | 31.5% |

<!-- reconcile-allow-begin: a retraction has to quote the figures it withdraws, and the detection rates named here are the superseded pair -->
> **This headline was rewritten on 22 November 2026, and the change is not
> cosmetic.** It previously read "while catching exactly the same share of
> bad ones", on detection rates of 32.7% and 32.5%. On the pinned row order
> those rates are 34.3% and 31.5%, which are not the same number, so the
> sharpest version of this finding does not survive. The argument that replaces
> it is below and it is weaker but sound. Recorded as entry 15 of
> [docs/verification.md](verification.md).
<!-- reconcile-allow-end -->

Read the table as a single operating point rather than as two. Thin-file
applicants are refused more often **and** caught more often, which is what
happens when a cohort's scores sit further up the risk scale: a fixed cutoff
simply bites harder. Some of that is deserved, because the thin-file default
rate really is higher, 10.14% against 7.73%.

So the harm cannot be read off the refusal rate alone, and this document no
longer tries to. It rests on the next section instead. **Within** the thin-file
cohort the model ranks applicants measurably worse than it does within the
thick-file cohort, and that gap is statistically real. A model that both refuses
a group more often and sorts that group less well is refusing the wrong members
of it, and the refusal disparity of 1.40x is how that failure reaches an
applicant.

## Discrimination, and where it does and does not hold

|  | thin AUC | thick AUC | gap | 95% CI | verdict |
|---|---|---|---|---|---|
| **Primary: zero bureau records** |  |  |  |  |  |
| scorecard | 0.7112 | 0.7484 | +0.0371 | [+0.0181, +0.0574] | **real** |
| challenger | 0.7311 | 0.7625 | +0.0313 | [+0.0139, +0.0516] | **real** |
| **Secondary: 2 or fewer records** |  |  |  |  |  |
| scorecard | 0.7259 | 0.7540 | +0.0281 | [+0.0134, +0.0432] | **real** |
| challenger | 0.7476 | 0.7648 | +0.0172 | [+0.0034, +0.0318] | **real** |

**The discrimination gap is real under both definitions, and it widens as the
file thins.** This is the second finding the pinned row order changed, and in
this instance it changed in the project's favour.

<!-- reconcile-allow-begin: the gap quoted here is the superseded value from the unpinned split, which is what this paragraph exists to retract -->
On the earlier unpinned split the secondary gap was +0.0080 with an interval
spanning zero, and this section concluded that the harm was confined to
applicants with literally no bureau file: "the line is sharp".
<!-- reconcile-allow-end -->
It is not sharp.
On the pinned order the secondary gap is +0.0281 for the scorecard and +0.0172
for the challenger, and both intervals exclude zero.

The shape of the finding is therefore a gradient and not a cliff. The scorecard's
gap runs +0.0371 at zero bureau records and +0.0281 at two or fewer, so the
disadvantage is largest where the file is emptiest and does not disappear when
the definition is widened. That is a broader claim than the one this phase used
to make, and it covers more applicants: the secondary cohort is 23,100 of the
test book against 8,776 under the primary definition.

It also removes a convenient line of defence. A lender told the harm applies
only to applicants with exactly zero records could treat it as a small edge
case. The gradient says there is no threshold at which the problem begins.

**The refusal disparity holds under both definitions too**, and it is the half
an applicant actually experiences:

|  | primary | secondary |
|---|---|---|
| scorecard | 1.40x | 1.26x |
| scorecard, no external scores | 1.67x | 1.87x |
| scorecard + alternative features | 1.40x | 1.22x |
| challenger | 1.55x | 1.27x |

Every model refuses good thin-file borrowers more often than good thick-file
ones, under both definitions, and the one model that was supposed to help most
is the worst of the four.

## Removing the external scores makes it worse, not better

The obvious remedy is to stop using the inputs thin-file applicants do not have.
It was tested, by refitting the scorecard identically except for withholding
`EXT_SOURCE_1/2/3`.

| scorecard, primary definition | with external scores | without |
|---|---|---|
| thin AUC | 0.7112 | 0.6824 |
| thick AUC | 0.7484 | 0.6736 |
| AUC gap | +0.0371 **real** | -0.0088 *not demonstrated* |
| **good thin-file borrowers refused** | **10.7%** | **13.3%** |
| good thick-file borrowers refused | 7.6% | 8.0% |
| ratio | 1.40x | **1.67x** |
| thin-file calibration gap | 0.76pp | 1.31pp |

**The gap does not merely close. It inverts, and the harm increases.** The AUC
difference goes to -0.0088, meaning the model now ranks thin-file applicants
marginally *better* than thick-file ones, though the interval spans zero so that
reversal is not demonstrated either way.

On the equality statistic alone this is the best result in the whole phase. It is
also the worst outcome for everybody. Thick-file performance collapses from
0.7484 to 0.6736, thin-file performance falls too, from 0.7112 to 0.6824, and
the thin-file false positive rate goes **up**, from 10.7% to 13.3%. The disparity
ratio gets worse, from 1.40 to 1.67. Thin-file calibration nearly doubles its
error, from 0.76pp to 1.31pp.

This is levelling down, and it is the clearest illustration in this project of
why a fairness metric is not a goal. Every group is judged worse, the equality
statistic improves because the comparison group was damaged, and the applicants
the change was meant to help are refused more often than before. **Removing the
external scores is not a remedy and should not be proposed as one.**

## A prediction from Phase 4 that was wrong

Phase 4 observed that the challenger draws 38.58% of its gain from the three
external scores, and predicted: *"the challenger's advantage should shrink or
vanish on thin-file applicants specifically."*

It did the opposite.

|  | challenger minus scorecard, AUC |
|---|---|
| thin file | **+0.0199** |
| thick file | +0.0141 |
| contrast | 0.0058 |

<!-- reconcile-allow-begin: this note records a superseded pair and two superseded contrasts, which is the only reason it quotes them -->
> **A rounding fault was corrected here on 11 November 2026, and the lesson
> outlived the figures.** The pair above was once published as +0.0198 and
> +0.0139, which is what you get by rounding each AUC to four places and then
> subtracting, rather than rounding the difference. `src/reconcile.py` found it
> because neither figure matched anything the code had written.
>
> The correction then repeated the error one level up: it gave the contrast as
> 0.0057, by subtracting the two corrected four-decimal figures instead of
> differencing the full-precision values. All three quantities are now stored
> under `challenger_advantage_over_scorecard` in
> `reports/inclusion_metrics.json` and read from there, so none of them can be
> arrived at by subtracting something already rounded. The figures in the table
> are the pinned-order values and the conclusion they support is the same one.
<!-- reconcile-allow-end -->

The challenger's edge is **larger** on thin-file applicants, not smaller, by
0.0058 of AUC. Gradient boosting evidently finds signal in the columns beyond
the three external scores that the banded linear model does not, and it finds
relatively more of it where those scores are absent. The same holds under the
secondary definition, where the edge is +0.0216 on thin-file applicants against
+0.0108 on thick-file ones, so the refutation is not an artefact of the cohort
cut.

`docs/PHASE4.md` has been corrected. The paragraph said it would be rewritten if
the advantage held up, and it did.

## Calibration

Worse for thin-file applicants under both models, and by more than an earlier
draft of this document reported. The scorecard's mean absolute band gap is
0.76pp for thin-file applicants against 0.17pp for thick-file ones, and the
challenger's is 0.53pp against 0.27pp.

In absolute terms all four are inside the tolerance Phase 5 established, so no
probability here is wrong enough to misprice a loan on its own. In relative
terms the scorecard is four times less well calibrated on the cohort it already
refuses more often, which matters for Phase 7: expected loss is computed from
these probabilities, and the cohort whose probabilities are least reliable is
the one whose treatment is in question. The headline harm is still in the
refusals rather than in the probabilities, but the probabilities are no longer
a clean bill of health.

[Phase 7](PHASE7.md) priced it. The thin-file book is under-priced by 8.32%
against the thick-file book's 5.74%, so the gap does reach the money, and about
a quarter of the thin-file shortfall is this calibration error rather than the
exposure effect that dominates elsewhere. The ratio it produces is 1.45x, not
the 4.38x these percentage points on their own imply.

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

The premise checked out, and it is the one figure in this phase the row order
could not move, because it is counted over the whole book rather than over a
split:

| cohort | applicants | with in-house history | `EXT_SOURCE_3` present |
|---|---|---|---|
| thick file | 263,491 | 94.7% | 93.1% |
| thin file (no bureau) | 44,020 | 94.4% | 3.1% |

**Coverage is near identical where the bureau's is not**, and
`sql/06_in_house_history.sql` is the evidence. `EXT_SOURCE_3` reaches 3.1% of
thin-file applicants. In-house history reaches 94.4% of them.

One intended feature was removed. `AMT_REQ_CREDIT_BUREAU_*` was going to supply
an enquiry count, on my reasoning that making an enquiry does not require the
subject to have a credit record. **That was wrong.** The field is bureau-derived
and present for 5.7% of thin-file applicants against 100% of thick-file ones,
almost exactly the `EXT_SOURCE_3` pattern. It is another bureau signal under a
different name, so including it would have contaminated the test. It is computed
and excluded, and `reports/mitigation_coverage.csv` shows why.

### The result

| scorecard, primary definition | baseline | + alternative features |
|---|---|---|
| thin AUC | 0.7112 | 0.7253 |
| thick AUC | 0.7484 | 0.7598 |
| AUC gap | +0.0371 **real** | +0.0345 **real** |
| **good thin-file borrowers refused** | **10.7%** | **10.5%** |
| good thick-file borrowers refused | 7.6% | 7.5% |
| ratio | 1.40x | **1.40x** |
| thin-file calibration gap | 0.76pp | 0.77pp |

**The features work. The gap barely moves.**

Thin-file AUC rises by 0.0140 and thick-file AUC by 0.0114, so the thin-file
cohort gains slightly *more* than the thick-file one for once. The gap narrows
from +0.0371 to +0.0345, a movement of 0.0026 against an interval 0.040 wide,
and it still excludes zero. The refusal ratio is 1.40x before and 1.40x after.

The secondary definition agrees: the gap moves from +0.0281 to +0.0267, and both
remain real.

So the direction is faintly encouraging and the magnitude is not. Closing a gap
of 0.0371 at 0.0026 per remedy of this kind would take fourteen more of them.

### What did improve

**Both cohorts are treated better at the same cutoff.** Thin-file applicants go
from 10.7% of good borrowers refused to 10.5%, and from 34.3% of bad ones caught
to 35.6%; thick-file applicants go from 7.6% to 7.5% and from 31.5% to 32.7%.
Fewer good borrowers refused and more bad ones caught, in both cohorts at once,
is an unambiguous gain and the reason these features are worth keeping
irrespective of the disparity question.

<!-- reconcile-allow-begin: the band gaps quoted here are the superseded pair this retraction withdraws -->
> **This subsection formerly claimed a calibration gain and that claim was
> wrong.** It reported thin-file calibration as roughly halving, from a 0.56pp
> mean band gap to 0.30pp. On the pinned row order the alternative features move
> thin-file calibration from 0.76pp to 0.77pp, which is to say they do not
> improve it at all. The sentence that followed, that Phase 7's expected-loss
> figures would benefit, does not hold and has been removed. Entry 15 of
> [docs/verification.md](verification.md) records it.
<!-- reconcile-allow-end -->

### Reading it honestly

Three remedies have now been tested and none closes the gap:

|  | gap | effect on the gap | good thin-file refused |
|---|---|---|---|
| withhold the external scores | -0.0088 *not demonstrated* | -0.0459 | 10.7% to 13.3%, **worse** |
| add alternative features | +0.0345 **real** | -0.0026 | 10.7% to 10.5%, better |
| use gradient boosting | +0.0313 **real** | -0.0058 | 10.7% to 11.3%, **worse** |

The first closes the gap, and inverts it, by damaging everyone else. The second
lifts both cohorts and narrows the gap by an amount inside the noise. The third
is the most accurate model available and refuses the most good thin-file
borrowers of any of them.

**The honest conclusion is that the disadvantage is not an artefact of feature
choice.** It is not that the right columns were missing and could be supplied.
Applicants with little or no credit file are genuinely harder to assess with the
information a lender holds, and three reasonable attempts to fix that did not.

"Little or no" rather than "no", because the pinned row order showed the gap
surviving the wider cohort definition. The disadvantage is a gradient in how
much history a lender can see, and these three remedies do not change its
slope.

That is a negative result, and it is the most useful thing this phase produced.
A reader can now be told what does not work, with the numbers, rather than being
left to assume nobody tried.

---

**Next:** Phase 7, expected loss and the approval-cutoff analysis.
