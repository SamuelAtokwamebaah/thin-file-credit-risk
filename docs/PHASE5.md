# Phase 5 — Evaluation, the way a credit risk team does it

> **Figures superseded, 11 November 2026.** `src/prepare.py` had no `ORDER BY`,
> so the loader's row order varied between runs and the train/test split moved
> with it despite the fixed seed. The order is now pinned and the pipeline has
> been rebuilt, which changed every measured figure in this document. The
> authoritative values are the ones in `reports/`; run `python src/reconcile.py`
> for the list of figures in this file that have not yet been restated from
> them. The defect, and why a fixed seed was not enough, is entry 1 of
> [docs/verification.md](verification.md).

**State: complete.**

```
python src/evaluate.py
```

---

## Why accuracy appears nowhere

8.07% of these borrowers defaulted. So a model that predicts "nobody defaults"
for every single applicant is **91.93% accurate**, and it is worthless: it would
approve every application ever made.

Accuracy rewards guessing the common answer, and in credit the common answer is
always "this one repays". Every metric below was chosen because it cannot be
gamed that way. This is not pedantry; it is the single most common way a credit
model is oversold to someone who does not model for a living.

## Discrimination and calibration, on the held-out test set

| | AUC | Gini | KS | Brier | worst band gap |
|---|---|---|---|---|---|
| scorecard | 0.7435 | 0.4870 | 0.3604 | 0.06869 | 1.05pp |
| **challenger** | **0.7579** | **0.5159** | **0.3833** | **0.06771** | **0.76pp** |

**Discrimination** is ranking. AUC is the chance a randomly chosen defaulter
scores riskier than a randomly chosen non-defaulter. Gini is `2 x AUC - 1`, the
same fact on a scale where 0 is useless. KS is the widest gap between the two
cumulative distributions.

**Calibration** is level, and it is a different question. A model can rank
perfectly and still be wrong about the numbers. Phase 7 computes expected loss
as PD times LGD times EAD, so a PD that is right in order but wrong in level
produces a loss figure that is simply wrong.

**The challenger wins on both.** It discriminates better and it is also better
calibrated, on Brier score and on worst-band gap. There is no trade here: the
only thing the scorecard buys is explainability.

## Calibration by score band, scorecard

| band | applicants | predicted | actual | gap |
|---|---|---|---|---|
| 1 (safest) | 6,151 | 1.32% | 1.67% | +0.36pp |
| 2 | 6,150 | 2.27% | 2.26% | -0.01pp |
| 3 | 6,150 | 3.13% | 3.02% | -0.11pp |
| 4 | 6,150 | 4.06% | 4.00% | -0.06pp |
| 5 | 6,151 | 5.16% | 4.83% | -0.33pp |
| 6 | 6,150 | 6.49% | 6.20% | -0.30pp |
| 7 | 6,150 | 8.26% | 7.85% | -0.41pp |
| 8 | 6,150 | 10.70% | 10.42% | -0.28pp |
| 9 | 6,150 | 14.55% | 14.21% | -0.33pp |
| 10 (riskiest) | 6,151 | 25.20% | 26.26% | +1.05pp |

![Calibration](../reports/figures/calibration.png)

**This is good calibration.** Of the 6,150 applicants the model put in band 8 at
10.70%, 10.42% actually defaulted. Nothing is off by more than about a
percentage point anywhere in the range.

There is a mild pattern worth naming rather than ignoring. Bands 2 through 9 all
**over**-predict very slightly, while bands 1 and 10 **under**-predict. That is a
gently S-shaped curve, meaning the model is marginally under-dispersed: it does
not push its extremes quite far enough. In the riskiest band it says 25.20% when
the truth is 26.26%, so it is **understating** risk where the money is.

At about one percentage point it is not worth correcting, but it should be
carried into Phase 7, where expected loss in the top band is the figure that
matters most and will be understated by roughly 4% in relative terms.

## Stability, and why this number proves very little

| | train vs hold-out | train vs `application_test` |
|---|---|---|
| scorecard | 0.0004 | 0.0007 |
| challenger | 0.0003 | 0.0016 |

The population stability index compares the score distribution a model was built
on against one it meets later. It needs no labels, which is why it is the
standard monitoring metric: you can run it the day new applicants arrive, long
before anyone finds out who repaid. Conventionally, below 0.10 is stable, 0.10
to 0.25 is worth investigating, above 0.25 is a material shift.

Every figure here is essentially zero. **That is not evidence the model is
stable, and it should not be reported as if it were.**

`application_train` and `application_test` were split at random from the same
population at the same moment. A PSI near zero between them is the expected
result and confirms only that the scoring pipeline treats the two files
identically. It confirms the plumbing. It says nothing whatsoever about whether
this model would survive a year of changing applicants.

Reporting a near-zero PSI as a stability finding would be the quiet kind of
overstatement this project exists to avoid.

## What cannot be done here

**True out-of-time validation is impossible on this dataset.**

That is verified, not assumed. The only time-like columns are
`WEEKDAY_APPR_PROCESS_START`, which is a day name, and
`HOUR_APPR_PROCESS_START`, which is an hour. Neither orders applications in
time. There is no calendar date anywhere in the 122 columns.

So the hold-out here is **random, not temporal**. It answers "does this
generalise to other applicants from the same population", which is a real
question. It does not answer "does this still work next year", which is the
question a credit risk team cares about most, and no amount of work on this
dataset can make it answer that.

---

**Next:** Phase 6, the inclusion test. Both models measured separately within
each cohort, on discrimination, calibration and the false positive rate at a
fixed cutoff. This is the phase the project exists for, and the one that can
return a null result.
