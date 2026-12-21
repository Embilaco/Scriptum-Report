"""Ruff and pyright are part of the checks: lint-clean, formatted, type-clean.

Decided 2026-12-21 (Scriptum Spatial board, "Ruff and pyright in the code
checks" on the test-suite board): ruff runs in the gate, so both
gate runs (the Windows venv and WSL) include it without a new habit. The
configuration is in pyproject.toml (``tool.ruff``); the version is pinned
there too (extra ``lint``), because a new release changes what is reported.

Skipped when ruff is not installed (``pip install -e ".[lint]"``), the way
test_repo_hygiene.py leaves git alone when there is none.

Pyright (2026-12-21, C5) was first kept out of here because the PyPI
package is a wrapper that fetches Node and pyright itself on first use. It
is run now where it can run: skipped when the package is not installed (WSL
and the CI test matrix install no ``lint`` extra) and skipped, with pyright's
own words, when it cannot start -- no Node download, no network -- so only a
run that gets as far as a summary can fail the gate, and only on an error.
With its cache warm it takes about 5 s. The CI ``lint`` job runs it too.

Both tests are hard gates: the whole tree was formatted and made lint-clean on
2026-12-21 (same board node), so a finding or an unformatted file fails
the gate from now on. After a ``ruff check --fix`` or a hand edit, run
``ruff format`` before the gate. Pyright reached 0 errors on the same day
(``tool.pyright`` in pyproject.toml, mode "standard").
"""

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
TARGETS = ["Scriptum", "scripts", "tests"]


def _ruff(*args):
    if importlib.util.find_spec("ruff") is None:
        pytest.skip('ruff is not installed (pip install -e ".[lint]")')
    return subprocess.run(
        [sys.executable, "-m", "ruff", *args, "--no-cache", *TARGETS],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_ruff_check_is_clean():
    done = _ruff("check")
    assert done.returncode == 0, done.stdout + done.stderr


def test_ruff_format_is_clean():
    done = _ruff("format", "--check")
    assert done.returncode == 0, done.stdout + done.stderr


#: pyright's last line: "0 errors, 0 warnings, 0 informations"
SUMMARY = re.compile(r"(\d+) errors?, (\d+) warnings?, (\d+) informations?")


def test_pyright_finds_no_error():
    """``pyright --pythonpath <this interpreter>``: the include list and the
    mode are in pyproject.toml; the interpreter is the one running the
    suite, so the venv's packages are what the code is checked against."""
    if importlib.util.find_spec("pyright") is None:
        pytest.skip('pyright is not installed (pip install -e ".[lint]")')
    done = subprocess.run(
        [sys.executable, "-m", "pyright", "--pythonpath", sys.executable],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    found = SUMMARY.search(done.stdout)
    if found is None:
        # it never got to checking: no Node, no download, no network
        pytest.skip(f"pyright could not run: {(done.stderr or done.stdout)[-300:]}")
    assert int(found.group(1)) == 0, done.stdout
