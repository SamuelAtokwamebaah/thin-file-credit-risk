# thin-file-credit-risk

Does a credit model judge borrowers with no credit history differently from
everyone else, what does that cost in money, and what does it miss entirely?
A readable scorecard, a stronger challenger, one cutoff applied to both groups,
and three attempts to fix what the test found.

**A good thin-file borrower is refused 1.40 times as often. The book is
under-priced by 6.2%. Of the ten reasons a regulator gave for 23 real failures,
this model observes one.**

**[Open the dashboard](docs/index.html)**, one page with the findings, the
limits that bound them, and every figure explained in a sentence beside it.
Nothing to install and no code to read.

> **The data is real, anonymised, and not Ghanaian.** It is Home Credit Default
> Risk, a Kaggle competition dataset. No default rate, cutoff or loss figure
> here says anything about a Ghanaian loan book. What transfers is the method.
> **And it records only applicants who were approved**, so nothing here can say
> who was wrongly refused, which is the question financial inclusion most wants
> answered.

---

## In short

- At one cutoff applied to the whole book, the policy refuses **10.7%** of
  thin-file borrowers who would have repaid against **7.6%** of thick-file ones:
  **1.40 times as often**. It also catches more of their defaulters, 34.3%
  against 31.5%, because the group is genuinely riskier.
- The model ranks them worse by **+0.0371** of AUC, 95% interval **+0.0181 to
  +0.0574** over 1,000 bootstrap resamples. On the wider thin-file definition it
  is **+0.0281**, interval **+0.0134 to +0.0432**, so this is a gradient across
  23,100 applicants rather than a cliff at the edge of the book.
- **Three remedies were tried and none of them closes the gap.** Dropping the
  credit-bureau scores does not close it, it levels both groups down. Features
  built from data a thin-file applicant does have move it from +0.0371 to
  **+0.0345**. The stronger model helps both groups and gets to **+0.0313**.
- **Expected loss is 6.2% light**, 1,176.4m against 1,248.9m realised, and the
  expected figure falls below a bootstrap interval on the realised one, so this
  is mispricing rather than luck. Phase 5 called the same model well calibrated
  and was right to.
- **Only 5.1% of that shortfall is the calibration error a rates report
  measures.** **89.3%** is that within any group of equally-scored applicants,
  the ones who default carry the bigger loans. A model can be right about who
  defaults and wrong about what it costs.
- Sign discipline, a sound governance rule, dropped the one variable whose
  conditional relationship ran that way. Within a score band, default rates run
  **7.09%, 7.51% and 9.62%** across terciles of credit amount over goods price.
- **The efficiency case and the fairness case point different ways.** In money,
  each cohort's refusals trade almost identically: **5.86** units of good lending
  forgone per unit of loss avoided on thin-file against **6.09** on thick. A
  lender optimising that ratio would find nothing to fix, which is why the
  distributional figure is reported separately.
- **Of the ten causes the Bank of Ghana stated for revoking 23 savings and loans
  licences in 2019, a borrower-level credit model observes one, in part.** For
  **9 of the 23** it observes nothing at all. The clean case, a loan book that
  went bad with no related-party lending cited beside it, is **3 of 23**.

Each finding has its own document in [docs/](docs/), one per phase.

---

## What this is

Part of a portfolio asking why Ghanaian financial institutions fail and how it
could be caught sooner. The other repositories look backwards, at institutions
that already failed or at fraud inside a book that already exists. This one
looks forward, at a borrower, before the lending decision is made. It is the
one piece of the set that is predictive rather than descriptive.

It is also the one that ends by arguing against its own instrument. Phase 8
counts how much of a real failure episode a borrower-level model can see, and
the answer is most of the way to none.

## The data, and what it does not let me claim

Home Credit lends to people with little or no formal credit history, which makes
**Home Credit Default Risk** the closest public match to the borrowers this
portfolio is otherwise about. The thin-file flag is built from `bureau.csv`:
primary means no bureau records at all, secondary means two or fewer, and every
result is reported under both.

Two limits bound everything. The first is that **no number here transfers**: the
data is not Ghanaian and nothing in this repository will claim that it is. The
second is sharper. This dataset records only applicants who were **approved**,
so the outcome of a refused application does not exist in it and cannot be
recovered. That is the reject-inference problem, and no modelling removes it.

Obtaining the data is described in
[docs/GETTING-THE-DATA.md](docs/GETTING-THE-DATA.md). It is not committed here
and it is not redistributable.

## What it does

Two models on the same split, the same seed and the same cutoff.

**The scorecard** is a banded logistic regression on weight of evidence, **20
variables**, every coefficient negative, built to be explained to a credit
committee. Test AUC **0.7442**.

**The challenger** is gradient boosting on **121 raw columns**. Test AUC
**0.7590**, which prices explainability at **0.0148** of AUC. In money, at the
same decline rate, its policy forgoes **5.79** units of good lending per unit of
loss avoided against the scorecard's **6.05**.

The inclusion test then measures both models inside each cohort on three things
that are not the same thing: discrimination, calibration, and the share of good
borrowers refused at one cutoff set on the whole book. Every difference carries
a bootstrap interval, and a difference whose interval spans zero is reported as
not demonstrated rather than as a finding.

## Reproducing it from a clean clone

```bash
git clone https://github.com/SamuelAtokwamebaah/thin-file-credit-risk
cd thin-file-credit-risk
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Then download the Kaggle data into `data/raw/` as
[docs/GETTING-THE-DATA.md](docs/GETTING-THE-DATA.md) describes, and run:

```bash
python src/run_all.py        # every step, in order, from the raw CSVs
python src/reconcile.py      # every figure in every document, against the stores
```

`run_all.py` runs each step as its own subprocess with no shell and no pipe, so
no crash can be swallowed by a later command. A step that passes writes a
sentinel; a step that fails deletes its own and stops the run, and a later step
refuses to start unless the steps it depends on have current sentinels. Two
failure modes are therefore impossible: a step crashing while the run carries
on, and a step crashing while a later one quietly reads the previous run's
output.

The dashboard and the Power BI tables are rebuilt by the same command, from the
same stores, and compute nothing of their own.

## The rule this project runs on

**No number appears in a document that the code in this repository does not
produce.**

`src/reconcile.py` enforces it. It reads every number out of every markdown file
and every number out of `reports/*.json` and `reports/*.csv`, and reports any
figure in the prose that no generated file can account for. A number that is
legitimately not a model output, a seed or a statute number or a figure cited
from elsewhere, goes in an explicit allow-list with the reason it is there. That
list is the honest part of the tool: every entry has to say why.

**It is also weaker than that paragraph used to claim.** An earlier version of
this section called the allow-list the only place the check could pass by
assertion rather than by evidence. It is not. A small integer can reconcile
against a stored value it has nothing to do with, because every stored value is
offered to the index at several precisions and multiplied by 100, which makes
the index dense enough for digits to collide. Entry 22 of the ledger has the
evidence, and the two checks added in response. Read `confirmed` as strong
evidence for a long decimal and weak evidence for a count.

`src/figures.py` is the other half. Every results table in `docs/` is generated
by a function that reads `reports/` and prints markdown, because tables typed by
hand are how a band weight came to be one digit out and how 140 figures came to
be stale when a defect was fixed upstream.

## What went wrong in here

[docs/verification.md](docs/verification.md) is the running ledger: **twenty-two
entries**, what each would have cost, and the thing that found it. **Seventeen of
the twenty-two were found by a check rather than by anything breaking**, and the
five that were not would each have been caught by a check the project did not
have at the time.

The worst was entry 1. `src/prepare.py` loaded the modelling table with a query
carrying no `ORDER BY`, so the row order varied between runs and the train/test
split moved with it, despite every source of randomness being pinned to a fixed
seed. **A fixed seed is not reproducibility. A fixed seed acting on a pinned
input order is.** `docs/AUDIT.md` had listed reproducibility under what holds up.

Entry 15 is the one worth reading next. Pinning the order was treated as a
correctness fix whose cost was a batch of figures needing retyping. It was not.
**Three conclusions in Phase 6 did not survive it, including that phase's
headline**, and nothing in the repository would have contradicted them, because
no tool compares a document's argument to a store.

Entry 21 is the one that closes the loop. Pinning the order in `prepare.py` was
treated as the fix for entry 1. It was the fix at the site of entry 1. **Three
more instances of the same class sat in `sql/` for the eleven weeks that
followed**, and the clean-clone rebuild in Phase 11 is what found them. A fix
applied where a defect was found is not a fix applied to its class, and the
difference is invisible until something re-runs from nothing.

## Scope and limits

Collected in full in [docs/PHASE8.md](docs/PHASE8.md), which is also where the
count that sets this project's scope lives. In short: nothing here is Ghanaian;
only approved applicants exist in the data; the hold-out is random rather than
out-of-time, because the dataset carries no application date; two of the three
terms in every money figure are assumptions, loss given default at **45%** and
exposure proxied by the amount at origination; and the model is reproducible
rather than robust, since one variable selection turned on a margin of
information value too small to be a property of the variables.

No recommended approval cutoff appears anywhere in this repository. The trade
worsens at every step, from **3.41** units of good lending forgone per unit of
loss avoided at a 2% decline rate to **10.67** at 30%, and the right-hand side
of that trade is principal rather than margin. Without a rate, a funding cost
and a capital charge, naming a cutoff would be the overstatement this project
exists to avoid.

## Layout

```
docs/            one document per phase, plus the ledger and the dashboard
reference/       the Bank of Ghana cause coding, pinned with its provenance
reports/         every figure the code produced, as json and csv
sql/             the Phase 2 audit, as DuckDB queries rather than a notebook
src/             the pipeline, the checks, and the figure generators
powerbi/         the same figures as flat tables, and a Power BI model
```

[PHASES.md](PHASES.md) sets out what each phase produces and what has to be true
before the next one starts. **All eleven are complete.** Phase 11 was a clean
clone, a full re-run from the raw CSVs, and every published figure re-derived
from it; [docs/PHASE11.md](docs/PHASE11.md) reports what that found.

## Related work

- [**ghana-banking-collapse**](https://github.com/SamuelAtokwamebaah/ghana-banking-collapse),
  every institution closed in Ghana's banking-sector clean-up, and why the 23
  savings and loans companies failed. It supplies the cause coding this project
  measures itself against in Phase 8.
- **microfinance-fraud-detection**, a loan-repayment skimming scheme caught in a
  synthetic portfolio, with the same discipline of reporting what the method
  misses.

A borrower-level model sees borrowers. Related-party exposure is a property of
the graph connecting borrowers, owners and directors, and that is a statement
about the model class rather than about this particular fit.

## Licence

MIT. See [LICENSE](LICENSE).
