# Phase 5: Evaluation, the way a credit risk team does it

> **Restated 22 November 2026.** `src/prepare.py` had no `ORDER BY`, so the
> loader's row order varied between runs and the train/test split moved with it
> despite the fixed seed. The order is now pinned, the pipeline has been rebuilt,
> and every figure in this document has been regenerated from `reports/` by
> `python src/figures.py`, which exists so that no table here is ever typed by
> hand again. The defect, and why a fixed seed was not enough, is entry 1 of
> [docs/verification.md](verification.md); what it changed beyond the figures is
> entry 15.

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

|  | AUC | Gini | KS | Brier | worst band gap | mean band gap |
|---|---|---|---|---|---|---|
| scorecard | 0.7442 | 0.4884 | 0.3670 | 0.06874 | 0.83pp | 0.26pp |
| **challenger** | 0.7590 | 0.5180 | 0.3871 | 0.06770 | 0.71pp | 0.28pp |

**Discrimination** is ranking. AUC is the chance a randomly chosen defaulter
scores riskier than a randomly chosen non-defaulter. Gini is `2 x AUC - 1`, the
same fact on a scale where 0 is useless. KS is the widest gap between the two
cumulative distributions.

**Calibration** is level, and it is a different question. A model can rank
perfectly and still be wrong about the numbers. Phase 7 computes expected loss
as PD times LGD times EAD, so a PD that is right in order but wrong in level
produces a loss figure that is simply wrong. It can also be right in both and
still produce one, which is [Phase 7](PHASE7.md)'s finding and not this
phase's.

**The challenger wins discrimination outright, and calibration only in part.**
It is ahead on AUC, Gini, KS, Brier score and worst-band gap, and marginally
*behind* on the mean absolute band gap, 0.28pp against the scorecard's 0.26pp.
So it is better where calibration is worst and slightly worse on average, which
is not the clean sweep an earlier draft of this document claimed. The honest
summary is that the challenger discriminates better and the two are level on
calibration, and the only thing the scorecard buys is explainability.

## Calibration by score band, scorecard

| band | applicants | predicted | actual | gap |
|---|---|---|---|---|
| 1 (safest) | 6,151 | 1.30% | 1.38% | +0.08pp |
| 2 | 6,150 | 2.27% | 2.39% | +0.12pp |
| 3 | 6,150 | 3.12% | 3.01% | -0.11pp |
| 4 | 6,150 | 4.02% | 3.97% | -0.05pp |
| 5 | 6,151 | 5.10% | 4.73% | -0.36pp |
| 6 | 6,150 | 6.41% | 6.15% | -0.26pp |
| 7 | 6,150 | 8.15% | 8.60% | +0.45pp |
| 8 | 6,150 | 10.58% | 10.36% | -0.22pp |
| 9 | 6,150 | 14.43% | 14.29% | -0.14pp |
| 10 (riskiest) | 6,151 | 25.02% | 25.85% | +0.83pp |

![Calibration](../reports/figures/calibration.png)

**This is good calibration.** Of the 6,150 applicants the model put in band 8 at
10.58%, 10.36% actually defaulted. Nothing is off by more than 0.83 of a
percentage point anywhere in the range, and the mean absolute gap across the ten
bands is 0.26pp.

The errors do not form a tidy shape, and an earlier draft of this document
claimed one that the pinned row order does not support. Bands 3 to 6 and 8 to 9
**over**-predict; bands 1, 2, 7 and 10 **under**-predict. That alternation is
consistent with noise at this sample size rather than with a systematic bias,
and it should be described as noise.

One feature of it is not noise and does matter. **The riskiest band is the one
that under-predicts most**, saying 25.02% where the truth is 25.85%. That is the
largest error in the table and it falls exactly where the money is. In relative
terms the top band understates risk by about 3%.

An earlier version of this paragraph went on to predict that expected loss in
Phase 7 would therefore be low by roughly that much in the band that dominates
the total. [Phase 7](PHASE7.md) computed it: band 10's realised loss exceeds its
expected loss by 8.2%, not 3%, and across the whole book the rate error visible
in this table accounts for 5.1% of the money error against 89.3% for a
mechanism no calibration table can express. The prediction was wrong, and it was
wrong because a gap measured in percentage points is not a gap measured in
money.

## Stability, and why this number proves very little

|  | PSI vs test | PSI vs `application_test` |
|---|---|---|
| scorecard | 0.00024 | 0.00049 |
| challenger | 0.00044 | 0.00135 |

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
