# Verification: what went wrong here, and what caught it

This file exists because a project that reports a model's performance is making
a claim about its own correctness, and a claim about correctness is worth
nothing without the record of how it was tested. `docs/AUDIT.md` is the
interim audit of Phases 1 to 6. This is the running ledger: every error found in
this repository, what it would have cost, and the thing that found it.

It is organised by **what caught it**, not by who caused it. That is a
deliberate choice. This project was built with heavy use of an AI assistant and
the git history does not record which sentences or which lines came from which
of us, so any claim of the form "the AI got this wrong" would be unverifiable
in most of these entries. What is recoverable in every case is the mechanism
that surfaced the fault, and that turns out to be the more useful finding.

The tally, at 11 November 2026:

| caught by | entries |
|---|---:|
| an automated reconciliation of documents against stored outputs | 6 |
| deliberately testing a premise against the data | 2 |
| reading the repository as a stranger would | 3 |
| something visibly breaking | 1 |
| a claim declared unverified, then verified | 1 |

The ratio is the point. Nine of thirteen were found by checking rather than by
anything failing, and the four that were not would each have been caught by a
check the project did not have at the time.

---

## Caught by reconciling the documents against the stored outputs

`src/reconcile.py` reads every number out of every markdown document and every
number out of `reports/*.json` and `reports/*.csv`, and reports any figure in
the prose that no generated file can account for. It was written on 11 November
2026 in response to the errors in the sections below, all of which were a
documented figure that had quietly stopped matching the code. On its first run
it reported 218 unaccounted numbers and found the following.

### 1. The train/test split was not reproducible, and the seed hid it

**The worst defect in this project, and it had been reported as a strength.**

`docs/AUDIT.md` listed reproducibility under "what holds up", on the grounds
that every source of randomness is pinned to seed 42: the split, the logistic
fit, LightGBM's parameters and early stopping, and the bootstrap generator.
Every one of those was pinned. It was not enough.

`src/prepare.py` loaded the modelling table with a DuckDB query that joined
`application_train` to a bureau-record count and carried **no `ORDER BY`**. A
parallel hash join returns rows in whatever order it finishes in, and that
order varied between runs on the same machine with the same inputs. Three
consecutive calls to `load()` produced two different orderings.

`train_test_split(random_state=42)` pins which **positions** are held out. It
does not pin which rows. Feed it a differently ordered frame and it selects
different applicants, so the split moved whenever the ordering did, and every
figure in the project moved with it. Two runs on 11 November gave scorecard
test AUCs of **0.7435** and **0.7412**, and dropped a different number of
sign-flipped features, four against five.

Nothing failed. No assertion existed to fail. The only symptom was that
`reconcile.py` could not match figures in the documents to the files the code
had just written, which is what sent me looking.

**What it would have cost.** Phase 11 re-runs the whole project from a clean
clone, which is the step that was meant to prove reproducibility. It would have
produced different numbers from the published ones, and there would have been no
way to tell a real change from this. Anyone else re-running the repository would
have found the same, and concluded the figures were fabricated or the code was
broken. Neither would have been true and neither would have been disprovable.

**Fixed.** `ORDER BY a.SK_ID_CURR` in the loader. `checks.row_order()` asserts
the frame is monotonically ordered and fingerprints the identifier sequence
against a recorded anchor, `668b94c4e53c89ce`, so a future change to the loader
that disturbs the order stops the run instead of moving the results. Every
figure in every document was regenerated on the pinned order.

**The lesson, stated plainly.** A fixed seed is not reproducibility. A fixed
seed acting on a pinned input order is. The project said the first and believed
it had the second.

### 2. A published pair of figures that was rounded, then differenced

Phases 4 and 6 and the audit all reported the challenger's advantage over the
scorecard as **+0.0198** on thin-file applicants against **+0.0139** on
thick-file ones. That pair is what you get by rounding each AUC to four decimal
places and subtracting. Rounding the difference instead gives **+0.0197** and
**+0.0140**.

The conclusion is untouched: the advantage is still larger on thin-file
applicants, which is the refutation Phase 6 reports. The published contrast was
slightly overstated, 0.0059 against a true 0.0058.

**Fixed** in three documents, with a dated note in `PHASE6.md`, and the figures
are now stored under `challenger_advantage_over_scorecard` in
`reports/inclusion_metrics.json` so they cannot be arrived at by hand.

### 3. The correction to entry 2 repeated the error it was correcting

The first version of that dated note said the contrast was 0.0057. That is the
difference of the two corrected four-decimal figures, which is the same mistake
one level up, committed while writing the sentence that explained the mistake.
The contrast is the difference of the two full-precision advantages, 0.0057756,
which rounds to **0.0058**.

Caught by the same tool on the next run, because 0.0057 matched nothing either.
The derived figure is now stored rather than left to be subtracted, since a
quantity nobody stores will be computed from whatever is printed on the page.

### 4. A band weight one digit out

`PHASE3.md` reported the lowest `EXT_SOURCE_3` band's weight of evidence as
**-1.035**. The fitted value is -1.0344829, which is -1.034. Corrected.

Worth recording for an unglamorous reason: the whole band table was typed into
the document and **no script had ever written it down**. Only the per-variable
information-value totals were stored, so there was nothing for the eleven rows
of that table to be checked against. `src/scorecard.py` now writes
`reports/bands*.csv`, 160 bands across the selected variables.

### 5. A variable count one out

`PHASE3.md` said "54 of 120 variables cleared IV 0.02". The scorecard bins 121
columns. Corrected, and the count is now stored as `n_columns_binned`.

### 6. A query that carried the Phase 6 premise and was in no pipeline

Phase 6's entire hypothesis rests on in-house history being available to
thin-file applicants where bureau history is not: **94.4%** against **94.7%**,
quoted in the audit, in `PHASE6.md` and in the docstring of `src/features.py`.

Those figures come from `sql/06_in_house_history.sql`, and **no script in the
project ran it**. It was not in `src/audit.py`'s query list. The numbers were
correct, and nothing reproduced them. A reader running the pipeline would have
had no way to arrive at the figure the section's argument depends on.

**Fixed.** The query is in the audit list, and `src/audit.py` now writes every
query result to `reports/audit_metrics.json`.

The same sweep found five other headline figures with no store at all: the
43.8% external-score share of the challenger's gain, the pre-sign-drop AUC of
0.7446 that the cost-of-explainability sentence rests on, the 8.07% overall
default rate, the raw column count, and the 1.46x and 1.68x disparity ratios
that carry Phase 6's argument about harm. All five are now written by the code
that computes them.

---

## Caught by deliberately testing a premise against the data

### 7. A feature built on a premise that was false

`MIT_ENQUIRIES` was created to help thin-file applicants, on the reasoning that
making a credit-bureau enquiry does not require the subject to have a credit
record. The `AMT_REQ_CREDIT_BUREAU_*` fields turn out to be bureau-derived:
present for **5.7%** of thin-file applicants against **100%** of thick-file
ones, almost exactly the pattern of the external scores the project was trying
to work around. It was another bureau signal wearing a different name.

Excluded, with the reasoning recorded in `src/features.py`. **Now guarded**:
`checks.coverage_parity()` refuses any `MIT_` feature whose coverage collapses
on the cohort it was built for, and `src/features.py` then requires that guard
to reject the excluded field, so a check nobody has watched fail cannot pass
vacuously.

### 8. A prediction that was refuted

Phase 4 predicted the challenger's advantage would shrink or vanish on
thin-file applicants, reasoning that 43.8% of its gain comes from external
scores those applicants lack. It grew. See entry 2 for the corrected figures.

Recorded because a project that only reports its confirmed predictions is not
reporting its predictions. The explanation offered, that gradient boosting finds
signal in the remaining columns and finds relatively more of it where the
external scores are absent, is an interpretation of a refutation and is labelled
as one.

---

## Caught by reading the repository as a stranger would

### 9. A cohort size four points too high

The secondary thin-file cohort was reported as **41.2%** of the book. It is
**37.6%**. The wrong figure was the distribution over all of `bureau.csv`,
which carries applicants belonging to `application_test`, rather than over
`application_train` where the model is fitted. Both frames load without
complaint; only the row count tells them apart. `checks.rows()` now anchors a
count to the table it is counted over.

### 10. A header that outlived its own section

`PHASE6.md`'s header still read "two of three sub-tests complete" after the
third had been run and written up directly below it. Found while answering the
question "is everything corrected", which is the only reason it was found at
all.

The commonest documentation fault there is: the body was updated and the summary
at the top was not. `src/reconcile.py` catches the numeric half of this class
automatically.

### 11. A missing phase document

Every completed phase has a document except Phase 1, which is covered by
`PHASES.md` and the README. Nothing is missing, but a reader following the
pattern looks for a file that is not there. Still outstanding, and deliberately:
it is a presentation fault, not a correctness one.

---

## Caught by something visibly breaking

### 12. An artefact saved under a name nothing would look for

While fixing an earlier crash I moved a variable called `name`, holding an
output filename, to the top of a function without checking the identifier was
free. It was not: the sign-flip printout loops `for name, coef` and rebound it.
The scorecard saved itself to `models/REGION_POPULATION_RELATIVE`.

The script printed a success line and exited zero, and the model it produced was
perfectly valid under a name nothing would ever read. Nothing detected it except
reading the log carefully.

**Fixed, and guarded.** `src/artefacts.py` holds a `confirm()` that asserts a
written file exists, is non-empty, and sits in the directory it was meant to.
It is wired into every save and was tested against a deliberately wrong
directory.

### 13. Exit codes swallowed by a pipe

Every background run was piped into `tail`. A shell pipeline reports the status
of its last command, and `tail` almost always succeeds, so a Python crash
produced "exit code 0" and a final summary line that looked like a clean finish.

The audit called this only half fixed, correctly: capturing the real status was
a change in how the scripts were being invoked, not anything in the repository.

**Now fixed in the repository.** `src/run_all.py` runs each step as its own
subprocess with no shell and no pipe, reads the return code directly, writes a
sentinel only on a real zero, and refuses to start a step whose prerequisites
have not passed. A crash can no longer be followed by a stage that reads the
previous run's output and reports a number nobody should trust.

**Footnote, and it is not a joke.** This exact fault recurred on 11 November
2026, in the shell command used to launch the new runner. `run_all.py` correctly
reported that `inclusion.py` had exited 1 and wrote no sentinel; the surrounding
shell invocation ended with a `tail`, and reported exit 0. The repository's half
of the fix worked. The human half failed again within the hour.

---

## Declared unverified, then verified

### 14. A comparison that was carried from memory

`PHASE3.md` reported that the competition's winning scores were "around 0.80",
and the document said in bold that the comparison was from memory and had to be
checked against the public leaderboard before it appeared in the README.

Checked on 11 November 2026. It holds: second place scored **0.80561** on the
private leaderboard, a solution ranked 17th of 7,198 scored **0.80265**, and a
published fifth-place write-up puts itself within a tenth of a percentage point
of the leader. The claim is now sourced rather than remembered.

Recorded because declaring a claim unverified, in the document, where it can be
found later, is the practice this file is about. The error would have been
publishing it without the note.

---

## What this record does not cover

It does not cover errors nobody has found. Entries 1 through 6 were all found on
one afternoon by a tool that did not exist that morning, in a repository that had
already been audited once and declared sound, so the honest reading of this file
is that it is incomplete and that the way to extend it is to build the next
check rather than to read more carefully.

It also does not establish that any figure is in the right sentence. A median
quoted correctly and described as a mean reconciles perfectly and is still
false. `src/reconcile.py` narrows what a person has to read. It does not replace
the reading.

Related ledgers. The three public ones:

- [`related-party-lending-network`](https://github.com/SamuelAtokwamebaah/related-party-lending-network/blob/main/docs/verification.md)
- [`ghana-banking-collapse`](https://github.com/SamuelAtokwamebaah/ghana-banking-collapse/blob/main/docs/verification.md)
- [`microfinance-fraud-detection`](https://github.com/SamuelAtokwamebaah/microfinance-fraud-detection/blob/main/docs/verification.md)

And `act-930-resolution-timelines`, which is private while the work in it is unfinished.

