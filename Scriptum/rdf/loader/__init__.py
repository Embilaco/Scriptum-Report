#!/usr/bin/env python3
# coding: utf-8
#
# part of:
#   S C R I P T U M
#

"""Reading a YAML report document.

The replacement for the hand-written ``.rdf`` text syntax. The format is
specified in full on the Spatial board *YAML document format - formal rules*;
what follows is only the map of this package.

``dialect``
    PyYAML restricted to the YAML 1.2 core schema, so ``no`` stays a string.
``diagnostics``
    Positions, accumulating errors, and the exception the root document raises.
``nodes``
    The document as a node graph, which is the only place positions and
    duplicate keys are visible.
``document``
    The two document shapes, and the ``_scriptum_`` settings block.
``addresses``
    What an author writes, and the four slots it completes to.
``entries``
    ``_content_`` walked into a tree of containers, markers and fills, with
    includes spliced in place and the taken branch of an ``_if_`` likewise.
``conditions``
    The ``_test_`` of an ``_if_``: a value, and the operators asked of it.
``fills``
    A fill's value and its modifiers, built as ``Value`` objects.
``tasks``
    The tree turned into the task list a back end runs.

:func:`load` runs all of it and is the front door.

Like everything else in ``rdf`` this package is a leaf: it imports PyYAML and
its own siblings, and nothing from the rest of Scriptum. See the layering test.
"""

from .addresses import Address
from .diagnostics import Diagnostic, Diagnostics, DocumentError, Position
from .document import (
    CONTENT_KEY,
    ELSE_KEY,
    GLOBAL_KEY,
    IF_KEY,
    INCLUDE_KEY,
    MIN_REQUIRED_VERSION,
    RESERVED_TOP_LEVEL,
    SETTINGS_KEY,
    TEST_KEY,
    THEN_KEY,
    DocumentHeader,
    read_fragment,
    read_root,
    read_settings,
)
from .entries import (
    MAX_INCLUDE_DEPTH,
    Container,
    Entry,
    Fill,
    Marker,
    read_content,
    read_global,
    walk,
)
from .nodes import YamlSource
from .tasks import GLOBAL_ROOT, emit


class Document:
    """A loaded report document: its tasks, and the settings they run under.

    ``warnings`` are the :class:`Diagnostic` objects of what loaded and came
    to nothing -- an include that found no file, a fragment that is empty.
    """

    __slots__ = ("tasks", "settings", "filename", "warnings")

    def __init__(self, tasks, settings, filename, warnings=()):
        self.tasks = tasks
        self.settings = settings
        self.filename = filename
        self.warnings = list(warnings)

    def __repr__(self):
        return (
            f"Document({self.filename!r}, {len(self.tasks)} tasks, "
            f"documenttype={self.settings.documenttype!r})"
        )


def load(path):
    """Read a root document and return a :class:`Document`.

    Raises :class:`DocumentError` carrying **every** diagnostic, not the first
    -- a document with six mistakes reports six. That is unchanged from the
    text format, and it is why nothing below raises as it goes. Warnings
    refuse nothing: they come back on the :class:`Document`, or on the
    exception when the document is refused for something else.

    The four stages are separately usable and the tests drive them that way;
    this is the one call that runs them in order.
    """
    diagnostics = Diagnostics()

    source = YamlSource.from_path(path, diagnostics)
    if source is None:
        diagnostics.raise_if_any()
    assert source is not None  # a missing source is always a diagnostic

    header = read_root(source, diagnostics)
    if header is None:
        diagnostics.raise_if_any()
    assert header is not None  # a missing header is always a diagnostic

    globals_ = read_global(header.global_node, source, header.settings, diagnostics)
    entries = read_content(header.content_node, source, header.settings, diagnostics)

    diagnostics.raise_if_any()

    return Document(
        emit(entries, header.settings, globals_),
        header.settings,
        source.filename,
        diagnostics.ordered_warnings(),
    )


__all__ = [
    "Diagnostic",
    "Diagnostics",
    "DocumentError",
    "Position",
    "YamlSource",
    "DocumentHeader",
    "Document",
    "load",
    "read_root",
    "read_fragment",
    "read_settings",
    "Address",
    "Entry",
    "Container",
    "Marker",
    "Fill",
    "MAX_INCLUDE_DEPTH",
    "emit",
    "GLOBAL_ROOT",
    "read_content",
    "read_global",
    "walk",
    "MIN_REQUIRED_VERSION",
    "RESERVED_TOP_LEVEL",
    "SETTINGS_KEY",
    "GLOBAL_KEY",
    "CONTENT_KEY",
    "INCLUDE_KEY",
    "IF_KEY",
    "TEST_KEY",
    "THEN_KEY",
    "ELSE_KEY",
]
