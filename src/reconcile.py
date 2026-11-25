"""Check every number in every document against the files the code actually wrote.

WHY THIS EXISTS

Across this author's repositories the same fault keeps recurring, and it is
never a bug. It is a figure that was right when it was typed and stopped being
right when something upstream changed:

  a cohort reported at 41.2% when the correct denominator gives 37.6%
  a Phase 6 header still reading "two of three sub-tests complete" after the
    third was run and written up directly below it
  a paper's section 5 quoting a companion dataset's median of 927.5 days after
    that dataset had moved to 791.5
  a Phase 0 document calling a date convention "the shortest the source
    permits" while the script's own comment said the opposite

Not one of those would crash anything. Every one of them was found by a person
reading carefully, which does not scale and does not repeat.

WHAT THIS DOES

It reads every number out of the markdown, and every number out of
reports/*.json and reports/*.csv, and reports which document numbers no
generated file can account for. A figure that matches a stored value at the
precision it is written to is CONFIRMED. A figure that cannot be matched is
UNMATCHED and the command exits non-zero.

WHAT IT DOES NOT DO

It does not prove a number is in the right sentence. A median quoted correctly
but described as a mean passes this and is still wrong. It narrows the reading
a person has to do; it does not replace it.

Numbers that are legitimately not model outputs (a seed, a year, a figure cited
from an outside source) go in ALLOWED below, each with the reason it is there.
That list is the honest part of this tool: it is where a check gets quietly
weakened, so every entry has to say why it exists.

    python src/reconcile.py            # all documents
    python src/reconcile.py --verbose  # also list what matched, and to what
"""
from __future__ import annotations

from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
import csv
import json
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"

DOCS = sorted(
    [p for p in ROOT.glob("*.md")]
    + [p for p in (ROOT / "docs").glob("*.md")]
    + [p for p in REPORTS.glob("*.md")]
    # Phase 9 added powerbi/README.md, which quotes figures like any other
    # document. A document this tool does not read is a document whose figures
    # can go stale without anything noticing, which is the whole subject here.
    + [p for p in (ROOT / "powerbi").glob("*.md")]
)

# Numbers that are not generated figures. Each one needs a reason, because this
# dict is the only place where this check can be made to pass by assertion
# rather than by evidence.
ALLOWED: dict[str, str] = {
    # the project's own fixed parameters
    "42": "the random seed, fixed in prepare.py and quoted throughout",
    "0.02": "the information-value floor for keeping a variable, a chosen threshold",
    "0.80": "the correlation ceiling above which two bands are treated as one variable",
    "0.5": "the leakage screen: a single variable scoring above 0.5 AUC alone",
    "1000": "bootstrap resamples, a chosen parameter",
    "1,000": "bootstrap resamples, written with a separator",
    "95": "the bootstrap interval's confidence level",
    "20": "the held-out percentage, and the Phase 2 secondary-cohort threshold prose",
    "10": "the decline rate the inclusion test holds constant, as a percentage",
    "2": "the bureau-record ceiling for the secondary thin-file definition",
    # Phase 7's loss assumptions, stated in PHASES.md before anything computes
    # them. Each is labelled an assumption in every table where it appears.
    "45%": "the Basel foundation-IRB LGD for senior unsecured exposures, an assumption",
    "35%": "the low end of the LGD sensitivity range, a chosen value",
    "60%": "the high end of the LGD sensitivity range, a chosen value",
    # external facts, each sourced in the document that states it
    "0.80561": "second place on the Home Credit private leaderboard, cited not computed",
    "0.80265": "17th of 7,198 on the same leaderboard, cited not computed",
    "7198": "teams in the competition, cited from the leaderboard",
    "7,198": "the same, written with a separator",
    "930": "Act 930, the Banks and Specialised Deposit-Taking Institutions "
           "Act 2016, a statute number cited in Phase 8 and not computed",
    "365243": "the DAYS_EMPLOYED sentinel in the raw Kaggle file",
    "365,243": "the same, written with a separator",
    # structural numbers in prose
    "1": "phase, section, table and footnote numbering",
    "3": "phase, section, table and footnote numbering",
    "4": "phase, section, table and footnote numbering",
    "5": "phase, section, table and footnote numbering",
    "6": "phase, section, table and footnote numbering",
    "7": "phase, section, table and footnote numbering",
    "8": "phase, section, table and footnote numbering",
    "9": "phase, section, table and footnote numbering",
    "0": "zero bureau records, the primary cohort definition",
    "100": "a percentage written in full",
    # thresholds and illustrations in the prose, not results
    "900,000": "an income threshold chosen for an outlier query in sql/04",
    "10,000,000": "an income ceiling named as an illustration of the same outlier",
    "4,200": "an example income used to explain what banding does to a number",
    "117,000,000": "the largest income in the raw file, named as an illustration",
    "55,352": "the pensioner share of the DAYS_EMPLOYED sentinel group, a "
              "decomposition shown in prose rather than a stored result",
    "2,990": "numerator of the arithmetic worked in the open in PHASE2",
    "15": "numerator of the same arithmetic",
    "11": "rows of overlap between the two groups in that arithmetic, "
          "and separately the phase number of the clean-clone rebuild",
    "22": "the unemployed share of the sentinel group, the other half of 55,352",
}

# 2018 to 2030 as years, not measurements
ALLOWED.update({str(y): "a calendar year" for y in range(2018, 2031)})

NUMBER = re.compile(r"(?<![\w.])([+-]?\d[\d,]*(?:\.\d+)?)\s*(%?)")
SKIP_LINE = re.compile(r"^\s{0,3}(```|~~~)|^\s*\|?\s*-{3,}")

# A document that records a correction has to be able to quote the figure that
# was wrong. docs/AUDIT.md says the cohort "was reported as 41.2%. It is 37.6%",
# and 41.2% is a number no store will ever hold again, correctly. So a line may
# excuse its own numbers with a marker that carries the reason next to them:
#
#     The cohort was reported as 41.2% <!-- reconcile-allow: superseded, see below -->
#
# The reason sits beside the figure rather than in a list at the top of this
# file, which is the difference between an exception a reader can audit and one
# they have to go looking for.
INLINE_ALLOW = re.compile(r"<!--\s*reconcile-allow:\s*(.+?)\s*-->")

# A retraction runs to several lines. It states what was published, what the
# figure actually is, and why the difference happened, and the superseded value
# is usually not on the same line as the marker that excuses it. So a block may
# be opened and closed explicitly:
#
#     <!-- reconcile-allow-begin: the figures below are the superseded pair -->
#     > This table read 0.7435 before the row order was pinned.
#     <!-- reconcile-allow-end -->
#
# The pair is deliberately verbose. An unclosed block would silently excuse the
# rest of a document, so `tokens()` treats one as an error rather than letting
# it swallow whatever follows.
BLOCK_BEGIN = re.compile(r"<!--\s*reconcile-allow-begin:\s*(.+?)\s*-->")
BLOCK_END = re.compile(r"<!--\s*reconcile-allow-end\s*-->")

# A cross-reference is not a measurement. "Phase 11", "entry 21" and "entries 19
# and 20" point at parts of this repository; they measure nothing. Counting them
# as figures put them in front of the index, where a small integer finds a
# partner by coincidence of digits rather than by provenance. The 15 steps of
# the pipeline reconciled against a refusal rate, the 20 compared files against
# an EXT_SOURCE missingness percentage. Entry 22 of docs/verification.md has the
# evidence. Stripping references first does not fix that fault, it removes the
# largest class of figures that was exposed to it.
REFERENCE = re.compile(
    r"\b(?:phases?|entr(?:y|ies)|sections?)\s+"
    r"\d+(?:\s*(?:,|and|to|through)\s*\d+)*",
    re.IGNORECASE,
)


def strip_references(line: str) -> tuple[str, int]:
    """Remove cross-references, and say how many numbers went with them."""
    out, last, removed = [], 0, 0
    for m in REFERENCE.finditer(line):
        removed += len(NUMBER.findall(m.group(0)))
        out.append(line[last:m.start()])
        out.append(" ")
        last = m.end()
    out.append(line[last:])
    return "".join(out), removed


# The ledger's own size is reported in words, in two documents, and words are
# the one kind of figure this tool is structurally unable to read. That is not
# hypothetical: README.md said "eighteen entries, thirteen of the eighteen" for
# three entries' worth of drift while every numeral in the file reconciled, and
# nothing here could see it. Entry 22 again.
WORD_NUMBERS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen "
    "twenty".split())}
WORD_NUMBERS.update({
    f"{tens}-{unit}": base + value
    for tens, base in (("twenty", 20), ("thirty", 30), ("forty", 40))
    for unit, value in (("one", 1), ("two", 2), ("three", 3), ("four", 4),
                        ("five", 5), ("six", 6), ("seven", 7), ("eight", 8),
                        ("nine", 9))
})
WORD_NUMBERS.update({"thirty": 30, "forty": 40})

# Anchored on the word "ledger". "two entries sat under that heading" is
# ordinary English, not a statement of how big the ledger is, and an
# unanchored pattern reported that sentence as a mismatch.
LEDGER_TOTAL = re.compile(r"ledger[:,]?\s+([a-z][a-z-]*)\s+entries\b",
                          re.IGNORECASE)
LEDGER_RATIO = re.compile(
    r"\b([a-z][a-z-]*)\s+of\s+(?:the\s+)?([a-z][a-z-]*)\s+were\s+found\s+by\b",
    re.IGNORECASE,
)


def check_ledger_words() -> list[str]:
    """The counts that describe the ledger, written as words, against the ledger.

    This does not parse English. It reads the two sentences that state the
    ledger's size, converts their words to integers, and compares them with the
    number of `### n.` entry headings in docs/verification.md. The numerator is
    not derived from anything, because which categories count as "a check" is a
    judgment the ledger makes and this tool should not re-make; it is only
    required to agree with itself across the two documents.
    """
    ledger = ROOT / "docs" / "verification.md"
    readme = ROOT / "README.md"
    if not ledger.exists():
        return ["docs/verification.md is missing, so its counts cannot be checked"]

    entries = len(re.findall(r"^###\s+\d+\.", ledger.read_text(encoding="utf-8"), re.M))
    if not entries:
        return ["no `### n.` entry headings found in docs/verification.md"]

    problems: list[str] = []
    numerators: dict[str, int] = {}
    for path in (ledger, readme):
        if not path.exists():
            continue
        flat = " ".join(path.read_text(encoding="utf-8").replace("*", " ").split())
        for word in LEDGER_TOTAL.findall(flat):
            n = WORD_NUMBERS.get(word.lower())
            if n is not None and n != entries:
                problems.append(
                    f"{path.name} says '{word} entries'; docs/verification.md "
                    f"has {entries}")
        for num_word, den_word in LEDGER_RATIO.findall(flat):
            num = WORD_NUMBERS.get(num_word.lower())
            den = WORD_NUMBERS.get(den_word.lower())
            if den is not None and den != entries:
                problems.append(
                    f"{path.name} says '{num_word} of {den_word} were found "
                    f"by ...'; docs/verification.md has {entries} entries")
            if num is not None and den is not None and num > den:
                problems.append(
                    f"{path.name} says '{num_word} of {den_word}', which is "
                    f"more than all of them")
            if num is not None:
                numerators[path.name] = num

    if len(set(numerators.values())) > 1:
        detail = ", ".join(f"{k} says {v}" for k, v in sorted(numerators.items()))
        problems.append(f"the two documents disagree on how many were found by a check: {detail}")
    return problems


# Documents whose numbers describe something other than a result. Each needs a
# reason, for the same purpose ALLOWED serves.
SKIP_DOCS = {
    "GETTING-THE-DATA.md":
        "every figure in it describes the Kaggle download itself, the file "
        "sizes and row counts of an artefact this project does not compute",
}


def stored_values() -> dict[float, list[str]]:
    """Every number any script wrote, with where it came from."""
    pool: dict[float, list[str]] = {}

    def add(value, where: str) -> None:
        try:
            v = float(value)
        except (TypeError, ValueError):
            return
        pool.setdefault(round(v, 10), []).append(where)

    for path in sorted(REPORTS.glob("*.json")):
        def walk(node, trail: str) -> None:
            if isinstance(node, dict):
                for k, v in node.items():
                    walk(v, f"{trail}/{k}")
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    walk(v, f"{trail}[{i}]")
            elif isinstance(node, bool):
                return
            else:
                add(node, f"{path.name}{trail}")
        walk(json.loads(path.read_text(encoding="utf-8")), "")

    for path in sorted(REPORTS.glob("*.csv")):
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                for col, cell in row.items():
                    add(cell, f"{path.name}:{col}")

    return pool


def renderings(v: float) -> set[str]:
    """Every plausible way a writer would put `v` into a sentence.

    A stored 0.7434763853536714 is written as 0.7435, 0.743, 74.3% or 74%
    depending on the sentence. All of those should reconcile to the same
    stored value, and nothing else should.
    """
    out: set[str] = set()

    def half_up(x: float, places: int) -> str:
        """Round the way a person writing a sentence rounds.

        Python rounds half to even on the binary value, so a stored WoE of
        -1.0345 formats as -1.034 while docs/PHASE3.md writes -1.035. Both are
        honest renderings of the same number, and a reconciliation that accepts
        only one of them reports a false mismatch on every value that lands on
        a boundary. So both conventions count as a match.
        """
        q = Decimal(1).scaleb(-places)
        return str(Decimal(repr(x)).quantize(q, rounding=ROUND_HALF_UP))

    for d in range(0, 7):
        for base in (v, -v, v * 100, -v * 100):
            s = half_up(base, d)
            out.add(s)
            out.add(s + "%")
            if not s.startswith("-"):
                out.add("+" + s)
                out.add("+" + s + "%")
        # the value as stored. Some queries already return a percentage, so the
        # bare form needs a per-cent variant of its own: a stored 10.12 is
        # written "10.12%", and multiplying it again gives 1012%.
        out.add(f"{v:.{d}f}")
        out.add(f"{v:.{d}f}%")
        out.add(f"{-v:.{d}f}")
        out.add(f"{-v:.{d}f}%")
        # and the value as a proportion, which is how the model stores rates
        out.add(f"{v * 100:.{d}f}")
        out.add(f"{v * 100:.{d}f}%")
        out.add(f"{-v * 100:.{d}f}")
        out.add(f"{-v * 100:.{d}f}%")
    if abs(v) >= 1000:
        out.add(f"{v:,.0f}")
        out.add(f"{v:,.1f}")
    if float(v).is_integer():
        out.add(str(int(v)))
        out.add(f"{int(v):,}")
    # a plus sign is how this project writes a gap
    out |= {"+" + s for s in list(out) if not s.startswith("-")}
    return out


def tokens(text: str) -> tuple[list[tuple[int, str]], int, int]:
    """Numbers in the prose, with line numbers, skipping code fences.

    Returns the numbers to check, a count of those excused by an inline
    marker, so the summary can report how often the escape hatch was used,
    and a count of those dropped as cross-references rather than figures.
    """
    found: list[tuple[int, str]] = []
    excused = references = 0
    fenced = False
    block_open_at = 0
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if BLOCK_BEGIN.search(line):
            if block_open_at:
                raise ValueError(
                    f"line {n}: reconcile-allow-begin inside the block opened "
                    f"at line {block_open_at}. Close that one first."
                )
            block_open_at = n
            continue
        if BLOCK_END.search(line):
            if not block_open_at:
                raise ValueError(
                    f"line {n}: reconcile-allow-end with no block open."
                )
            block_open_at = 0
            continue
        if fenced or SKIP_LINE.match(line):
            continue
        # a markdown link target or an inline code span is not prose
        line = re.sub(r"`[^`]*`", " ", line)
        line = re.sub(r"\]\([^)]*\)", "] ", line)
        # "Phase 11" and "entry 21" are pointers, not measurements
        line, n_refs = strip_references(line)
        references += n_refs
        hits = NUMBER.findall(line)
        if block_open_at or INLINE_ALLOW.search(line):
            excused += len(hits)
            continue
        for num, pct in hits:
            found.append((n, num + pct))
    if block_open_at:
        raise ValueError(
            f"reconcile-allow-begin at line {block_open_at} is never closed, "
            f"so it would excuse every figure after it."
        )
    return found, excused, references


def check_download_doc() -> list[str]:
    """Every input file the pipeline requires must appear in the download guide.

    WHY THIS EXISTS

    docs/GETTING-THE-DATA.md is the one document SKIP_DOCS exempts from the
    figure check, for a good reason: its numbers describe the Kaggle download
    rather than anything this project computes. Phase 11 found a defect living
    in exactly that gap. `previous_application.csv` became required at Phase 6,
    when src/features.py began building the in-house behaviour features from
    it, and the extract command in the guide was never updated. A reader
    following the documentation exactly would extract the wrong set of files,
    run the pipeline, and have it stop on the one that was missing.

    The exemption was right. Its consequence was not checked, and this is the
    check. The file list in to_parquet.py is read from its source rather than
    imported, so this costs no dependency, and every name in it has to appear
    in the guide's extract command.
    """
    src = (ROOT / "src" / "to_parquet.py").read_text(encoding="utf-8")
    m = re.search(r"^FILES\s*(?::[^=]+)?=\s*\[(.*?)\]", src, re.S | re.M)
    if not m:
        return ["could not find the FILES list in src/to_parquet.py"]
    required = re.findall(r'"([^"]+)"', m.group(1))
    if not required:
        return ["the FILES list in src/to_parquet.py parsed as empty"]

    doc = ROOT / "docs" / "GETTING-THE-DATA.md"
    if not doc.exists():
        return [doc.name + " is missing, so the download cannot be documented"]
    extract = [l for l in doc.read_text(encoding="utf-8").splitlines()
               if l.lstrip().startswith("tar -xf")]
    if not extract:
        return [doc.name + " has no `tar -xf` extract command to check"]
    listed = " ".join(extract)
    return [doc.name + " does not tell the reader to extract " + f
            + ".csv, which src/to_parquet.py requires"
            for f in required if f + ".csv" not in listed]


def main() -> int:
    verbose = "--verbose" in sys.argv

    pool = stored_values()
    index: dict[str, list[str]] = {}
    for value, sources in pool.items():
        for form in renderings(value):
            index.setdefault(form, []).extend(sources)

    print(f"  {len(pool):,} distinct values across "
          f"{len(list(REPORTS.glob('*.json')))} json and "
          f"{len(list(REPORTS.glob('*.csv')))} csv stores")
    print(f"  checking {len(DOCS)} documents\n")

    confirmed = allowed = excused = references = 0
    unmatched: list[tuple[Path, int, str]] = []

    for doc in DOCS:
        if doc.name in SKIP_DOCS:
            print(f"  skipping {doc.name}: {SKIP_DOCS[doc.name]}")
            continue
        found, n_excused, n_refs = tokens(doc.read_text(encoding="utf-8"))
        excused += n_excused
        references += n_refs
        for line, tok in found:
            flat = tok.replace(",", "")
            if tok in index or flat in index:
                confirmed += 1
                if verbose:
                    src = (index.get(tok) or index.get(flat))[0]
                    print(f"  ok   {doc.name}:{line:<5} {tok:<12} {src}")
            elif tok in ALLOWED or flat in ALLOWED:
                allowed += 1
            else:
                unmatched.append((doc, line, tok))

    print(f"\n  {confirmed:,} confirmed against a stored value")
    print(f"  {allowed:,} allowed by ALLOWED, each with a stated reason")
    print(f"  {excused:,} excused by an inline reconcile-allow marker")
    print(f"  {references:,} read as cross-references rather than figures")

    word_problems = check_ledger_words()
    if word_problems:
        print()
        print(f"  {len(word_problems)} problem(s) in the counts that describe")
        print("  the ledger. They are written as words, which the figure check")
        print("  above cannot read, so they need a check of their own:")
        print()
        for problem in word_problems:
            print(f"      {problem}")
        return 1

    doc_problems = check_download_doc()
    if doc_problems:
        print()
        print(f"  {len(doc_problems)} problem(s) in the download guide, which")
        print("  SKIP_DOCS exempts from the figure check, and which therefore")
        print("  needs a check of its own:")
        print()
        for problem in doc_problems:
            print(f"      {problem}")
        return 1

    if not unmatched:
        print("  nothing unaccounted for, the download guide lists every "
              "input the pipeline requires,")
        print("  and the ledger counts written as words agree with the ledger.")
        return 0

    print(f"\n  {len(unmatched)} UNMATCHED. Each is one of three things: a "
          f"stale figure,\n  a number that needs a line in ALLOWED with its "
          f"reason, or a value\n  the pipeline should be writing down and is "
          f"not.\n")
    current = None
    for doc, line, tok in unmatched:
        if doc != current:
            print(f"  {doc.relative_to(ROOT).as_posix()}")
            current = doc
        print(f"      line {line:<5} {tok}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
