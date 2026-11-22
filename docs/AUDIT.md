# Audit, Phases 1 to 6

> **Restated 22 November 2026.** `src/prepare.py` had no `ORDER BY`, so the
> loader's row order varied between runs and the train/test split moved with it
> despite the fixed seed. The order is now pinned, the pipeline has been
> rebuilt, and the measured figures in this document have been regenerated from
> `reports/` by `python src/figures.py`.
>
> This audit declared reproducibility sound and it was not. That is the single
> most useful thing it got wrong, it is recorded as entry 1 of
> [docs/verification.md](verification.md), and the section below headed "what
> holds up" has been corrected rather than quietly left standing.

Carried out 8 October 2026, before the project goes any further. This is not
Phase 11, which re-runs everything from a clean clone. This is an interim check
on what has been claimed so far and whether the repository supports it.

---

## Errors found and corrected

Five, all now fixed in the documents rather than in my memory of them.

**1. A cohort size quoted 4 points too high.** The secondary thin-file cohort was
reported as 41.2% of the book. It is **37.6%**. <!-- reconcile-allow: 41.2% is the superseded figure, recorded here because this document's job is to record it -->
The wrong figure came from the
distribution over all of `bureau.csv`, which includes applicants belonging to
`application_test`, rather than over `application_train` where the model is
fitted. Corrected in `PHASE2.md`, with a note saying what was wrong.

**2. A prediction that was refuted.** `PHASE4.md` predicted the challenger's
advantage would shrink on thin-file applicants, because the external scores they
lack supply 38.58% of its gain. It grew instead, +0.0199 against +0.0141. The
document now says so.

**3. A feature built on a false premise.** `MIT_ENQUIRIES` was created on the
reasoning that a bureau enquiry does not require the subject to have a credit
record. `AMT_REQ_CREDIT_BUREAU_*` turns out to be bureau-derived and is present
for 5.7% of thin-file applicants against 100% of thick-file ones. Excluded from
the mitigation set, with the reasoning recorded in `src/features.py`.

**4. An artefact saved under the wrong name.** Fixing an earlier crash, I moved a
variable called `name` to the top of a function without checking the identifier
was free. It was not: the sign-flip printout loops over `for name, coef`, which
rebound it. The model saved to `models/REGION_POPULATION_RELATIVE`. Fixed by
renaming the loop variable.

**5. Exit codes masked by a pipe.** Every background run was piped into `tail`,
and a pipeline reports the status of its last command. A Python crash produced
"exit code 0" and a summary line that looked like success.

This one is only **partly** fixed. Runs now capture the real status, but that is
a change in how the scripts are invoked, not in the repository. Nothing here
stops it recurring. The artefact guard above is the durable half of the fix: a
masked exit code no longer matters as much if the script itself refuses to claim
an output it did not produce.

The last two are the ones that matter, because neither announces itself. A
script that reports success without producing its artefact is worse than one
that fails loudly.

## Still outstanding

**~~One unverified claim.~~ CHECKED 11 November.** `PHASE3.md` stated the
competition's winning scores were around 0.80 and said in bold that the figure
was from memory. It was checked against the public leaderboard and it holds.
`PHASE3.md` now carries the source, and entry 14 of
[verification.md](verification.md) records the check.

**No `docs/PHASE1.md`.** Every other completed phase has one. Phase 1 is covered
by `PHASES.md` and the README instead, so nothing is missing, but a reader
following the pattern will look for a file that is not there.

**~~No artefact assertions.~~ FIXED 8 October.** `src/artefacts.py` now holds a
`confirm()` guard that asserts a written file exists, is non-empty, and sits in
the directory it was meant to. It is wired into every save in `scorecard.py`,
`challenger.py` and `to_parquet.py`. The guard was tested against a deliberately
wrong directory and fires.

**A sixth error, found while answering "is everything corrected".** The header of
`PHASE6.md` still read "two of three sub-tests complete" after the third had
been run and written up directly below it. Corrected. Worth recording because it
is the commonest kind of documentation fault: the body was updated and the
summary at the top was not.

## What holds up

**~~Reproducibility.~~ THIS WAS WRONG. Corrected 11 November.** Every source of
randomness was pinned to seed 42, as this section said: the train/test split,
the logistic fit, LightGBM's parameters, LightGBM's early-stopping split and the
bootstrap generator. It was not enough. The loader's DuckDB query carried no
`ORDER BY`, so the row order varied between runs, and `random_state=42` pins
which *positions* are held out rather than which rows. The split moved whenever
the order did.

The order is now pinned by `ORDER BY a.SK_ID_CURR` and anchored by
`checks.row_order()`, which fingerprints the identifier sequence and stops the
run if it changes. Entry 1 of [docs/verification.md](verification.md) has the
full account. **A fixed seed is not reproducibility. A fixed seed acting on a
pinned input order is.**

**Data hygiene.** No data file is tracked, under a repository that now holds
1.5 GB of Kaggle data. Checked directly against the index rather than trusting
the gitignore.

**Documentation.** Every relative link in every document resolves to a file that
exists. That took two gitignore corrections to achieve, because published result
tables and figures were initially excluded along with working data.

**Leakage discipline.** The split happens once, in `prepare.py`. Binning is
fitted on train only. Early stopping uses a slice carved from train, never the
test set. The cohort flags are excluded from every feature set, so no model is
told who is thin-file before being asked whether it treats them differently.

**Statistical care.** Every cohort difference carries a bootstrap 95% interval
over 1,000 resamples, and differences whose interval spans zero are reported as
not demonstrated rather than as small effects.

This section used to add that the discipline "showed the discrimination gap
exists only at zero bureau records and disappears under the wider definition".
On the pinned row order it does not. The secondary gap is +0.0281 with an
interval excluding zero, so the gap survives the wider definition and the
finding is a gradient rather than a cliff. The discipline was sound; the
conclusion it was credited with was an artefact of the unpinned split. See
[PHASE6.md](PHASE6.md) and entry 15 of [verification.md](verification.md).

## The claims this project currently makes

Each of these is reproduced by a named script, and none is typed by hand.

| claim | value | produced by |
|---|---|---|
| `EXT_SOURCE_3` missing, thin vs thick | 96.9% vs 6.9% | `sql/01_thin_file_hinge.sql` |
| external scores' share of challenger gain | 38.58% | `src/challenger.py` |
| scorecard test AUC | 0.7442 | `src/scorecard.py` |
| challenger test AUC | 0.7590 | `src/challenger.py` |
| good thin-file borrowers refused | 10.7% vs 7.6% | `src/inclusion.py` |
| bad borrowers caught, thin vs thick | 34.3% vs 31.5% | `src/inclusion.py` |
| AUC gap, primary definition | +0.0371 [+0.0181, +0.0574] | `src/inclusion.py` |
| AUC gap, secondary definition | +0.0281 [+0.0134, +0.0432] | `src/inclusion.py` |
| in-house history coverage | 94.4% vs 94.7% | `sql/06_in_house_history.sql` |

This table is generated by `python src/figures.py audit_claims`, so it cannot
drift from the stores again.

## Verdict

The work holds, with one correction that this audit itself should have caught.
Three of the five errors were found by checking rather than by something
breaking, which is the right ratio, and the two that were not would both have
been caught by assertions the project did not yet have.

What this audit missed was larger than what it found. It declared
reproducibility sound on the strength of a pinned seed, and a month later an
unpinned row order turned out to have been moving the split and every figure
with it. An audit that checks the claims a project makes about itself, but not
the premises under them, finds the small errors and passes the big one.

The most valuable output so far is still a negative one: three reasonable
remedies for the thin-file gap were tested and none closed it.
