# The Power BI pack

Seven flat tables holding the same figures as the rest of this project, for a
reader who would rather work in their own tool than read `docs/index.html`.

They are written by `python src/export_powerbi.py` from `reports/`. **Nothing
here is computed by the export and nothing should be computed in Power BI**
either, beyond the measures below. A second implementation of the analysis
inside a reporting tool is a second set of numbers, and the one in the reporting
tool is the one nobody re-checks.

No `.pbix` is committed. It is a binary that no script in this repository can
rebuild, so it would be the one artefact here that cannot be checked against its
source.

---

## The one rule

**Never average a rate column.** Every column whose name ends
`_do_not_average` is a rate, and a visual that averages it across rows gives a
wrong answer without any warning. It is the most common way a correct dataset
becomes a wrong dashboard.

Counts sit beside the rates for exactly this reason. Every measure below divides
a sum by a sum.

`auc_do_not_average` cannot be aggregated at all, by any method: an AUC over two
groups is not a function of their separate AUCs. The measure for it returns
blank rather than a number whenever more than one row is in scope.

---

## The tables

| table | grain | what it is for |
|---|---|---|
| `dim_model.csv` | one row per model | the four models, their family, and whether they are explainable |
| `fact_cohort.csv` | cohort definition x model x side | the inclusion test: who each group loses at one cutoff |
| `fact_gap.csv` | cohort definition x model | the ranking gap with its 95% interval and verdict |
| `fact_cutoff.csv` | one row per decline rate | what each policy line trades |
| `fact_band.csv` | one row per score band | calibration and the loss in each band |
| `fact_shortfall_split.csv` | three rows | where the pricing error comes from |
| `fact_cause.csv` | one row per stated failure cause | what this model observes of real failures |

Money columns ending `_m` are **millions of currency units**. The source data
states no currency. They are not cedis.

---

## Loading it

1. Power BI Desktop, **Home > Get data > Text/CSV**, once per file, seven times.
   The folder path is the one this README sits in.

   **Not File > Open.** That dialog opens `.pbix` and `.pbit` files only, so it
   shows this folder as empty, which is correct and unhelpful.

   **Not Get data > Folder** either, tempting as it looks. The Folder connector
   offers to combine what it finds, and these seven tables have seven different
   schemas: combining them appends rows that do not belong in the same table.
   It is the right connector for many files of one shape and the wrong one
   here.
2. In **Transform data**, check that every `_m` and `_rate` column has come in
   as **Decimal Number** and every count as **Whole Number**. A rate read as
   text silently breaks every measure below.
3. In **Model view**, create two relationships, both one-to-many, single
   direction:
   - `dim_model[model_key]` to `fact_cohort[model_key]`
   - `dim_model[model_key]` to `fact_gap[model_key]`
4. `fact_cutoff`, `fact_band`, `fact_shortfall_split` and `fact_cause` stand
   alone. They share no key with anything, and giving them a fake one to make
   the diagram tidier would let a slicer filter a table it has no business
   filtering.
5. Hide `model_key` on the fact tables so report builders pick the model from
   `dim_model` and the slicer works.

---

## The measures

```dax
Good borrowers refused % =
DIVIDE ( SUM ( fact_cohort[good_refused] ), SUM ( fact_cohort[good_borrowers] ) )

Defaulters caught % =
DIVIDE ( SUM ( fact_cohort[defaulters_refused] ), SUM ( fact_cohort[defaulters] ) )

Default rate =
DIVIDE ( SUM ( fact_cohort[defaulters] ), SUM ( fact_cohort[applicants] ) )

Refusal ratio, thin over thick =
VAR Thin  = CALCULATE ( [Good borrowers refused %], fact_cohort[side] = "thin" )
VAR Thick = CALCULATE ( [Good borrowers refused %], fact_cohort[side] = "thick" )
RETURN DIVIDE ( Thin, Thick )
```

`AUC` is the defensive one. It refuses rather than misleads:

```dax
AUC =
IF (
    COUNTROWS ( fact_cohort ) = 1,
    MAX ( fact_cohort[auc_do_not_average] ),
    BLANK ()
)
```

If a visual shows blank where you expected a number, the visual was asking for
an average of two AUCs. That is the measure working.

The money ones:

```dax
Shortfall m =
SUM ( fact_band[realised_loss_m] ) - SUM ( fact_band[expected_loss_m] )

Shortfall % of expected =
DIVIDE ( [Shortfall m], SUM ( fact_band[expected_loss_m] ) )

Lending forgone per unit avoided =
DIVIDE (
    SUM ( fact_cutoff[good_lending_turned_away_m] ),
    SUM ( fact_cutoff[realised_loss_avoided_m] )
)
```

That last one is only meaningful with **one decline rate in scope**, which a
line chart with `decline_rate` on the axis gives you automatically. Put it on a
card with no slicer and it silently pools eight policies that were never run
together.

And the Phase 8 count:

```dax
Causes this model does not observe =
CALCULATE ( COUNTROWS ( fact_cause ), fact_cause[observed_by_this_model] = "no" )
```

---

## Four visuals that carry the findings

1. **Clustered bar.** `[Good borrowers refused %]` and `[Defaulters caught %]`
   by `side`, with slicers on `cohort_definition` and `dim_model[model_label]`.
   This is the inclusion finding. Keep both measures on one axis: they are both
   percentages of their own group, so a second axis would be a decoration that
   changes the conclusion.
2. **Line.** `[Lending forgone per unit avoided]` by `decline_rate`. Rising, and
   the rise is the point.
3. **Card plus table.** `[Causes this model does not observe]` beside
   `fact_cause` sorted by `institutions_citing_it` descending.
4. **Line.** `predicted_rate_do_not_average` and `actual_rate_do_not_average` by
   `band`, each as its own series. This is the one place a rate column belongs
   on a chart unaggregated, because `band` is its grain: one row per point, no
   averaging happens.

---

## What not to do with this pack

**Do not interpolate between decline rates.** The eight rows in `fact_cutoff`
are the eight policies the pipeline computed. A slider that slides between them
shows numbers nobody calculated.

**Do not show a loss figure without its assumptions.** Every money column
depends on a loss given default of 45%, which is a supervisory convention rather
than a measurement, and on exposure proxied by the amount at origination, which
overstates it. `docs/PHASE7.md` carries both wherever a total appears, and this
pack should too.

**Do not drop the limits.** The figures describe an anonymised Kaggle dataset
that is not Ghanaian, covering only applicants a lender had already approved.
`docs/PHASE8.md` has the full list, and a page of these numbers without them
claims more than the project does.
