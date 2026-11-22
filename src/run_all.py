"""Rebuild everything from the raw download, and refuse to continue after a failure.

WHY THIS EXISTS

Error 5 in docs/AUDIT.md: every background run was piped into `tail`. A shell
pipeline reports the exit status of its last command, and `tail` almost always
succeeds, so a Python crash in the middle of the pipeline produced "exit code 0"
and a final summary line that looked like a clean finish. The audit called that
fix only partly done, because capturing the real status was a change in how the
scripts were being invoked rather than anything in the repository. Nothing here
stopped it recurring.

This is the half that lives in the repository.

Each step runs as its own subprocess with no shell and no pipe, so there is no
pipeline whose status can be swallowed. The return code is read directly. A step
that succeeds writes a sentinel into .state/; a step that fails deletes its own
sentinel and stops the run. A later step refuses to start unless the steps it
depends on have current sentinels, so a crash cannot be followed by a stage that
quietly reads a stale parquet from the last good run and reports a number nobody
should trust.

The two failure modes this makes impossible:

  a step crashes and the run carries on, because the status was hidden
  a step crashes and a later step uses the previous run's output instead

    python src/run_all.py                   # everything, in order
    python src/run_all.py --list            # the plan, without running it
    python src/run_all.py --from prepare    # resume, if the earlier steps passed
    python src/run_all.py --accept-existing # trust a tree built before this file
"""
from __future__ import annotations

from pathlib import Path
import json
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
STATE = ROOT / ".state"

# name, argv after the script, what must have succeeded first, one line of why
STEPS: list[tuple[str, str, list[str], list[str], str]] = [
    ("parquet",   "to_parquet.py", [],            [],
     "CSV to parquet, once, so nothing downstream re-parses 1.5 GB"),
    ("audit",     "audit.py",      ["--write"],   ["parquet"],
     "Phase 2 data audit: sentinels, placeholders, missingness"),
    ("prepare",   "prepare.py",    [],            ["parquet"],
     "treatments, cohort flags, and the one split everything rests on"),
    ("scorecard", "scorecard.py",  [],            ["prepare"],
     "the champion: banded logistic regression you can read"),
    ("noext",     "scorecard.py",  ["--no-ext"],  ["prepare"],
     "the same fit without external scores, for the Phase 6 counterfactual"),
    ("features",  "features.py",   [],            ["prepare"],
     "Phase 6 mitigation features, and the coverage guard that rejects one"),
    ("plus",      "scorecard.py",  ["--plus"],    ["features"],
     "the champion plus the mitigation set"),
    ("challenger", "challenger.py", [],           ["prepare", "scorecard"],
     "LightGBM on 121 raw columns, to price the cost of explainability"),
    ("evaluate",  "evaluate.py",   [],            ["scorecard", "challenger"],
     "discrimination, calibration and stability for both models"),
    ("inclusion", "inclusion.py",  [],            ["scorecard", "noext", "plus", "challenger"],
     "Phase 6: who the models refuse, by cohort, with bootstrap intervals"),
    ("business",  "business.py",   [],            ["scorecard", "challenger"],
     "Phase 7: expected against realised loss, and what each cutoff trades"),
    ("derived",   "figures.py",    ["--write"],   ["evaluate", "inclusion"],
     "every difference the documents quote, written down instead of subtracted"),
    ("limits",    "limits.py",     [],            [],
     "Phase 8: the Bank of Ghana's stated failure causes, against what this "
     "model observes. Depends on no model, only on a pinned input"),
    ("dashboard", "build_dashboard.py", [],       ["evaluate", "inclusion",
                                                   "business", "limits"],
     "Phase 9: docs/index.html, built from the stores and computing nothing"),
    ("powerbi",   "export_powerbi.py", [],        ["evaluate", "inclusion",
                                                   "business", "limits"],
     "the same figures as flat tables, for a reader who works in Power BI"),
]

BY_NAME = {s[0]: s for s in STEPS}


def sentinel(name: str) -> Path:
    return STATE / f"{name}.ok"


def passed(name: str) -> bool:
    return sentinel(name).exists()


def record(name: str, argv: list[str], seconds: float) -> None:
    STATE.mkdir(exist_ok=True)
    sentinel(name).write_text(json.dumps({
        "step": name,
        "command": " ".join(argv),
        "finished": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "seconds": round(seconds, 1),
    }, indent=2) + "\n", encoding="utf-8")


def run(name: str, script: str, extra: list[str]) -> bool:
    """Run one step. Return True only on a real exit code of zero."""
    argv = [sys.executable, "-I", str(SRC / script), *extra]
    shown = f"src/{script}" + (" " + " ".join(extra) if extra else "")
    print(f"\n{'=' * 72}\n  {name}: {shown}\n{'=' * 72}", flush=True)

    sentinel(name).unlink(missing_ok=True)   # no stale pass survives a rerun
    started = time.time()

    # No shell, no pipe, no capture. The child writes straight to this
    # terminal and `returncode` is the child's own status, not some later
    # command's. That is the whole point of this file.
    result = subprocess.run(argv, cwd=ROOT)
    elapsed = time.time() - started

    if result.returncode != 0:
        print(f"\n  STOPPED. {shown} exited {result.returncode} after "
              f"{elapsed:.0f}s.\n  No sentinel was written, so nothing "
              f"downstream will run against its output.", flush=True)
        return False

    record(name, argv, elapsed)
    print(f"\n  {name} finished cleanly in {elapsed:.0f}s", flush=True)
    return True


def main() -> int:
    args = sys.argv[1:]

    if "--list" in args:
        print("\n  the pipeline, in order:\n")
        for name, script, extra, needs, why in STEPS:
            mark = "done" if passed(name) else "    "
            dep = f"after {', '.join(needs)}" if needs else "first"
            print(f"  [{mark}] {name:<11}{script:<16}{dep}")
            print(f"{'':<32}{why}")
        print("\n  'done' means a previous run of that step exited zero.")
        return 0

    if "--accept-existing" in args:
        # This working tree was built before run_all.py existed, so every
        # artefact is there and no sentinel is. Rebuilding 1.5 GB of parquet to
        # earn one is wasteful, so this writes sentinels for the steps whose
        # outputs are already on disk, and says plainly that it is trusting the
        # tree rather than checking it. That distinction is the point of the
        # sentinels, so it is printed rather than assumed.
        STATE.mkdir(exist_ok=True)
        existing = {
            "parquet": ROOT / "data" / "interim" / "application_train.parquet",
            "audit": ROOT / "reports" / "phase2-audit.md",
            "prepare": ROOT / "data" / "processed" / "train.parquet",
            "scorecard": ROOT / "models" / "scorecard.pkl",
            "noext": ROOT / "models" / "scorecard_noext.pkl",
            "features": ROOT / "data" / "processed" / "train_plus.parquet",
            "plus": ROOT / "models" / "scorecard_plus.pkl",
            "challenger": ROOT / "models" / "challenger.txt",
        }
        print("\n  accepting artefacts already on disk, WITHOUT re-running them:")
        for name, artefact in existing.items():
            if artefact.exists():
                record(name, [f"<accepted: {artefact.relative_to(ROOT).as_posix()}>"], 0.0)
                print(f"    {name:<11} {artefact.relative_to(ROOT).as_posix()}")
        print("\n  These are trusted, not verified. The next full run replaces "
              "every one of them.")
        return 0

    start_at = 0
    if "--from" in args:
        wanted = args[args.index("--from") + 1]
        if wanted not in BY_NAME:
            print(f"  no step called {wanted!r}. Try --list.")
            return 2
        start_at = [s[0] for s in STEPS].index(wanted)

    plan = STEPS[start_at:]

    # Check the prerequisites of the whole plan before running anything, so a
    # resume that cannot possibly work says so in a second rather than in an
    # hour.
    will_run = {s[0] for s in plan}
    for name, _script, _extra, needs, _why in plan:
        missing = [n for n in needs if n not in will_run and not passed(n)]
        if missing:
            print(f"\n  cannot start: {name} needs {', '.join(missing)}, "
                  f"which has not passed in this working tree.\n  Run without "
                  f"--from, or --from {missing[0]}.")
            return 2

    for name, script, extra, _needs, _why in plan:
        if not run(name, script, extra):
            return 1

    print(f"\n{'=' * 72}\n  all {len(plan)} steps exited zero.\n"
          f"  Now reconcile the documents against them:\n"
          f"      python src/reconcile.py\n{'=' * 72}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
