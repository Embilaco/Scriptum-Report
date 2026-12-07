"""The one place the package version is written.

A leaf on purpose: the back ends stamp ``Scriptum {version}`` into every
document's author property, and they may not import the root package to
read it -- the root's ``__init__`` is what imports *them* (lazily), and
the layering test holds every ``_<backend>`` package to rdf/tag/element
plus this module.

``pyproject.toml`` does not repeat the number. It declares the version
dynamic and reads ``__version__`` from here (``[tool.setuptools.dynamic]``),
so there is one literal in the whole repository and nothing to keep in step.

**A number carrying ``.devN`` is not a release.** Between releases this file
names the version being worked towards with a dev segment -- ``2.3.0.dev0``
on the way to 2.3.0 -- which PEP 440 orders *before* the release itself: the
published 2.3.0 always wins, and pip never installs one of these by
accident. Releasing is deleting the segment; the cycle after it sets a new
one. 2.2.1 shipped on 2026/09/03 and the dev tree then went on calling
itself 2.2.1 for thirteen commits, stamping that into every document it
made, which is what the scheme is for (decided 2026-12-07).

Three things hold it up, each where the mistake happens:
``tests/02_basetest/architecture/test_version_declaration.py`` keeps the
shape of the number, the single literal and the CHANGELOG that has to agree
with it; the ``version`` job of ``.github/workflows/test.yml`` refuses a tag
that does not name this number, or that names a dev one, which is the last
gate before an upload; and Distribution.md is the procedure around both.
"""

__version__ = "2.3.0.dev0"
version = __version__
