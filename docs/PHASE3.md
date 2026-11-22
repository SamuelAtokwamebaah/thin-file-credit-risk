# Phase 3: The champion model, an explainable scorecard

> **Restated 22 November 2026.** `src/prepare.py` had no `ORDER BY`, so the
> loader's row order varied between runs and the train/test split moved with it
> despite the fixed seed. The order is now pinned, the pipeline has been rebuilt,
> and every figure in this document has been regenerated from `reports/` by
> `python src/figures.py`, which exists so that no table here is ever typed by
> hand again. The defect, and why a fixed seed was not enough, is entry 1 of
> [docs/verification.md](verification.md); what it changed beyond the figures is
> entry 15.

**State: fitted and measured. One known defect, described below, is yours to
decide about.**

```
python src/prepare.py      # treatments, cohort flags, the split
python src/scorecard.py    # binning, IV, selection, fit
```

---

## The two ideas, in plain language

**Weight of evidence.** Take a variable, chop it into bands, and for each band
ask what share of all the good borrowers landed there and what share of all the
bad ones did. Weight of evidence is the log of one divided by the other. A band
holding 10% of the goods and 5% of the bads scores ln(2) = +0.69 and is safer
than average. Equal shares score 0 and tell you nothing.

Here "good" means `TARGET = 0`, the borrower who repaid, so **positive means
safer**. Some textbooks use the opposite sign.

Three consequences, and they are why banks still do this:

- The model stops seeing "income = 4,200" and starts seeing "the band where
  goods outnumber bads two to one". An income of 117,000,000 simply lands in the
  top band instead of dragging the fit.
- **Missing is a band.** Not imputed, not dropped. Given what Phase 2 found
  about `EXT_SOURCE_3`, that property is the reason this method was chosen.
- You can read the result. A score is the sum of the bands an applicant landed
  in, so you can say exactly which bands moved them.

**Information value** is one number per variable saying how strongly its bands
separate good from bad: the sum over bands of (share of goods minus share of
bads) times weight of evidence. It decides what to keep. The conventional
reading is below 0.02 useless, to 0.1 weak, to 0.3 medium, to 0.5 strong, and
**above 0.5 suspicious** rather than excellent, because a single variable that
separates almost perfectly usually means something leaked.

## `EXT_SOURCE_3`, binned, as a worked example

| band | rows | % | default rate | WoE | IV |
|---|---|---|---|---|---|
| (missing) | 48,805 | 19.8% | 9.28% | -0.152 | 0.005 |
| b0 (lowest) | 19,723 | 8.0% | 19.92% | -1.041 | 0.133 |
| b1 | 19,757 | 8.0% | 12.77% | -0.511 | 0.026 |
| b2 | 20,001 | 8.1% | 9.78% | -0.210 | 0.004 |
| b3 | 19,842 | 8.1% | 7.94% | +0.018 | 0.000 |
| b4 | 19,513 | 7.9% | 6.18% | +0.287 | 0.006 |
| b5 | 19,506 | 7.9% | 5.34% | +0.442 | 0.013 |
| b6 | 20,444 | 8.3% | 4.84% | +0.545 | 0.020 |
| b7 | 19,808 | 8.1% | 4.10% | +0.720 | 0.031 |
| b8 | 18,902 | 7.7% | 3.48% | +0.891 | 0.042 |
| b9 (highest) | 19,707 | 8.0% | 3.26% | +0.958 | 0.050 |

**IV 0.330, "strong", and perfectly monotonic from b0 to b9.** Default risk
falls steadily as the score rises, from 19.92% in the lowest band to 3.26% in
the highest, which is what a well-behaved variable looks like and is a check on
the method as much as on the variable.

Note where the missing band sits: 9.28%, worse than the 8.07% book average, and
between b2 and b3 rather than at either end. Missingness is not noise here. It
carries risk information of its own, and imputing it would have destroyed
that.

## Information value across all 121 columns

|  | IV | strength |
|---|---|---|
| `EXT_SOURCE_3` | 0.3296 | strong |
| `EXT_SOURCE_2` | 0.3030 | strong |
| `EXT_SOURCE_1` | 0.1293 | medium |
| `DAYS_EMPLOYED` | 0.1115 | medium |
| `AMT_GOODS_PRICE` | 0.0913 | weak |
| `DAYS_BIRTH` | 0.0867 | weak |
| `OCCUPATION_TYPE` | 0.0823 | weak |

Full ranking in [reports/information_value.csv](../reports/information_value.csv).

**The three external scores are the top three**, and the first two by a wide
margin: `EXT_SOURCE_3` and `EXT_SOURCE_2` score three times what the strongest
application-form variable manages. `EXT_SOURCE_1` ranks third on a much smaller
IV only because it is missing for 56% of everybody, which holds its contribution
down. That confirms Phase 2's reason for caring: the model's strongest inputs
are exactly the ones unavailable to thin-file applicants.

**Nothing scored above 0.5**, so no leakage was flagged.

Selection: 53 of 121 variables cleared IV 0.02. Of those, 27 were dropped for
correlating above 0.80 with a stronger variable, since two variables that move
together are one variable counted twice and make the weights unreadable. **26
features went to the fit.**

## How it performs

|  | AUC | Gini | KS |
|---|---|---|---|
| train | 0.7422 | 0.4843 | 0.3597 |
| **test** | **0.7442** | **0.4884** | **0.3670** |

Test scores marginally *above* train on all three measures, so there is no
overfitting to speak of. That is what 20 banded features and a regularised fit
should look like.

For context, the competition's winning scores were around 0.80, using all seven
tables and large ensembles. This uses one table and a model you can read.

That comparison was carried from memory for a month, with this paragraph saying
so in bold. **It was checked against the public leaderboard on 11 November 2026
and it holds**: second place scored 0.80561 on the private leaderboard and a
solution ranked 17th of 7,198 scored 0.80265. It is now sourced rather than
remembered, and entry 14 of [verification.md](verification.md) records both the
check and the reason the declaration mattered more than the result.

## The defect: six sign flips

Six of the 26 fitted weights point the wrong way:

| feature | coefficient |
|---|---|
| `FLAG_NOT_EMPLOYED` | +0.6826 |
| `DAYS_BIRTH` | +0.1999 |
| `REG_CITY_NOT_WORK_CITY` | +0.1364 |
| `AMT_CREDIT` | +0.1253 |
| `NAME_INCOME_TYPE` | +0.0409 |
| `REGION_POPULATION_RELATIVE` | +0.0004 |

Weight of evidence is built so that higher means safer, so every coefficient in
a model predicting default should be negative. A positive one means the model is
using that variable in the opposite direction to its own univariate
relationship, which happens when variables share information the correlation
filter did not catch.

**This matters because it breaks the thing the scorecard is for.** You cannot
tell a credit committee that older applicants are safer, point at the bands
showing exactly that, and then show them a model that scores age the other way.

The standard remedy is to drop the flipped variable, refit, and repeat until all
weights are negative. It usually costs very little discrimination, because a
flipped variable is by definition one whose information another variable already
carries.

`FLAG_NOT_EMPLOYED` at +0.68 is the serious one. The other five are small
enough to be noise, and `REGION_POPULATION_RELATIVE` at +0.0004 is barely
distinguishable from zero: it is dropped because the rule is "every weight
negative", not because that weight means anything.

**One of those five was not noise, and it took until Phase 7 to see it.**
`AMT_CREDIT` at +0.1253 is small as a coefficient and small in AUC. In money it
is not: [Phase 7](PHASE7.md) finds this book under-priced by 6.2%, and
`AMT_CREDIT` is the only one of these six that measures exposure, and Phase 7
measures what it was carrying: within a single score band, default rates run
7.09%, 7.51% and 9.62% across terciles of `AMT_CREDIT / AMT_GOODS_PRICE`, and
the defaulters carry the higher ratio in 10 of the 10 bands. That is conditional
risk no other variable in this model holds. Dropping it remains correct for the reason given
above. What changed is that the cost of the rule is now stated in two units
rather than one.

---

## Decision for you

**DECIDED: fixed.** `src/scorecard.py` now fits, drops the worst offending
variable, and refits until every weight is negative. Six rounds were needed,
dropping `FLAG_NOT_EMPLOYED`, `DAYS_BIRTH`, `REG_CITY_NOT_WORK_CITY`,
`AMT_CREDIT`, `NAME_INCOME_TYPE` and `REGION_POPULATION_RELATIVE`, leaving
**20 features, all weights negative**.

The cost was 0.0011 of test AUC, from 0.7453 to 0.7442. That is the expected
result rather than a lucky one: a variable whose weight flips is by definition
one whose information another variable already carries, so removing it takes
little *discrimination* with it. Phase 7 is where the rest of the sentence gets
written: little discrimination is not the same as little money. Both figures and the difference are stored under
`test_auc_before_sign_drop` and `sign_discipline_auc_cost` in
`reports/scorecard_metrics.json`, so the cost is read rather than subtracted.
The figures in the table above are the corrected model.

**Next:** Phase 4, LightGBM on the same split and the same seed, compared
fairly.
