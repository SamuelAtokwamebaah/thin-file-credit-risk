# Phase 8: what this model does not see

> Every count in this document is computed by `python src/limits.py` from
> `reference/bog_2019_savings_loans_causes.json`, which is a **pinned input**
> rather than a result: the Bank of Ghana's stated reasons for the 16 August
> 2019 revocations, coded one column per cause. The provenance, including the
> source notice, the compilation's DOI and the exact bytes this copy was taken
> from, is inside that file. It is copied into this repository rather than read
> from the sibling because a document that quotes a companion dataset's figure
> after the companion has moved on is a fault this project has already recorded
> once.

**State: complete.**

```
python src/limits.py
```

---

## The question this phase asks

Every phase so far has asked whether the model works. This one asks whether a
working model would have mattered.

That sounds like a rhetorical question and it is not, because there is a dataset
behind it. On 16 August 2019 the Bank of Ghana revoked the licences of 23
savings and loans companies and finance houses, and published its reasons for
each one. The sibling repository `ghana-banking-collapse` coded those stated
reasons into ten causes, from the notice itself. So the question becomes
countable: of the reasons a regulator actually gave for actual failures, how
many does a borrower-level credit model observe?

## The stated reasons, against what this model observes

| stated cause | cited in | share | does this model observe it? |
|---|---:|---:|---|
| liquidity failure, unable to pay depositors | 21 of 23 | 91.3% | no |
| related-party exposure | 17 of 23 | 73.9% | no |
| misreporting or false accounting | 15 of 23 | 65.2% | no |
| high non-performing loans | 14 of 23 | 60.9% | **in part** |
| governance failure | 10 of 23 | 43.5% | no |
| unauthorised structural change | 7 of 23 | 30.4% | no |
| ignored supervisory recommendations | 6 of 23 | 26.1% | no |
| failed to publish accounts | 4 of 23 | 17.4% | no |
| stopped filing prudential returns | 4 of 23 | 17.4% | no |
| ceased operations without approval | 3 of 23 | 13.0% | no |

The counts are counts. **The last column is this project's own judgement**, and
it is the only thing on this page that is not arithmetic. It is written out
cause by cause, with the reasoning for each, in `src/limits.py`, so a reader who
disagrees can point at the line they disagree with rather than at the summary.

There is deliberately no "yes" available in that column. This model scores an
applicant. An institution failing is not an applicant defaulting, and "in part"
is the strongest honest answer a borrower-level model can give about an
institution-level event.

`src/limits.py` refuses to run if the classification and the input do not cover
each other exactly. If the compilation gains an eleventh cause and this copy is
refreshed, the script stops rather than reporting nine of eleven as though it
were all of them. That guard has been witnessed failing on a dropped
institution, an added cause and a renamed one.

## The count that matters

| | count |
|---|---:|
| stated causes this model observes in part | 1 of 10 |
| stated causes it does not observe at all | **9 of 10** |
| institutions with a stated cause it observes in part | 14 of 23 |
| **institutions where it observes nothing in the notice** | **9 of 23** |
| institutions with a non-performing book cited and no related-party exposure beside it | **3 of 23** |
| mean stated causes per institution | 4.39 |

Read the last three rows together, because they are the phase.

**For 9 of the 23 institutions, a perfect scorecard changes nothing.** Not
"helps less". Nothing: there is no cause in the regulator's stated reasons for
those nine that a borrower-level model observes at all.

For the other 14 it observes one thing, a non-performing book, and even there
the observation is mostly not what it looks like. Of those 14, **11 also have
related-party exposure cited**. The clean case, a book that went bad with no
related-party lending cited beside it, is **3 of 23**.

That is the honest size of the claim a credit scorecard can make about this
episode. Three institutions out of twenty-three, and "observes in part" rather
than "would have prevented".

## Three causes worth their own paragraph

| | related-party cited (17) | not cited (6) |
|---|---:|---:|
| misreporting or false accounting | 14 of 17 | 1 of 6 |
| liquidity failure | 15 of 17 | 6 of 6 |
| high non-performing loans | 11 of 17 | 3 of 6 |

### Related-party exposure, where a good score is the wrong answer

Cited in 17 of 23, the dominant cause on the regulator's own account, and
invisible to this model by construction. The model reads an application. It does
not read who owns the borrower.

The sharp version is worse than invisibility. A loan to a company connected to
the institution's own directors can look like an ordinary sound credit on every
field this model sees: income, employment, external scores, the lot. The model
would score it well, and **the score would be correct and the answer would be
wrong**. Being right about the borrower is not the same as being right about the
loan.

Which points at the real shape of the failure. It is not that these institutions
had a bad credit model. It is that for these exposures **no credit model was
consulted**, and a borrower-level model has no way whatsoever to detect that it
is being bypassed. Nothing in a scorecard's output can say "this loan did not
come through me".

### Misreporting, where the model is not blind but misled

Cited in 15 of 23, and in 14 of the 17 where related-party exposure is cited
against 1 of the 6 where it is not. That contrast is the sibling repository's
headline finding and it belongs here too, because it describes the data
environment a model inside one of these institutions would have been running in.

A PD model fed accounts that do not reflect the book does not fail loudly. It
produces well-formed probabilities from false inputs, and **nothing in the model
can tell that its inputs were untrue**. Every validation in Phase 5 would still
pass. The calibration table would still look like the one in Phase 5. Phase 7
spent a whole section on a 6.2% under-pricing caused by a subtle property of the
data; misreporting is not subtle, and no amount of statistical care inside the
model reaches it.

### Liquidity failure, the most cited and the least diagnostic

Cited in 21 of 23, which makes it the most common stated cause and the most
tempting one to point at. It separates nothing: 15 of the 17 institutions with
related-party exposure and **all 6 of the 6 without it**. It is what a depositor
experiences and what brings the complaint to the regulator, which is not the
same as what caused it.

It is recorded here because the naive reading of this table is to seize the
largest number, and the largest number is the one that distinguishes least.

## What this does not retract

Phase 8 narrows what this project claims about institutional failure. It changes
nothing about Phases 6 and 7, and conflating the two would be its own error.

**The inclusion finding is about borrowers, not institutions.** A good thin-file
borrower refused 1.40 times as often as an equally good thick-file one is a harm
to that borrower. It stands whether or not it has any bearing on whether a
lender survives, and it would still stand if the answer in the table above were
zero of ten rather than one of ten. Financial inclusion is the question Phase 6
asks, and it is not a weaker version of the question this phase asks.

**The pricing finding is about a book, not a collapse.** A 6.2% under-pricing,
89.3% of it from an effect no calibration table can express, is a real fault in
a real method. It would be a fault at a solvent lender on a growing book.

What Phase 8 rules out is a particular overclaim, and it is one this project
would otherwise have been well placed to make: that better borrower-level credit
modelling is an answer to the 2019 failures. On the regulator's stated reasons,
it is an answer to part of one cause in three of twenty-three cases.

## Every limit in this project, in one place

The gate for this phase is that the limits are as prominent as the results, so
they are collected here rather than left scattered across seven documents.

**Nothing here is Ghanaian.** The model runs on Home Credit Default Risk, a
Kaggle dataset that is real, anonymised and not Ghanaian. No default rate, no
cutoff, no loss figure in this repository says anything about a Ghanaian loan
book. What transfers is the method.

**Only approved applicants exist in the data.** The outcome of a refused
application is not recorded and cannot be recovered, so this project cannot ask
who was wrongly refused, which is the question financial inclusion most wants
answered. That is the reject-inference problem and no modelling removes it.

**The hold-out is random, not out-of-time.** The dataset carries no application
date: verified, not assumed, the only time-like columns being a day name and an
hour. So nothing here says whether the model survives next year, and the
near-zero PSI in Phase 5 confirms the plumbing rather than the stability.

**Two of the three terms in every money figure are assumptions.** LGD at 45% is
a supervisory convention, shown again at 35% and 60%. EAD is proxied by
`AMT_CREDIT`, which overstates it by an unknown amount because no repayment
schedule exists in the file. The currency is unstated in the source data.

**The model is reproducible rather than robust.** The row order is pinned, so
the split repeats exactly. One variable selection was decided by 0.000015 of
information value, which is noise rather than a property of the variables, and
entry 16 of [docs/verification.md](verification.md) records that it was left
unfixed deliberately.

**Sign discipline costs something measurable.** 0.0011 of test AUC in Phase 3,
and in Phase 7 a default gradient the model declines to use.

**The documents have been wrong before.** [docs/verification.md](verification.md)
is the running ledger: eighteen entries, thirteen of them found by a check
rather than by something breaking. The most recent, entry 18, is a mechanism
assembled from correct figures that turned out to be a tenth right.

## What would answer the question this one cannot

The three causes above are institution-level and they need institution-level
instruments. That is why the rest of this portfolio exists, and this phase is
the hinge between them.

**`ghana-banking-collapse`** is the descriptive half: the 23 institutions, their
stated causes, their net worth and capital adequacy at revocation, and the
co-occurrence quoted in this document. It answers what happened and on whose
account.

**A related-party lending network** is the instrument that would see the
dominant cause. Related-party exposure is a property of the graph connecting
borrowers, owners and directors, not of any borrower's own application. A model
that reads one application at a time cannot represent an edge between two
parties, and that is a statement about the model class rather than about this
particular fit.

**The supervisory timetable** is the third strand. Act 930 obliges the Bank of
Ghana to revoke the licence of an institution it determines to be insolvent and
fixes no period in which to do so. No credit model, borrower-level or otherwise,
has anything to say about how long a regulator takes.

A borrower-level scorecard is one instrument of several, and this phase is the
record of it being the narrowest.

---

**Next:** Phase 9, a static dashboard a risk manager who does not write code can
read, in the style of `microfinance-fraud-detection`.
