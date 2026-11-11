# Audit, Phases 1 to 6

> **Figures superseded, 11 November 2026.** `src/prepare.py` had no `ORDER BY`,
> so the loader's row order varied between runs and the train/test split moved
> with it despite the fixed seed. The order is now pinned and the pipeline has
> been rebuilt, which changed every measured figure in this document. The
> authoritative values are the ones in `reports/`; run `python src/reconcile.py`
> for the list of figures in this file that have not yet been restated from
> them. The defect, and why a fixed seed was not enough, is entry 1 of
> [docs/verification.md](verification.md).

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
advantage would shrink on thin-file applicants, because 43.8% of its gain comes
from the external scores they lack. It grew instead, +0.0197 against +0.0140.
The document now says so.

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

**One unverified claim.** `PHASE3.md` states the competition's winning scores
were around 0.80. That is from memory. It must be checked against the public
leaderboard before it appears in the README, and it is marked as such in the
document.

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

**Reproducibility.** Every source of randomness is pinned: the train/test split,
the logistic fit, LightGBM's parameters, LightGBM's early-stopping split, and
the bootstrap generator. All to seed 42.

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
not demonstrated rather than as small effects. That discipline is what showed
the discrimination gap exists only at zero bureau records and disappears under
the wider definition.

## The claims this project currently makes

Each of these is reproduced by a named script, and none is typed by hand.

| claim | value | produced by |
|---|---|---|
| `EXT_SOURCE_3` missing, thin vs thick | 96.9% vs 6.9% | `sql/01_thin_file_hinge.sql` |
| external scores' share of challenger gain | 43.8% | `src/challenger.py` |
| scorecard test AUC | 0.7435 | `src/scorecard.py` |
| challenger test AUC | 0.7579 | `src/challenger.py` |
| good thin-file borrowers refused | 11.0% vs 7.5% | `src/inclusion.py` |
| bad borrowers caught, thin vs thick | 32.7% vs 32.5% | `src/inclusion.py` |
| AUC gap, primary definition | +0.0458 [+0.0266, +0.0659] | `src/inclusion.py` |
| AUC gap, secondary definition | +0.0080 [-0.0057, +0.0223] | `src/inclusion.py` |
| in-house history coverage | 94.4% vs 94.7% | `sql/06_in_house_history.sql` |

## Verdict

The work holds. Three of the five errors were found by checking rather than by
something breaking, which is the right ratio, and the two that were not would
both have been caught by assertions the project does not yet have.

The most valuable output so far is a negative one: three reasonable remedies for
the thin-file gap were tested and none closed it.
