"""The version is written once, says whether it is a release, and the CHANGELOG agrees.

Three things used to be able to drift apart with nothing but Distribution.md
asking anyone to remember: the number in ``pyproject.toml``, the number in
``Scriptum/version.py`` -- which is stamped into every document's author
property -- and the CHANGELOG block that says what the number contains.
2.2.1 shipped on 2026/09/03 and the dev tree went on calling itself 2.2.1 for
thirteen commits, which is the drift these checks exist to make impossible
(decided 2026-12-07).

The rules:

* **One literal.** ``pyproject.toml`` declares the version *dynamic* and
  reads ``Scriptum.version.__version__``, so the two cannot disagree --
  there is no second number to bump.
* **The shape** is ``X.Y.Z`` or ``X.Y.Z.devN``. Narrower than PEP 440 on
  purpose: the scheme stays legible, and a check that must run on every
  interpreter the CI matrix covers needs no third-party parser (``packaging``
  is pytest's dependency, not ours, and ``tomllib`` arrived in 3.11 while
  this suite also runs on 3.10).
* **``.devN`` means not released yet**, so the number must be ahead of
  everything the CHANGELOG has dated.
* **No ``.devN`` means this is the release**, so the CHANGELOG's newest line
  must be dated for exactly this version, and no ``unreleased`` line may be
  left standing.

What is deliberately not here: whether a git tag matches. A tag names a
commit in the repository rather than anything in the tree, and it is made at
release time, so that check belongs where a release happens -- the
``version`` job of ``.github/workflows/test.yml``, which runs on ``v*`` tags
and is the last gate before an upload.

``pyproject.toml`` is read as text rather than parsed: what matters here is
what the file says, and no parser is available on every interpreter anyway.
"""

import re
from pathlib import Path

from Scriptum.version import __version__, version

THIS_FILE = Path(__file__).resolve()
REPO_ROOT = THIS_FILE.parents[3]

#: the whole version grammar this project uses
VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:\.dev(\d+))?$")

#: a CHANGELOG line naming a released version. The first line of a block
#: carries the date (`2.2.1 - 2026/09/03 - ...`), the rest of the block
#: repeats the number alone (`2.2.0 - ...`).
RELEASED = re.compile(r"^(\d+\.\d+\.\d+) - ")
DATED = re.compile(r"^(\d+\.\d+\.\d+) - \d{4}/\d{2}/\d{2} - ")


def changelog():
    return (REPO_ROOT / "CHANGELOG").read_text(encoding="utf-8").splitlines()


def numbers(written):
    """``'2.10.0'`` as ``(2, 10, 0)``, so 2.10 is not below 2.9."""
    return tuple(int(part) for part in written.split("."))


def table(name):
    """The stripped lines of one table of ``pyproject.toml``."""
    found, inside = [], False
    for line in (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            inside = stripped == f"[{name}]"
        elif inside:
            found.append(stripped)
    return found


def test_the_version_has_the_shape_this_project_releases():
    assert VERSION.match(__version__), (
        f"{__version__!r} is neither X.Y.Z nor X.Y.Z.devN"
    )


def test_the_public_alias_says_what_the_dunder_says():
    """``Scriptum.version`` is the name Distribution.md prints to check an
    install, and both names come from this one module."""
    assert version == __version__


def test_pyproject_reads_the_number_instead_of_repeating_it():
    """The literal lives in version.py; a second one could disagree."""
    project = table("project")

    assert 'dynamic = ["version"]' in project, project
    assert not [line for line in project if re.match(r"^version\s*=", line)], (
        "a literal version in [project] is the drift this closes"
    )
    assert 'version = {attr = "Scriptum.version.__version__"}' in table(
        "tool.setuptools.dynamic"
    )


def test_the_changelog_agrees_with_the_number():
    """One invariant with two faces, and the number says which one holds.

    A dev tree is ahead of every release the CHANGELOG records; a release
    tree is the newest line of it, with nothing left unreleased.
    """
    lines = changelog()
    released = [
        found.group(1) for found in (RELEASED.match(line) for line in lines) if found
    ]
    assert released, "the CHANGELOG records no released version at all"
    newest = max(released, key=numbers)

    if ".dev" in __version__:
        base = __version__.split(".dev")[0]
        assert numbers(base) > numbers(newest), (
            f"{__version__} is not ahead of the released {newest}: a dev tree "
            f"may not carry a number that is already published"
        )
    else:
        opening = DATED.match(lines[0])
        assert opening and opening.group(1) == __version__, (
            f"the release {__version__} wants a dated CHANGELOG line of its "
            f"own at the top, and the top line is {lines[0][:60]!r}"
        )
        left = [line for line in lines if line.startswith("unreleased")]
        assert not left, (
            f"{len(left)} line(s) still say unreleased while the version "
            f"says {__version__}"
        )
