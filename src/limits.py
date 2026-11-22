"""Phase 8: what this model does not see, counted against real failures.

A borrower-level credit model sees borrowers. The portfolio this project
belongs to is about institutions that failed, so the honest question is not
whether the scorecard works. It is whether a working scorecard would have
mattered.

That question has an answer in data rather than in rhetoric. On 16 August 2019
the Bank of Ghana revoked the licences of 23 savings and loans companies and
finance houses and published its reasons for each one. The sibling repository
`ghana-banking-collapse` coded those stated reasons into ten causes, one column
per cause, from the notice itself. This script reads that coding, pinned in
`reference/bog_2019_savings_loans_causes.json`, and sets each cause against a
single question:

    does the output of a borrower-level PD model observe this?

The classification below is this project's own and is the one thing here that
is a judgement rather than a count. It is written out in full, cause by cause,
with the reason, so that a reader who disagrees can see exactly which line they
disagree with. Nothing is rolled up without the detail being printed.

THE GUARD THAT MATTERS

Every cause in the reference file must appear in OBSERVABILITY and every cause
in OBSERVABILITY must appear in the file. If the compilation gains an
eleventh cause and this copy is refreshed, this script stops rather than
quietly reporting ten of eleven and calling it all of them. A classification
that silently covers part of its subject is worse than none.

    python src/limits.py
"""
from __future__ import annotations

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from checks import CheckFailed  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "reference" / "bog_2019_savings_loans_causes.json"
REPORTS = ROOT / "reports"

EXPECTED_INSTITUTIONS = 23

# Does a borrower-level PD model's output observe this cause? Two answers only.
# Each entry is (readable label, answer, reason).
# "partly" means the model speaks to a mechanism that contributes to the cause.
# "no" means nothing in an application form or a credit bureau file carries it.
# There is deliberately no "yes": this model scores an applicant, and an
# institution failing is not an applicant defaulting.
OBSERVABILITY: dict[str, tuple[str, str, str]] = {
    "high_npl": (
        "high non-performing loans",
        "partly",
        "ranking borrowers by default risk is what this model does, so better "
        "underwriting would mean fewer of these loans going bad. It is partly "
        "and not wholly because a non-performing book also reflects "
        "collections, forbearance and concentration, none of which a PD model "
        "touches",
    ),
    "related_party_exposure": (
        "related-party exposure",
        "no",
        "the model sees an application, not who owns the borrower. A loan to a "
        "company connected to the institution's own directors can look like an "
        "ordinary good credit on every field this model reads, and a high "
        "score on it is a correct score and the wrong answer",
    ),
    "misreporting": (
        "misreporting or false accounting",
        "no",
        "worse than invisible. A PD model fed accounts that do not reflect the "
        "book produces confident probabilities from false inputs, and nothing "
        "in the model can tell that its inputs were untrue",
    ),
    "liquidity_failure": (
        "liquidity failure, unable to pay depositors",
        "no",
        "a deposit run and a maturity mismatch are funding facts. Asset "
        "quality contributes to them, but no borrower's probability of default "
        "says when an institution runs out of cash",
    ),
    "governance_failure": (
        "governance failure",
        "no",
        "a board that approves what it should refuse is not a field in an "
        "application form",
    ),
    "ignored_bog_recommendations": (
        "ignored supervisory recommendations",
        "no",
        "a supervisory finding and the response to it happen at the "
        "institution, after the lending",
    ),
    "ceased_ops_without_approval": (
        "ceased operations without approval",
        "no",
        "an operational and licensing fact about the institution",
    ),
    "unauthorised_structural_change": (
        "unauthorised structural change",
        "no",
        "a change of ownership or structure, which is a corporate act and not "
        "a credit decision",
    ),
    "failed_to_publish_accounts": (
        "failed to publish accounts",
        "no",
        "the absence of a disclosure. A model consumes data; it cannot observe "
        "data that was never filed",
    ),
    "stopped_prudential_returns": (
        "stopped filing prudential returns",
        "no",
        "the same, and it is the supervisor's signal rather than the lender's. "
        "An institution that stops reporting is visible to the Bank of Ghana "
        "and invisible to any credit model inside it",
    ),
}


def load() -> dict:
    if not REFERENCE.exists():
        raise SystemExit(
            f"{REFERENCE.relative_to(ROOT)} is missing. It is a pinned input, "
            f"not a build artefact, so it does not regenerate."
        )
    return json.loads(REFERENCE.read_text(encoding="utf-8"))


def guard(data: dict) -> None:
    """Refuse to classify a subject this file does not fully cover."""
    n = len(data["institutions"])
    if n != EXPECTED_INSTITUTIONS:
        raise CheckFailed(
            f"reference file holds {n} institutions, expected "
            f"{EXPECTED_INSTITUTIONS}. The Bank of Ghana's 16 August 2019 "
            f"notice covers 23. Either the copy is wrong or the subject "
            f"changed, and both need a human."
        )
    in_file, classified = set(data["causes"]), set(OBSERVABILITY)
    if in_file != classified:
        missing = sorted(in_file - classified)
        extra = sorted(classified - in_file)
        raise CheckFailed(
            "the classification does not cover the reference file exactly.\n"
            f"  causes in the file with no classification: {missing}\n"
            f"  classified causes not in the file:         {extra}\n"
            "  A count of 'nine of ten' computed over an eleven-cause file is "
            "a false statement, so this stops instead."
        )


def main() -> int:
    data = load()
    guard(data)
    inst = data["institutions"]
    n = len(inst)

    def count(cause: str) -> int:
        return sum(1 for i in inst if i[cause])

    out: dict = {
        "institutions": n,
        "notice": "Bank of Ghana, 16 August 2019, revocation of 23 savings and "
                  "loans and finance house licences",
        "source": data["provenance"],
        "classification_note":
            "the observability column is this project's judgement, stated "
            "cause by cause in src/limits.py with its reasoning. Everything "
            "else here is a count.",
    }

    print(f"  {n} institutions, {len(data['causes'])} stated causes\n")
    print(f"  {'cause':<32}{'cited in':>10}{'share':>8}{'observed':>10}")
    rows = []
    for cause in sorted(data["causes"], key=lambda c: -count(c)):
        k = count(cause)
        label, level, reason = OBSERVABILITY[cause]
        rows.append({
            "cause": cause,
            "label": label,
            "cited_in": k,
            "share": k / n,
            "observed": level,
            "reason": reason,
        })
        print(f"  {cause:<32}{k:>7} of {n:<3}{100*k/n:>6.1f}%{level:>10}")
    out["causes"] = rows

    partly = [r for r in rows if r["observed"] == "partly"]
    out["causes_partly_observed"] = len(partly)
    out["causes_not_observed"] = len(rows) - len(partly)
    print(f"\n  of {len(rows)} stated causes, this model observes "
          f"{len(partly)} in part and {len(rows) - len(partly)} not at all")

    # Institutions, not causes. An institution whose stated reasons contain
    # nothing this model observes is one where a perfect scorecard changes
    # nothing at all, and that is the figure Phase 8 turns on.
    observed_causes = [r["cause"] for r in partly]
    touched = [i for i in inst if any(i[c] for c in observed_causes)]
    out["institutions_with_a_cause_this_model_observes"] = len(touched)
    out["institutions_with_none"] = n - len(touched)
    print(f"  of {n} institutions, {len(touched)} have a stated cause this "
          f"model observes in part and {n - len(touched)} have none")

    # the co-occurrence that is the sibling repository's headline
    rp = [i for i in inst if i["related_party_exposure"]]
    norp = [i for i in inst if not i["related_party_exposure"]]
    out["related_party"] = {
        "cited_in": len(rp),
        "of": n,
        "misreporting_among_them": sum(1 for i in rp if i["misreporting"]),
        "misreporting_among_the_rest": sum(1 for i in norp if i["misreporting"]),
        "without_it": len(norp),
        "liquidity_among_them": sum(1 for i in rp if i["liquidity_failure"]),
        "liquidity_among_the_rest": sum(1 for i in norp if i["liquidity_failure"]),
        "high_npl_among_them": sum(1 for i in rp if i["high_npl"]),
        "high_npl_among_the_rest": sum(1 for i in norp if i["high_npl"]),
    }
    r = out["related_party"]
    print(f"\n  related-party exposure {r['cited_in']} of {r['of']}; "
          f"misreporting in {r['misreporting_among_them']} of those "
          f"{r['cited_in']} against {r['misreporting_among_the_rest']} of the "
          f"{r['without_it']} without it")
    print(f"  liquidity failure in {r['liquidity_among_them']} of "
          f"{r['cited_in']} and in all {r['liquidity_among_the_rest']} of the "
          f"{r['without_it']}, so it separates nothing")
    print(f"  high non-performing loans in {r['high_npl_among_them']} of the "
          f"{r['cited_in']} related-party cases")

    out["mean_causes_per_institution"] = sum(
        sum(1 for c in data["causes"] if i[c]) for i in inst) / n
    print(f"\n  mean stated causes per institution "
          f"{out['mean_causes_per_institution']:.2f}")

    (REPORTS / "limits_metrics.json").write_text(
        json.dumps(out, indent=2, default=float), encoding="utf-8")
    print(f"\n  written: reports/limits_metrics.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
