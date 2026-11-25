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

The tally, at 25 November 2026:

| caught by | entries |
|---|---:|
| an automated reconciliation of documents against stored outputs | 6 |
| deliberately testing a premise against the data | 3 |
| reading the repository as a stranger would | 3 |
| something visibly breaking | 2 |
| a claim declared unverified, then verified | 1 |
| restating the documents from the stores after a fix | 2 |
| computing the same quantity in a second unit | 1 |
| rebuilding from a clean clone | 3 |
| asking what a passing check had proved | 1 |

The ratio is the point. Seventeen of twenty-two were found by checking rather
than by anything failing, and the five that were not would each have been caught
by a check the project did not have at the time.

> **The row above reading 2 for "something visibly breaking" read 1 until
> 22 November 2026, while two entries sat under that heading.** A table of
> counts, in a document whose subject is figures that stop matching what they
> count, miscounted itself for eleven days. It was found by adding the column
> up. There is no tooling for this one: `src/reconcile.py` checks a figure
> against a store, and no store holds the shape of this file.

---

## Caught by reconciling the documents against the stored outputs

`src/reconcile.py` reads every number out of every markdown document and every
number out of `reports/*.json` and `reports/*.csv`, and reports any figure in
the prose that no generated file can account for. It was written on 11 November
2026 in response to the errors in the sections below, all of which were a
documented figure that had quietly stopped matching the code.

<!-- reconcile-allow-begin: a count of what one run of the tool reported is a fact about that run, and no store holds it -->
On its first run it reported 218 unaccounted numbers, and on the run that
followed the restatement of 22 November it reported none.
<!-- reconcile-allow-end -->

It found the following.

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

<!-- reconcile-allow-begin: the two AUCs and the two counts here are what the unpinned split produced on 11 November, which is the evidence for this entry and will never match a store again -->
`train_test_split(random_state=42)` pins which **positions** are held out. It
does not pin which rows. Feed it a differently ordered frame and it selects
different applicants, so the split moved whenever the ordering did, and every
figure in the project moved with it. Two runs on 11 November gave scorecard
test AUCs of **0.7435** and **0.7412**, and dropped a different number of
sign-flipped features, four against five.
<!-- reconcile-allow-end -->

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
that disturbs the order stops the run instead of moving the results.

The pipeline was rebuilt on the pinned order the same day. The documents were
**not** restated until 22 November, and for those eleven days each carried a
notice saying its figures were superseded. They now carry generated tables
instead: `src/figures.py` holds one function per table in `docs/`, reads
`reports/`, and prints the markdown, so a restatement after a re-run is a copy
rather than a transcription. What the restatement then found is entries 15
and 16.

**The lesson, stated plainly.** A fixed seed is not reproducibility. A fixed
seed acting on a pinned input order is. The project said the first and believed
it had the second.

### 2. A published pair of figures that was rounded, then differenced

<!-- reconcile-allow-begin: every figure in this entry is a superseded value from the unpinned split, quoted because the entry is the record of it -->
Phases 4 and 6 and the audit all reported the challenger's advantage over the
scorecard as **+0.0198** on thin-file applicants against **+0.0139** on
thick-file ones. That pair is what you get by rounding each AUC to four decimal
places and subtracting. Rounding the difference instead gives **+0.0197** and
**+0.0140**.

The conclusion is untouched: the advantage is still larger on thin-file
applicants, which is the refutation Phase 6 reports. The published contrast was
slightly overstated, 0.0059 against a true 0.0058.
<!-- reconcile-allow-end -->

**Fixed** in three documents, with a dated note in `PHASE6.md`, and the figures
are now stored under `challenger_advantage_over_scorecard` in
`reports/inclusion_metrics.json` so they cannot be arrived at by hand.

### 3. The correction to entry 2 repeated the error it was correcting

<!-- reconcile-allow-begin: the contrasts here belong to the unpinned split and are quoted as the record of the fault -->
The first version of that dated note said the contrast was 0.0057. That is the
difference of the two corrected four-decimal figures, which is the same mistake
one level up, committed while writing the sentence that explained the mistake.
The contrast is the difference of the two full-precision advantages, 0.0057756,
which rounds to **0.0058**.
<!-- reconcile-allow-end -->

Caught by the same tool on the next run, because 0.0057 matched nothing either.
The derived figure is now stored rather than left to be subtracted, since a
quantity nobody stores will be computed from whatever is printed on the page.

### 4. A band weight one digit out

<!-- reconcile-allow-begin: both weights are from the unpinned split; the band's weight on the pinned order is -1.041 and is in reports/bands.csv -->
`PHASE3.md` reported the lowest `EXT_SOURCE_3` band's weight of evidence as
**-1.035**. The fitted value was -1.0344829, which is -1.034. Corrected.
<!-- reconcile-allow-end -->

Worth recording for an unglamorous reason: the whole band table was typed into
the document and **no script had ever written it down**. Only the per-variable
information-value totals were stored, so there was nothing for the eleven rows
of that table to be checked against. `src/scorecard.py` now writes
`reports/bands*.csv`, which on the pinned order is 158 bands across the 20
selected variables.

### 5. A variable count one out

<!-- reconcile-allow-begin: the quoted sentence is the error itself, so its figures are the evidence -->
`PHASE3.md` said "54 of 120 variables cleared IV 0.02". The scorecard bins 121
columns. Corrected, and the count is now stored as `n_columns_binned`.
<!-- reconcile-allow-end -->

On the pinned order the sentence reads 53 of 121, because one variable now
falls just under the threshold. Both halves of it are read from the stores.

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

<!-- reconcile-allow-begin: these are the values those figures held under the unpinned split, listed to show what had no store; the pinned-order values are in reports/ -->
The same sweep found five other headline figures with no store at all: the
43.8% external-score share of the challenger's gain, the pre-sign-drop AUC of
0.7446 that the cost-of-explainability sentence rests on, the 8.07% overall
default rate, the raw column count, and the 1.46x and 1.68x disparity ratios
that carry Phase 6's argument about harm. All five are now written by the code
that computes them.
<!-- reconcile-allow-end -->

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

<!-- reconcile-allow-begin: 43.8% is the share the unpinned split produced; on the pinned order it is 38.58% and is stored as ext_source_gain_share_pct -->
Phase 4 predicted the challenger's advantage would shrink or vanish on
thin-file applicants, reasoning that 43.8% of its gain comes from external
scores those applicants lack. It grew. See entry 2 for the corrected figures.
<!-- reconcile-allow-end -->

Recorded because a project that only reports its confirmed predictions is not
reporting its predictions. The explanation offered, that gradient boosting finds
signal in the remaining columns and finds relatively more of it where the
external scores are absent, is an interpretation of a refutation and is labelled
as one.

---

### 18. An interpretation that was a tenth right

`docs/PHASE7.md` found that 89.3% of the book's under-pricing is the defaulters
inside a score band carrying larger loans than the band's average. Looking for
the mechanism, a draft of that section read two coefficients, `AMT_GOODS_PRICE`
at -0.6439 and `AMT_CREDIT` at +0.1834, and offered loan-to-value: the part of
the credit the purchase does not cover. It is a plausible story, it is an
ordinary credit risk factor, and it was written as the explanation.

It was two coefficient signs. Tested on 22 November 2026, before the document
was published, splitting each score band by the ratio of the two amounts removes
**9.3%** of the composition term. Permuting the same labels removes a median of
0.0%, so 9.3% is real rather than an artefact of cutting finer cells. Splitting
by exposure itself removes 90.3%. The mechanism is loan size conditional on
score. Loan-to-value is a tenth of it.

**What the test found instead was worth more than what it refuted.** Within a
score band, default rates run 7.09%, 7.51% and 9.62% across terciles of that
ratio, and the defaulters carry the higher ratio in 10 of the 10 bands. So
`AMT_CREDIT` was carrying real conditional risk when sign discipline dropped it,
which `docs/PHASE3.md` had called small enough to be noise. The test refuted the
claim it was built to check and established a different one.

**What it would have cost.** A confident causal story in a published document,
wrong by a factor of ten, sitting under a set of figures that are all correct.
`src/reconcile.py` would have passed it without comment, because every number in
the paragraph was right. Only the sentence joining them was wrong.

**The lesson.** This project's rule is that no number appears in a document
which the code does not produce. The rule has a gap, and this entry is what the
gap looks like: a mechanism is not a number. An explanation assembled from
correct figures needs its own test, and the test needs a null, because the
obvious version of this one would have "confirmed" loan-to-value by cutting
finer cells and reporting that the term went down.

## Caught by reading the repository as a stranger would

### 9. A cohort size four points too high

<!-- reconcile-allow-begin: 41.2% is the figure that was wrong, which is the subject of the entry -->
The secondary thin-file cohort was reported as **41.2%** of the book. It is
**37.6%**.
<!-- reconcile-allow-end -->
The wrong figure was the distribution over all of `bureau.csv`,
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

## Caught by restating the documents from the stores after a fix

The row order was pinned on 11 November and the pipeline rebuilt the same day.
Restating the documents from the rebuilt stores took until 22 November, and the
gap between those two dates is where these two entries were found. Pinning the
order was treated at the time as a correctness fix whose cost was a batch of
figures needing retyping. It was not. It changed what the project concludes.

### 15. The defect in entry 1 moved three findings, not only the figures

Entry 1 says "every figure in the project moved with it", which is true and is
not the whole of it. Three claims in `docs/PHASE6.md` did not survive the
pinned order, and one of them was that phase's headline.

**The headline sharpener is gone.** Phase 6 led with "at the same cutoff, the
<!-- reconcile-allow-begin: the detection rates quoted here are the superseded pair, which is what this entry exists to record -->
model declines 46% more good thin-file borrowers while catching exactly the same
share of bad ones", on detection rates of 32.7% and 32.5%. On the pinned order
those rates are 34.3% and 31.5%. They are not the same number, and a 2.7 point
difference is not a rounding artefact.
<!-- reconcile-allow-end -->
The cohort is simply further up the risk scale, so a fixed cutoff refuses more
of its good borrowers *and* catches more of its bad ones. The harm claim now
rests on the discrimination gap and the 1.40x refusal ratio instead, which is a
sounder place for it and a less quotable one.

**The sharp line was not a line.** The robustness check had reported the gap as
confined to applicants with literally zero bureau records, vanishing when the
definition widened to two or fewer, interval spanning zero. On the pinned order
the secondary gap is +0.0281 with an interval of [+0.0134, +0.0432], and the
challenger's is +0.0172 excluding zero as well. The finding is a gradient, not a
cliff, and it is a **broader** claim than the one it replaces: the secondary
cohort is 23,100 applicants of the test book against 8,776.

**A credited improvement was not one.** The third sub-test reported that the
alternative features roughly halved thin-file calibration error, 0.56pp to
0.30pp, and said Phase 7 would benefit. On the pinned order they move it from
0.76pp to 0.77pp. There is no gain to carry into Phase 7, and the sentence
promising one is withdrawn.

**What it would have cost.** Two of these three ran in the project's favour. The
gradient covers more applicants than the cliff did, and dropping an overstated
headline for a sounder argument is a gain. That is the uncomfortable part: had
the restatement never happened, the published project would have carried one
claim that was too strong, one that was too narrow, and one that was simply
false, and nothing in the repository would have contradicted any of them.
`reports/` held the right numbers the whole time. No tool compares a document's
*argument* to a store, and `src/reconcile.py` says as much about itself at the
foot of this file.

**The lesson, stated plainly.** A correctness fix that moves every figure has to
be followed by rereading every conclusion those figures supported. Regenerating
the numbers is the easy half and it is the half that looks like the work.

### 16. A variable selection decided by 0.000015 of information value

`PHASE3.md` reported `FLAG_EMP_PHONE` as the worst sign-flipped weight. On the
pinned order the offender is `FLAG_NOT_EMPLOYED`. That is not a rename. Both
columns exist, both reached the selection stage, and they are near duplicates:
`FLAG_NOT_EMPLOYED` is the flag Phase 2 added for the `DAYS_EMPLOYED` sentinel
of 365,243 days, which coincides with `FLAG_EMP_PHONE = 0`.

Their information values, in `reports/information_value.csv`, are 0.033586 and
0.033571. The correlation filter keeps whichever is stronger and discards the
other, and the margin deciding it is **0.000015**. A margin that small is not a
property of the variables. It is noise in the split, which is exactly what the
unpinned row order was varying.

**What it would have cost.** Nothing, here, and that is the only reason this is
an exposure rather than an error: the survivor of the near-tie was dropped for a
positive coefficient both times, so the final model is unaffected either way.
The exposure is that a documented model composition can change between runs
without any figure in the document being wrong, which no amount of checking
figures against stores would catch.

**Not fixed, and deliberately.** Breaking a near-tie by name order would make
the selection stable and arbitrary at the same time, and hide the fragility
rather than record it. The pinned row order already makes the outcome
reproducible. This entry is the record that it is reproducible rather than
robust, and `src/figures.py` prints the selection funnel so the composition is
read from the stores rather than remembered.

---

## Caught by computing the same quantity in a second unit

### 17. A calibration table in percentage points could not see the money

`docs/PHASE5.md` reported the scorecard as well calibrated and was right to. Its
mean absolute band gap is 0.26pp and nothing in its range is out by more than
0.83pp. On the strength of that it predicted what Phase 7 would find: the
riskiest band understates risk by about 3% in relative terms, so expected loss
would come out low by roughly that much where the money is concentrated.

Phase 7 computed it in currency instead of in percentage points. The whole book
is under-priced by **6.2%**, 1,176.4m expected against 1,248.9m realised, which
is outside a bootstrap interval on the realised figure and so is not sampling
noise. Band 10 is out by 8.2%, not 3%. Every one of the ten bands under-prices,
including the six whose predicted rate is too **high**.

The cause is a mechanism a calibration table has no way to express. Expected loss
multiplies each applicant's PD by that applicant's own exposure, so it is
sensitive to which borrowers inside a band default, not only how many.
`src/business.py` splits the shortfall three ways: the rate being wrong, which is
all a calibration table measures, is **5.1%** of it, and the defaulters inside a
band carrying larger loans is **89.3%**.

Across the whole book the defaulters borrowed less than the non-defaulters, a
ratio of 0.9298, which is the association the scorecard already holds through
`AMT_GOODS_PRICE`. Inside a score band the relationship reverses, in 9 of the 10
bands. Both are true, and only the second one costs money.

**What it would have cost.** A loss forecast 6.2% light, published with a
calibration table that appeared to vouch for it. Nothing in `reports/`
contradicted it, because until Phase 7 ran nothing in `reports/` was denominated
in money. `src/reconcile.py` could not have found this: the predicted figure and
the table it rested on were both correct.

**The lesson.** A metric that passes is evidence about the question it asks, and
the unit a figure is measured in is part of that question. Phase 5's calibration
was good calibration. It was good calibration of counts, and the decision it
feeds is denominated in currency. Computing the same quantity a second way, in
the unit the decision actually uses, found what a correct check could not.

## Caught by rebuilding from a clean clone

Phase 11 is a fresh clone, the full pipeline from the raw Kaggle CSVs, and
every published figure re-derived from it. It exists because this working tree
has accumulated eleven weeks of state that a reader's will not have, and
because every check above runs inside that state.

It found two defects in the first four minutes, and neither could have been
found any other way.

### 19. The pipeline's first step had never once been run by the runner

`python src/run_all.py` on a clean clone stops immediately:

    ModuleNotFoundError: No module named 'artefacts'

`src/run_all.py` launches each step as `python -I`, and **isolated mode leaves
the script's own directory out of `sys.path`**. Every module in `src/` that
imports a sibling carries a `sys.path.insert` line for exactly this reason.
`to_parquet.py` imported `artefacts` without one.

So the headline command in the README, the one a reader runs first, could not
work on any machine but this one.

**Why nobody noticed, which is the part worth keeping.** `run_all.py` has a
`--accept-existing` flag, added so that a tree built before the runner existed
would not have to rebuild 1.5 GB of parquet to earn its sentinels. It writes a
sentinel for every artefact already on disk and says plainly that it is
trusting the tree rather than checking it. The sentinel for this step reads:

    "command": "<accepted: data/interim/application_train.parquet>"

**The one step the runner never executed is the one that could not execute.**
The convenience flag did not cause the defect; it hid it, by making the step
look finished every time. A flag that marks work as done without doing it will
eventually mark broken work as done.

**What it would have cost.** Every reader. The repository's own instructions
would have failed at the first command, and the project's claim to
reproducibility rests on that command.

**Fixed** in `src/to_parquet.py`, which now carries the same `sys.path.insert`
as its siblings, with the reason beside it.

### 20. The download guide omitted a file the pipeline requires

`docs/GETTING-THE-DATA.md` tells a reader to extract three data files and a
field dictionary. `src/to_parquet.py` requires four data files. The missing one
is `previous_application.csv`, which at **405 MB** is the largest of them.

It was correct when written. At Phase 1 the file genuinely was unused, and the
guide said so twice: once in the extract command and once in a list of files
that are "not used by default". Phase 6 then added `src/features.py`, which
builds the in-house behaviour features from exactly that file, and
`sql/06_in_house_history.sql` alongside it. The guide was never revisited.

A reader following it exactly would extract four files, run the pipeline, and
have it stop on the fifth.

**Where it was hiding.** `src/reconcile.py` carries a `SKIP_DOCS` list, and
this document is the only entry in it. The reason is sound: its numbers are
file sizes and row counts of a Kaggle download, not figures this project
computes, so checking them against `reports/` would report a mismatch on every
line. **The exemption was right and its consequence was never considered.** The
one document exempted from the automated check is the one that broke the build.

**What it would have cost.** The same as entry 19, and less visibly, because
the failure message names a missing file rather than a defect and a reader
would reasonably assume they had downloaded the data wrong.

**Fixed, and now checked.** The guide lists five files, the table explains what
`previous_application.csv` is for, and the "not used by default" list no longer
names it. `check_download_doc()` in `src/reconcile.py` reads the `FILES` list
out of `to_parquet.py` and fails the run if any name in it is missing from the
guide's extract command. It has been witnessed failing.

**The lesson.** An exemption from a check is a decision to rely on a person,
and it should be recorded as one. The honest form is not to remove the
exemption, whose reason still stands, but to ask what the exemption now leaves
unchecked and to check that instead.

### 21. Three more orders that were never fixed, eleven weeks after entry 1

The clean rebuild produced figures identical to the published ones in every
file but two. `audit_metrics.json` and `reports/phase2-audit.md` did not
reproduce, and the reason was the subject of entry 1 appearing three more times
in a part of the repository nobody had re-read.

**An ORDER BY that does not determine the order.** `sql/04_quality.sql` ends
`ORDER BY rows_affected DESC`, which looks fixed and is not. Its first two
rows report the `DAYS_EMPLOYED` sentinel and `ORGANIZATION_TYPE = 'XNA'`, and
the query's own comment says they mark **the same 55,374 people**. Equal
counts, so the sort is a tie and the engine is free to return them either way.
The rebuild returned them the other way.

**No ORDER BY at all.** `sql/03_integrity.sql` joins ten rows with `UNION ALL`
and never ordered them. It came back in the written order every time anyone
looked, which is not the same as being fixed. It now carries a `seq` column
that states the intended order, and `src/audit.py` drops that column before
storing, so the published output is unchanged.

**An order inside a value.** The same file computed
`string_agg(DISTINCT TARGET::VARCHAR, ', ')`. The order rows are concatenated
in is no more fixed than the order they are returned in. The rebuild produced
**`1, 0`** against an expectation column reading **"must be 0, 1 only"**, so
the figure would have looked like a failed check to anyone reading it, while
being correct.

**What it would have cost.** Less than entry 1 and more than nothing. No model
figure moved: every one of the other eighteen stored files reproduced
byte-for-byte. What moved was an audit table, in a document whose whole purpose
is to show that the data was checked, and one value in it would have read as a
failure.

**The part worth keeping.** Entry 1 was found on 11 November and its lesson was
recorded as pinning the row order. That lesson was applied where the defect was
found, in `src/prepare.py`, and nowhere else. **Three instances of the same
class sat in `sql/` for the eleven weeks that followed**, through an audit, a
restatement, and every run of a tool built specifically to catch figures that
stop matching. None of them could be caught by comparing a document to a store,
because both sides moved together.

A fix applied at the site of a defect is not the same as a fix applied to its
class, and the difference is invisible until something re-runs from nothing.


## Caught by asking what a passing check had proved

### 22. The reconciliation confirmed figures it had no business confirming

Writing [PHASE11.md](PHASE11.md) put a document full of new numbers in front of
`src/reconcile.py`. Every one of them came back CONFIRMED on the first run, and
every one of those confirmations was wrong. `--verbose` names what each matched:

| the figure in the document | what it was reconciled against |
|---|---|
| 15 pipeline steps | a refusal rate in the cutoff table |
| 20 stored files compared | an EXT_SOURCE_2 missingness percentage |
| 18 that reproduced | a `pct_of_book` in the quality audit |
| 1,458 figures confirmed in the clone | a feature-importance share |
| 39 allowed | a band-level rate error in millions |
| 72 marker-excused | a band-level expected loss in millions |

**The mechanism.** `renderings()` offers every stored value at seven precisions
and also multiplies it by 100, because a rate stored as 0.0371 is written as
3.71% in a sentence and both have to reconcile to the same store. The cost of
that generosity is an index dense enough that a small integer finds a partner by
coincidence of digits rather than by provenance. A stored 14.58 renders `1458`.
A stored 0.39 renders `39`. The tool was not matching a figure to its source. It
was confirming that a digit string existed somewhere in `reports/`.

**The second fault, which is the same fault inverted.** `NUMBER` reads numerals.
`README.md` described the ledger as **eighteen entries, thirteen of the
eighteen**, and went on saying it for three entries' worth of drift while every
numeral in the file reconciled cleanly. The one section of the README that is
about figures having been checked contained the only two figures in it that the
checker was structurally unable to read.

**What it would have cost.** The second fault had already cost it: a wrong count
on the front page of the document a reader meets first, in the paragraph
claiming the project checks itself. The first is worse and had cost nothing yet.
It means `confirmed` was weak evidence for any integer small enough to collide,
and a tool that confirms a wrong figure as readily as a right one is not a check,
it is a formality. Every count in this ledger and every phase number in every
document had been passing that way.

**Fixed, in the part that is mechanisable.** Cross-references are now read as
cross-references: `REFERENCE` recognises `Phase 11`, `entry 21` and
`entries 19 and 20`, and the run reports them separately. That is 167 numbers
that are no longer offered to the index at all, which is the largest class that
was exposed to the collision. And `check_ledger_words()` converts the
spelled-out counts in this file and in the README to integers and compares them
with the number of `### n.` headings here, so the drift that started this entry
cannot repeat silently. Both have been witnessed failing.

**Not fixed, and recorded as not fixed.** The collision itself is still there for
any small integer that is a genuine measurement. Requiring a numeral to match at
the full precision it was stored would end it, and would also reject the rounded
prose that `renderings()` exists to accept, so it is a trade rather than a bug to
swat. What has changed is that the behaviour is written down instead of assumed
away.

**The lesson.** A passing check tells you it found no mismatch. It does not tell
you it looked. The difference is invisible from the exit code, and this project
had been reading one as the other for eleven weeks.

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

This ledger covers this project only. The other repositories record their
corrections in their own changelogs and commit history, which is where they
have always been kept.
