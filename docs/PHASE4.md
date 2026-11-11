# Phase 4 — The challenger, LightGBM

> **Figures superseded, 11 November 2026.** `src/prepare.py` had no `ORDER BY`,
> so the loader's row order varied between runs and the train/test split moved
> with it despite the fixed seed. The order is now pinned and the pipeline has
> been rebuilt, which changed every measured figure in this document. The
> authoritative values are the ones in `reports/`; run `python src/reconcile.py`
> for the list of figures in this file that have not yet been restated from
> them. The defect, and why a fixed seed was not enough, is entry 1 of
> [docs/verification.md](verification.md).

**State: fitted and compared.**

```
python src/challenger.py
```

---

## What was held equal, and what was not

**Equal:** the split, the seed, the held-out test set, and the metrics.

**Deliberately unequal:** the challenger sees raw values rather than bands, and
is given all 121 columns rather than the 21 the scorecard kept.

That is not a handicap imposed on the scorecard. It is how each method is
actually used. A scorecard is pruned on purpose so a human can read it; boosting
is handed everything because it selects for itself. Matching the feature sets
would compare neither method as anyone would deploy it.

Early stopping used a slice carved out of **train**, never the test set.

## The comparison

| | features | train AUC | test AUC | test Gini | test KS |
|---|---|---|---|---|---|
| scorecard | 21 | 0.7422 | 0.7435 | 0.4870 | 0.3604 |
| **challenger** | 121 | 0.8262 | **0.7579** | 0.5159 | 0.3833 |
| gap | | | **+0.0145** | +0.0289 | +0.0229 |

**The challenger wins by 0.0145 of AUC.** That is a real margin, not noise, on
61,503 held-out rows.

## What the margin costs

**Overfitting.** This is the part the AUC column hides:

| | train | test | gap |
|---|---|---|---|
| scorecard | 0.7422 | 0.7435 | **-0.0013** |
| challenger | 0.8262 | 0.7579 | **+0.0683** |

The scorecard scores marginally *better* on data it has never seen. The
challenger loses 0.068 between train and test, which is normal for boosting and
is the reason early stopping exists, but it means the challenger's apparent
strength on familiar data is substantially illusory.

**Explainability.** The scorecard gives an applicant a score that is the sum of
the bands they landed in, every weight negative, every band readable as a table.
The challenger gives 377 boosting rounds. You can compute importances and
Shapley values for it, but you cannot hand a declined applicant a one-page
explanation, and in most regulated lending you have to.

**The trade is 0.0145 of AUC against being able to explain a decision.** For a
credit committee that is usually not a close call. For a portfolio screen where
nobody is declined on the model alone, it might be.

## What the challenger leans on, and why it matters here

| feature | share of total gain |
|---|---|
| `EXT_SOURCE_3` | 19.49% |
| `EXT_SOURCE_2` | 17.57% |
| `ORGANIZATION_TYPE` | 8.94% |
| `EXT_SOURCE_1` | 6.73% |
| `DAYS_EMPLOYED` | 3.57% |
| `AMT_CREDIT` | 3.17% |

**The three external scores supply 43.8% of the challenger's total gain.**

Put that beside Phase 2. `EXT_SOURCE_3` alone is 19.5% of the model's power and
is missing for 96.9% of thin-file applicants. `EXT_SOURCE_1`, another 6.7%, is
missing for 60.8% of them and 55.6% of everybody.

So the better model is the more dependent one. It earns its extra 0.0145
substantially from inputs that the cohort this project is about does not have.

**This hypothesis was tested in Phase 6 and it was wrong.**

It predicted the challenger's advantage would shrink or vanish on thin-file
applicants. It grew: the challenger beats the scorecard by +0.0197 of AUC on
thin-file applicants against +0.0140 on thick-file ones.

Leaning on the external scores evidently does not mean depending on them. The
challenger finds signal in the remaining 121 columns that the banded linear
model does not, and finds relatively more of it where the external scores are
absent. See [PHASE6.md](PHASE6.md).

The dependence figure of 43.8% is still correct, and so is the observation that
`EXT_SOURCE_3` supplies 19.5% of the model's power while being missing for 96.9%
of thin-file applicants. What was wrong was the inference drawn from it.

---

**Next:** Phase 5, evaluation the way a credit risk team does it. Calibration by
score band, the population stability index between `application_train` and the
unlabelled `application_test`, and a written statement of why true out-of-time
validation is impossible on this dataset.
