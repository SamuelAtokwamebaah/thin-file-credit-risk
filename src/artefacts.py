"""Confirm that a file a script claims to have written actually exists.

This exists because of a real failure, recorded in docs/AUDIT.md. A variable
holding an output filename was rebound by a loop below it, so the scorecard
saved itself to `models/REGION_POPULATION_RELATIVE`. The script printed a
success line, exited zero, and produced a perfectly valid model under a name
nothing would ever look for.

Nothing detected it except reading the log carefully. An assertion at the point
of writing would have caught it immediately, which is the cheapest check in the
project and the one it did not have.

The rule: a script that says it wrote something must prove it, before it exits.
"""
from pathlib import Path


class ArtefactError(RuntimeError):
    pass


def confirm(path: Path, expect_under: Path | None = None,
            min_bytes: int = 1) -> Path:
    """Assert `path` exists, is non-empty, and sits where it was meant to.

    `expect_under` guards the specific fault that prompted this: a filename
    built from a variable can end up anywhere, and a file in the wrong
    directory is as lost as one that was never written.
    """
    path = Path(path)
    if not path.exists():
        raise ArtefactError(f"claimed to write {path}, but it does not exist")
    size = path.stat().st_size
    if size < min_bytes:
        raise ArtefactError(f"{path} exists but holds {size} bytes")
    if expect_under is not None:
        try:
            path.resolve().relative_to(Path(expect_under).resolve())
        except ValueError:
            raise ArtefactError(
                f"{path} was written outside {expect_under}; "
                f"the output name was probably built from the wrong variable"
            ) from None
    return path


def report(path: Path, label: str = "") -> None:
    """Confirm, then print one line a reader can trust."""
    confirm(path)
    kb = path.stat().st_size / 1024
    print(f"  wrote {path.as_posix()}{(' ' + label) if label else ''} ({kb:,.0f} KB)")
