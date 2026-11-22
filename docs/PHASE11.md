# Phase 11: the clean clone

**State: complete.**

```
git clone <this repository> into an empty directory
place the Kaggle CSVs as docs/GETTING-THE-DATA.md describes
python src/run_all.py        # every step, from the raw CSVs
python src/reconcile.py      # every figure in every document
```

---

## The gate, and why it is the last one

The gate for this phase is zero unexplained mismatches: every figure published
in the README, the dashboard and the phase documents re-derived from a fresh
checkout, with nothing carried across from here.

It is the last gate because it is the only one that tests the claim the other
ten rest on. Every check in this project runs inside this working tree, and
this working tree has accumulated eleven weeks of state that a reader's will
not have: artefacts built by hand before the runner existed, a virtual
environment assembled as dependencies were needed, files written by steps that
were later rewritten. A check that runs inside that state can only tell you the
state is self-consistent.

**Exact equality is the standard, not a tolerance.** The split is pinned, every
seed is pinned, and after entry 1 of [verification.md](verification.md) the row
order is pinned too, so a deterministic pipeline on the same inputs has no
licence to move at all. A tolerance here would be a way of not noticing.

## How it was run

A clone into a new empty directory outside this tree. The data is not
committed and is not redistributable, so the Kaggle CSVs were placed by hand,
following the download guide exactly rather than following what this machine
already had.

Before the pipeline touched anything, the clone's `reports/` directory was
copied out. That snapshot is what the repository *claims*; what the pipeline
then wrote into `reports/` is what the code *produces*. The comparison is
between those two, file by file, flattening every JSON document to a path and
a scalar so a difference is reported as a named figure rather than as a changed
file. Binaries were excluded, since the arrays are not committed and the chart
image carries timestamps.

`run_all.py` was then run from the top with no `--accept-existing` and no
`--start-at`. All 15 steps, in order, each as its own subprocess. <!-- reconcile-allow: the number of steps in src/run_all.py, read from the runner rather than computed by it -->

## What it found

**Four defects, in three entries of the ledger.** Each one is written up in
full there, with what it would have cost and what now checks it.

**[Entry 19](verification.md#19-the-pipelines-first-step-had-never-once-been-run-by-the-runner):
the first step had never once been run by the runner.** `python src/run_all.py`
stopped on the first command with `ModuleNotFoundError`, because the runner
launches each step in isolated mode and `to_parquet.py` imported a sibling
without the `sys.path` line its siblings all carry. The headline command in the
README could not work on any machine but this one. A convenience flag had been
marking that step as finished on every run.

**[Entry 20](verification.md#20-the-download-guide-omitted-a-file-the-pipeline-requires):
the download guide omitted a file the pipeline requires.** It was correct when
written and was never revisited after Phase 6 began using a fourth data file.
It is also the one document exempted from the automated figure check, for a
reason that still stands. The exemption was right; its consequence had never
been considered.

**[Entry 21](verification.md#21-three-more-orders-that-were-never-fixed-eleven-weeks-after-entry-1):
three more unpinned orders, eleven weeks after entry 1.** A tie in an
`ORDER BY` that looked fixed, ten rows joined with `UNION ALL` and never
ordered, and a `string_agg` whose values were concatenated in no fixed order.
All three in `sql/`, none of them reachable by any check this project had,
because a document and the store behind it move together.

Entries 19 and 20 were found in the first four minutes. Entry 21 took a full
run and a comparison, and is the reason this phase is worth the cost of
existing.

## What did not move

<!-- reconcile-allow-begin: these counts come from the one-off clean-clone comparison described above, and no stored file holds them, because the comparison ran against a clone that is not committed and by a script that is not in this repository, which is this phase's own recorded limit -->
Of the 20 stored files compared, 18 reproduced byte-for-byte on the first
attempt, before any fix. **No model figure moved.** Every AUC, every bootstrap
interval, every loss figure, every band, every cohort, every cutoff on the
policy curve came back identical. What moved was an audit table, in the one
document whose purpose is to show that the data was checked, and one value in
it would have read as a failed check while being correct.

After the three ordering fixes, the clone reproduces all 20 exactly.

`reconcile.py` was then run **inside the clone**, against stores the clone had
generated itself rather than the ones in this tree: 1,458 figures confirmed, 39
allowed with a stated reason, 72 excused by an inline marker, nothing
unaccounted for.
<!-- reconcile-allow-end -->

## What this phase does not prove

**The comparison is the one check in this project a reader cannot re-run.** The
script that performed it was written for a clone that no longer needs to exist
and is not committed. Every other check here is in `src/` and runs on demand;
this one is a record of something that happened. That is recorded rather than
fixed, and it is the honest limit of the phase.

**Reproducible here is not portable.** The clone ran on the same machine, the
same Python, the same operating system and the same wheel versions as this
tree. Nothing in this phase tests a different platform, and floating-point
results from a different BLAS would not be expected to match to the last digit.

**The excluded files are outside the gate.** The arrays in `reports/*.npy` are
not committed and the calibration chart is a PNG carrying timestamps, so
neither was compared. The chart is regenerated from a store that was compared,
which is a reason to expect it to be right rather than evidence that it is.

**The Power BI model is excluded by its own limit**, recorded in
[PHASE9.md](PHASE9.md): its queries hold absolute paths to this machine, so it
cannot refresh on another one without being repointed. That part of the project
is closed rather than carried further.

## What a reader should take from it

That the three defects this phase found were all invisible to a project that
had spent eleven weeks checking itself, and were invisible in the same way.
Entry 19 was hidden by a flag that marked work as done without doing it. Entry
20 was hidden in the gap left by an exemption that was correctly granted and
never revisited. Entry 21 was hidden because the document and the store behind
it moved together, so the tool built to catch figures that stop matching had
nothing to compare.

None of the three is a modelling error, and none of them would have been found
by thinking harder. They were found by running the thing from nothing.

A fix applied at the site of a defect is not a fix applied to its class, and
the difference is invisible until something re-runs from nothing.
