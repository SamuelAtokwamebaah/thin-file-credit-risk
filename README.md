# thin-file-credit-risk

**Among borrowers a lender approved, does a credit model systematically misjudge
those with thin credit files, and what does it honestly miss?**

> **Status: Phase 7 of 11 complete.** The data is downloaded, a readable
> scorecard and a gradient-boosting challenger are both fitted, and the findings
> so far are written up one phase per document in [docs/](docs/).
> [PHASES.md](PHASES.md) sets out what each phase produces and what has to be
> true before the next one starts. Every figure in those documents is checked
> against the files the code actually wrote by `python src/reconcile.py`, and
> [docs/verification.md](docs/verification.md) is the running record of what has
> gone wrong in here and what caught it.

**Start here: [docs/index.html](docs/index.html)**, a single self-contained page
with the three findings, the limits that bound them, and every figure explained
in a sentence beside it. Nothing to install and no code to read. It is built
from the same stores the documents are checked against, by
`python src/build_dashboard.py`, and it computes nothing of its own. The same
figures are in [powerbi/](powerbi/) as flat tables for anyone who would rather
work in their own tool.

---

## What this is

Part of a portfolio asking why Ghanaian financial institutions fail, and how it
could be caught sooner. The other repositories look backwards, at institutions
that already failed or at fraud inside a book that already exists. This one
looks forward, at a borrower, before the lending decision is made.

It is the one piece of the set that is predictive rather than descriptive.

## The data, and what it does not let me claim

The analysis runs on **Home Credit Default Risk**, a Kaggle competition dataset.
Home Credit lends to people with little or no formal credit history, which makes
it the closest public match to the borrowers this portfolio is otherwise about.

**The data is real but anonymised, and it is not Ghanaian.** What transfers is
the method and the shape of the question. What does not transfer is any number:
a default rate, a cutoff or an expected loss computed here says nothing about a
Ghanaian loan book, and nothing in this repository will claim that it does.

There is a second limit, and it is the sharper one. This dataset records only
applicants who were **approved**. The outcome of a refused application does not
exist in it and cannot be recovered. So this project can ask whether approved
thin-file borrowers are judged differently from approved thick-file ones. It
cannot ask who was wrongly refused, which is the question financial inclusion
most wants answered.

Obtaining the data is described in [docs/GETTING-THE-DATA.md](docs/GETTING-THE-DATA.md).
It is not committed here and it is not redistributable.

**Every limit this project carries is collected in
[docs/PHASE8.md](docs/PHASE8.md)**, alongside the count that sets its scope: of
the ten causes the Bank of Ghana gave for revoking 23 savings and loans
licences in 2019, a borrower-level credit model observes one, in part, and for 9
of the 23 institutions it observes nothing at all.

## Licence

MIT. See [LICENSE](LICENSE).
