# Phase 9: the dashboard, and the Power BI pack

**State: complete.**

```
python src/build_dashboard.py     ->  docs/index.html
python src/export_powerbi.py      ->  powerbi/*.csv
```

---

## The gate, and why it is a different job

The gate for this phase is that a non-technical reader can follow the result.

Seven documents in `docs/` state the findings and they are written for someone
willing to read seven documents. Nothing in them is wrong, and none of them is
the thing to hand a risk manager, a recruiter or a committee. That is not a
presentation problem. It is a different job: one page, nothing to install, and
every figure explained in a sentence beside it rather than in a section above
it.

[docs/index.html](index.html) is that page. A single self-contained file with no
external scripts, no fonts fetched from anywhere and no network calls, served
by GitHub Pages from `docs/`.

## What it refuses to do

**It computes nothing.** `src/build_dashboard.py` reads the stores the pipeline
wrote and injects them as one block of data. There is no arithmetic in the page
and no arithmetic in the builder. A dashboard that computes is a second
implementation of the analysis, and when the two drift it is the one in the
dashboard that nobody re-checks. The same rule governs
[src/figures.py](../src/figures.py) for the documents, and it exists for the
reason entry 1 of [docs/verification.md](verification.md) describes.

**It does not interpolate.** The policy panel steps through the decline rates
the pipeline actually computed, as buttons rather than as a slider. A slider
would move smoothly through values nobody calculated, and a reader cannot tell a
computed point from an interpolated one by looking at it. The restraint is the
feature: the control has exactly as many positions as there are results.

**It does not bury the limits.** The two that bound everything, that the data is
not Ghanaian and that it holds only approved applicants, sit in the header above
the first number. The full list has its own section at the foot, and it is the
same list as [docs/PHASE8.md](PHASE8.md) rather than a softened version of it.

## What is on it

Three findings in the order they were established, each with a plain-language
box beneath the figures:

**The inclusion test.** The two groups at one cutoff, with a toggle between the
primary and the secondary thin-file definition. The bars show good borrowers
refused against defaulters caught, which is the comparison the finding turns on,
and the plain-language box states the refusal ratio and the ranking gap with its
interval and verdict.

**The policy line.** What each decline rate trades, loss avoided against lending
given up, with the curve of the ratio across every computed point. The box names
what is missing from the right-hand side of that trade: lending turned away is
principal and not profit, and this dataset holds no interest rate, so no cutoff
on the page can be called correct.

**What the model cannot see.** The ten stated causes of twenty-three real
failures, with the one it observes in part marked and the nine it does not
marked too, beside the count of institutions where it observes nothing at all.

Plus the money: expected against realised loss, the three-way split of the
shortfall, and the calibration chart whose whole purpose on this page is to look
good while the currency figure beside it does not.

## The design decisions worth recording

**It follows `microfinance-fraud-detection`.** The tokens, the type scale and
the panel treatment are that project's, because a portfolio of four repositories
that each invent a look is four repositories that look unfinished. Phase 9's
brief said "in the style of" and that was taken literally.

**Two series, checked rather than eyeballed.** The thin-file and thick-file
series use the accent blue and the brick red already in the design system. Their
separation was computed in OKLab, including under simulated protanopia,
deuteranopia and tritanopia, in both the light and the dark palette, and all six
comparisons clear the usual floors comfortably. The figures are recorded in the
stylesheet beside the colours they describe.

**One axis per chart, always.** Nowhere on the page are two measures of
different scale put on two y-axes. Where the obvious chart would have needed
one, loss avoided against lending turned away, the page plots their ratio
instead, which is the number the phase argues about anyway.

**Both themes are designed, not inverted.** The page follows the reader's system
setting and the dark palette is its own set of values rather than a flip of the
light one. Both were rendered and looked at before this document was written.

## The Power BI pack

**The gate above is met without this.** `docs/index.html` is Phase 9's
deliverable, and nothing in the project needs a second tool. What follows is
kept for a reader who would rather work in their own, and for what building the
model demonstrates.

[powerbi/](../powerbi/) holds eight flat tables written by
`src/export_powerbi.py` from the same stores, and a Power BI project whose
model and five report pages are stored as text: the measures in TMDL, the pages
in JSON. [powerbi/README.md](../powerbi/README.md) carries the load steps, the
relationships and the measures.

One design decision runs through all of it. **Counts are exported beside every
rate**, and every measure in the README divides a sum by a sum rather than
averaging a rate. A rate column averaged across rows in a pivot gives a wrong
answer silently, and it is the most common way a correct dataset becomes a wrong
dashboard. Columns that must not be aggregated say so in their own names, and
the AUC measure returns blank rather than a number when more than one row is in
scope, so a visual that asks for the average of two AUCs gets nothing instead of
something plausible.

No `.pbix` is committed. A `.pbix` is a binary carrying a copy of the data,
which would make it the one artefact here that cannot be checked against its
source. The project format avoids that: it stores definitions as text and keeps
the loaded data in a cache that is not committed.

**It carries one limit that is recorded rather than fixed.** Each query holds an
absolute path to this machine's copy of the CSVs, which is what Power BI writes
on import, so another machine must repoint them before a refresh will work.
That is the honest cost of the format, and this part of the project is closed
rather than carried further.

## What a reader should leave with

That a model can be good and still be the wrong instrument. It ranks well, it is
calibrated, it is reproducible, and it refuses more good borrowers in the group
with no credit history, misprices the book in a way no calibration report
reveals, and observes almost nothing of why lenders of this kind actually fail.

All three of those are on one page, and the third one is the one that keeps the
other two in proportion.

---

**Next:** Phase 10, the write-up and the repository as a reader meets it, then
Phase 11, the clean-clone rebuild that re-derives every published figure from a
fresh checkout.
