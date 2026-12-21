#!/usr/bin/env python3
"""Validate Scriptum report documents (.yaml).

Reads each document the way Scriptum will and prints what it refuses -- every
diagnostic, with file, line, column and the path through the document -- or
the files the document names, so missing inputs are seen before a report is
built.

A document can load and still have something to say: an ``_include_`` whose
glob matched no file, a fragment that is empty. Those are warnings, printed
with the same positions; the document is valid and the exit code stays 0.
``--strict`` counts them as failures, for a pipeline that wants every include
to bring something.

Exit code: 0 all valid, 1 a document was refused (or, with ``--strict``, has
warnings), 2 a path does not exist.
"""

import argparse
import io
import sys
from collections.abc import Iterable, Sequence
from contextlib import redirect_stdout
from pathlib import Path

# either Scriptum is installed or we take the one that is hopefully relative to this
# file

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPO_PARENT = PROJECT_ROOT.parent
for candidate in (REPO_PARENT, PROJECT_ROOT):
    path_str = str(candidate)
    if path_str not in sys.path:
        sys.path.append(path_str)

try:
    import Scriptum
except ImportError:
    print("Cannot evaluate report document, package Scriptum not found!")
    raise SystemExit(1) from None


def _validate(paths: Iterable[Path], debug: bool, strict: bool = False) -> int:

    exit_code = 0
    for path in paths:
        if not path.exists():
            print(f"{path}: file not found")
            exit_code = max(exit_code, 2)
            continue

        buffer = io.StringIO()
        try:
            with redirect_stdout(buffer):
                document = Scriptum.ReportDataFile(str(path), debug=debug)
        except Exception as exc:  # noqa: BLE001 - CLI guard, the rest still checked
            # A DocumentError carries every diagnostic; a refused extension or
            # an unreadable file reads the same way.
            print(f"{path}: invalid Scriptum report document")
            print("errors detected:")
            for line in str(exc).splitlines():
                print(f"    {line}")
            exit_code = max(exit_code, 1)
            continue

        # ReportDataFile prints its warnings as it loads; that went into the
        # buffer with everything else. They are printed below from the
        # document itself, so with --debug they are taken out of the echo
        # rather than said twice.
        warnings = list(document.warnings)

        if debug:
            captured = buffer.getvalue()
            for warning in warnings:
                captured = captured.replace(f"WARNING: {warning}\n", "", 1)
            if captured:
                print(captured, end="")

        print(
            f"{path}: valid Scriptum report document "
            f"({len(document.tasks)} tasks, documenttype "
            f"{document.settings.documenttype!r})"
        )
        for warning in warnings:
            for line in f"WARNING: {warning}".splitlines():
                print(f"    {line}")
        files = io.StringIO()
        with redirect_stdout(files):
            document.showFiles()
        for line in files.getvalue().splitlines():
            print(f"    {line}")
        if warnings and strict:
            print(
                f"{path}: {len(warnings)} warning(s), which --strict "
                "counts as a failure"
            )
            exit_code = max(exit_code, 1)

    return exit_code


def _parse_arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate Scriptum report documents (.yaml).",
    )
    parser.add_argument(
        "paths",
        nargs="+",
        type=Path,
        help="report document(s) to validate.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Show verbose output from Scriptum internals.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Count warnings as failures: exit code 1 for a document that "
        "loads with warnings.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_arguments(argv if argv is not None else sys.argv[1:])
    return _validate(args.paths, args.debug, args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
