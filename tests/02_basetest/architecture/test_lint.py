"""Ruff is part of the checks: the tree must be lint-clean and formatted.

Decided 2026-12-21 (Session_2026-12-21.md): ruff runs in the gate, so both
gate runs (the Windows venv and WSL) include it without a new habit. The
configuration is in pyproject.toml (``tool.ruff``); the version is pinned
there too (extra ``lint``), because a new release changes what is reported.

Skipped when ruff is not installed (``pip install -e ".[lint]"``), the way
test_repo_hygiene.py leaves git alone when there is none. Pyright is not
run from here: it is a Node program that downloads itself on first use, so
it is a separate command (see AGENTS.md).

TEMPORARY: ``test_ruff_check_is_clean`` is marked ``xfail`` while the lint
cleanup is under way (stages of 2026-12-21, see Session_2026-12-21.md).
Remove ``CLEANUP`` as the last step, so that a lint finding fails the gate
from then on. The format check has been a hard gate since the whole tree was
formatted (2026-12-21).
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
TARGETS = ["Scriptum", "scripts", "tests"]

CLEANUP = pytest.mark.xfail(
    reason="cleanup in progress: remove this marker when ruff is clean",
    strict=False,
)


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


@CLEANUP
def test_ruff_check_is_clean():
    done = _ruff("check")
    assert done.returncode == 0, done.stdout + done.stderr


def test_ruff_format_is_clean():
    done = _ruff("format", "--check")
    assert done.returncode == 0, done.stdout + done.stderr
