#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""Source code as a listing: the part both back ends share.

A text becomes a listing at a tag named ``text:code``, or wherever its entry
says ``language``, ``lines``, ``function``, ``linenumbers`` or
``highlight``. What is shown can be cut down -- a range of ``lines``, or one
``function`` (or class, or ``Class.method``) of a Python file -- and is then
dedented, numbered on request (``linenumbers: yes``) and split into
coloured pieces, one list per line. The back ends write the text as they
write any text and then paint those pieces over it, run by run; the look of
the box or the paragraph stays the template's.

Pygments does the colouring and is optional (the ``code`` extra). It is
imported only when a listing is made; without it, or with a language it does
not know, the listing is plain text and the run says why. Cutting,
numbering and the font size work without it.

Nothing here touches python-docx or python-pptx: a piece is text, a colour
as six hex digits, bold and italic.
"""

from __future__ import annotations

import ast
import re
import textwrap
from collections.abc import Mapping
from dataclasses import dataclass, field
from itertools import groupby
from typing import Any

#: the modifiers that say how a listing is shown, not what is written
CODE_MODIFIERS = frozenset(
    {
        "language",
        "lines",
        "function",
        "linenumbers",
        "highlight",
        "fontsize",
        "continuation",
    }
)

#: what a document writes for yes and no
YES = ("yes", "on", "true", "1")
NO = ("no", "off", "false", "0")

#: the names Pygments gives Python, for cutting out a function
PYTHON = ("python", "py", "python3", "py3", "sage", "bazel", "starlark")

#: numbers when the style names no colour for them
NUMBER_COLOUR = "888888"

#: a tab in a listing, in spaces: a slide has its own tab stops
TABSIZE = 4

#: what was said once per run (Pygments missing, ...)
_said: set[str] = set()


@dataclass
class Piece:
    """A stretch of one line in one look; ``color`` is None for the template's."""

    text: str
    color: str | None = None
    bold: bool | None = None
    italic: bool | None = None


@dataclass
class Listing:
    """What a back end writes, and how it paints it.

    ``text`` is written as any text is; ``lines`` holds the same text, one
    list of pieces per line. ``highlighted`` are indices into ``lines``.
    """

    text: str
    lines: list[list[Piece]]
    highlighted: set[int] = field(default_factory=set)
    highlight: str | None = None
    fontsize: float | None = None
    #: characters of the line number at the front of every line, 0 for none
    gutter: int = 0
    #: what a line broken for width starts its continuation with
    continuation: str = ""


def isCode(tag: Any, actions: Mapping[str, Any] | None) -> bool:
    """Whether a fill at *tag* with these modifiers is a listing.

    It is at a tag named ``text:code``, and wherever a modifier says how code
    is shown -- all of them but ``fontsize``, which a plain text might want.
    """
    if actions and any(name in actions for name in CODE_MODIFIERS - {"fontsize"}):
        return True
    return (
        tag is not None
        and getattr(tag, "ns", None) == "text"
        and getattr(tag, "name", None) == "code"
    )


def say(message: str, once: bool = False) -> None:
    if once:
        if message in _said:
            return
        _said.add(message)
    print(message)


def _words(actions: Mapping[str, Any] | None, name: str) -> str | None:
    action = (actions or {}).get(name)
    if action is None:
        return None
    words = action.words() if hasattr(action, "words") else str(action)
    return str(words).strip()


def _flag(actions: Mapping[str, Any] | None, name: str) -> bool:
    written = _words(actions, name)
    if written is None:
        return False
    if written.lower() in YES:
        return True
    if written.lower() not in NO:
        say(f"WARNING: {name} wants yes or no, not {written!r} -- taken as no")
    return False


def numbers(written: str, name: str) -> list[tuple[int, int | None]] | None:
    """``"3, 5-7, 10-"`` as ranges of line numbers; None if it cannot be read.

    A range open to the end has None as its last line.
    """
    ranges = []
    for part in written.split(","):
        part = part.strip()
        match = re.fullmatch(r"(\d*)\s*-\s*(\d*)|(\d+)", part)
        if not part or not match or part == "-":
            say(
                f"WARNING: {name} wants line numbers such as 3, 5-7 or 10-, "
                f"not {written!r} -- ignored"
            )
            return None
        if match.group(3):
            ranges.append((int(match.group(3)), int(match.group(3))))
        else:
            first = int(match.group(1)) if match.group(1) else 1
            last = int(match.group(2)) if match.group(2) else None
            ranges.append((first, last))
    return ranges


def fontsizeOf(actions: Mapping[str, Any] | None) -> float | None:
    written = _words(actions, "fontsize")
    if written is None:
        return None
    match = re.fullmatch(r"(\d+(?:\.\d*)?|\.\d+)\s*(pt)?", written.lower())
    if not match or float(match.group(1)) <= 0:
        say(
            f"WARNING: fontsize wants a size in points such as 12pt, "
            f"not {written!r} -- the template's size is kept"
        )
        return None
    return float(match.group(1))


def _function(code: str, name: str) -> tuple[int, int] | None:
    """First and last line of the function or class *name* in Python *code*."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError) as error:  # ValueError: a NUL byte
        say(
            f"WARNING: function {name!r} not looked for: the code is no Python "
            f"this interpreter reads ({error}) -- "
            "the whole text is shown"
        )
        return None
    body: list[ast.stmt] = tree.body
    found: ast.stmt | None = None
    for part in name.split("."):
        found = next(
            (
                node
                for node in body
                if isinstance(
                    node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
                )
                and node.name == part
            ),
            None,
        )
        if found is None:
            say(f"WARNING: function {name!r} not found -- the whole text is shown")
            return None
        body = found.body  # pyright: ignore[reportAttributeAccessIssue]
    assert found is not None
    decorators = [d.lineno for d in getattr(found, "decorator_list", [])]
    return min([found.lineno, *decorators]), found.end_lineno or found.lineno


def excerpt(
    code: str, actions: Mapping[str, Any] | None, python: bool
) -> tuple[list[str], int]:
    """The lines to show and the number of the first; an excerpt is dedented."""
    lines = code.expandtabs(TABSIZE).split("\n")
    first, last = 1, len(lines)

    function = _words(actions, "function")
    wanted = _words(actions, "lines")
    if function and wanted:
        say("WARNING: both function and lines are given -- function is used")
    if function:
        if not python:
            say(
                f"WARNING: function {function!r} can only be looked for in "
                "Python -- the whole text is shown"
            )
        elif span := _function(code, function):
            first, last = span
    elif wanted:
        ranges = numbers(wanted, "lines")
        if ranges and len(ranges) > 1:
            say(
                f"WARNING: lines takes one range, not {wanted!r} -- the whole "
                "text is shown"
            )
        elif ranges:
            first, end = ranges[0]
            last = len(lines) if end is None else min(end, len(lines))
            if first > last:
                say(
                    f"WARNING: lines {wanted!r} are not in the text, which has "
                    f"{len(lines)} -- the whole text is shown"
                )
                first, last = 1, len(lines)

    shown = "\n".join(lines[first - 1 : last])
    if (first, last) != (1, len(lines)):
        # a piece cut out of a file starts at the margin; a whole file is
        # shown as written (fixed-form Fortran counts its columns)
        shown = textwrap.dedent(shown)
    return shown.split("\n"), first


def _lexer(language: str | None, filename: str | None) -> Any:
    """The Pygments lexer, or None (and said why)."""
    try:
        from pygments.lexers import get_lexer_by_name, get_lexer_for_filename
        from pygments.util import ClassNotFound
    except ImportError:
        say(
            "WARNING: source code is shown without colours: Pygments is not "
            "installed (pip install Scriptum-Report[code])",
            once=True,
        )
        return None
    # blank lines at the start stay, or the colours slip to other lines
    try:
        if language:
            return get_lexer_by_name(
                language, stripnl=False, stripall=False, ensurenl=False
            )
        if filename:
            return get_lexer_for_filename(
                filename, stripnl=False, stripall=False, ensurenl=False
            )
    except ClassNotFound:
        if language:
            say(
                f"WARNING: Pygments knows no language {language!r} -- the "
                "code is shown without colours"
            )
        else:
            say(
                f"WARNING: no language for {filename!r}: name one with "
                "'language' -- the code is shown without colours"
            )
        return None
    say(
        "WARNING: a listing needs a 'language' when it does not come from a "
        "file -- the code is shown without colours"
    )
    return None


def _style(name: str) -> Any:
    from pygments.styles import get_style_by_name
    from pygments.util import ClassNotFound

    try:
        return get_style_by_name(name)
    except ClassNotFound:
        say(f"WARNING: Pygments knows no style {name!r} -- 'default' is used")
        return get_style_by_name("default")


def _hex(colour: Any) -> str | None:
    colour = str(colour or "").lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{6}", colour):
        return colour.upper()
    if re.fullmatch(r"[0-9a-fA-F]{3}", colour):
        return "".join(c * 2 for c in colour).upper()
    return None


def colour(lines: list[str], lexer: Any, look: Any) -> list[list[Piece]]:
    """Every line as pieces in the colours of the style *look*."""
    from pygments import lex

    coloured: list[list[Piece]] = [[]]
    for token, text in lex("\n".join(lines), lexer):
        # a style names only some token types; the others look like a parent
        while not look.styles_token(token) and token.parent is not None:
            token = token.parent
        fmt = look.style_for_token(token)
        for i, part in enumerate(text.split("\n")):
            if i:
                coloured.append([])
            if part:
                coloured[-1].append(
                    Piece(part, _hex(fmt["color"]), fmt["bold"], fmt["italic"])
                )
    # the lexer may have added a line break at the end; the text did not
    coloured = coloured[: len(lines)]
    while len(coloured) < len(lines):
        coloured.append([Piece(lines[len(coloured)])])
    # a line Pygments split differently than the text keeps its own words
    return [
        pieces if "".join(p.text for p in pieces) == line else [Piece(line)]
        for pieces, line in zip(coloured, lines, strict=True)
    ]


def listing(
    content: str,
    tag: Any = None,
    actions: Mapping[str, Any] | None = None,
    filename: str | None = None,
) -> Listing:
    """The listing a fill at *tag* makes of *content*.

    *filename* names the file the content was read from, which says the
    language when no ``language`` is given. The style is the tag's
    ``style=`` argument, or Pygments' ``default``.
    """
    language = _words(actions, "language") or None
    python = (language or "").lower() in PYTHON or (
        language is None
        and bool(filename)
        and str(filename).lower().endswith((".py", ".pyw"))
    )
    shown, first = excerpt(content.rstrip("\n"), actions, python)

    lexer = _lexer(language, filename)
    args = getattr(tag, "args", None) or {}
    look = _style(str(args.get("style") or "default")) if lexer else None
    if lexer:
        lines = colour(shown, lexer, look)
    else:
        lines = [[Piece(line)] if line else [] for line in shown]

    gutter = 0
    if _flag(actions, "linenumbers"):
        width = len(str(first + len(shown) - 1))
        gutter = width + 2
        tint = _hex(getattr(look, "line_number_color", None)) or NUMBER_COLOUR
        lines = [
            [Piece(f"{first + i:>{width}}  ", tint, False, False), *pieces]
            for i, pieces in enumerate(lines)
        ]

    highlighted: set[int] = set()
    if (wanted := _words(actions, "highlight")) and (
        ranges := numbers(wanted, "highlight")
    ):
        last = first + len(shown) - 1
        for low, high in ranges:
            for number in range(low, (last if high is None else high) + 1):
                if first <= number <= last:
                    highlighted.add(number - first)
        if not highlighted:
            say(
                f"WARNING: highlight {wanted!r} names no line shown "
                f"({first}-{last}) -- nothing is highlighted"
            )
    tint = _hex(getattr(look, "highlight_color", None)) or "FFFFCC"

    return Listing(
        text="\n".join("".join(p.text for p in pieces) for pieces in lines),
        lines=lines,
        highlighted=highlighted,
        highlight=tint,
        fontsize=fontsizeOf(actions),
        gutter=gutter,
        continuation=_words(actions, "continuation") or "",
    )


#: how far a continued line is indented past the line it continues
STEP = 4


def _prefix(listing: Listing, line: str, room: int) -> str:
    """What a continuation of *line* starts with: the gutter left blank, the
    line's own indent, and the mark at the end of a step of indent."""
    mark = listing.continuation
    slot = f"{mark:>{STEP}}" if len(mark) < STEP else mark + " "
    body = line[listing.gutter :]
    indent = body[: len(body) - len(body.lstrip(" "))]
    prefix = " " * listing.gutter + indent + slot
    if len(prefix) > room // 2:  # deep code: no indent, so a line stays a line
        prefix = " " * listing.gutter + slot
    return prefix


def wrapped(listing: Listing, width: int) -> Listing:
    """*listing* with every line longer than *width* characters broken.

    A continuation keeps its colours and starts with :func:`_prefix`. The
    highlight follows its line onto the continuations; a broken line is cut
    where the width ends, not between words: code has no words to break at
    that would not change how it reads.
    """
    if width < 1:
        return listing
    lines: list[list[Piece]] = []
    highlighted: set[int] = set()
    for index, pieces in enumerate(listing.lines):
        text = "".join(p.text for p in pieces)
        start = len(lines)
        if len(text) <= width:
            lines.append(pieces)
        else:
            prefix = _prefix(listing, text, width)
            room = max(1, width - len(prefix))
            chars = [(c, p) for p in pieces for c in p.text]
            cuts = [(0, width)]
            at = width
            while at < len(chars):
                cuts.append((at, at + room))
                at += room
            for number, (low, high) in enumerate(cuts):
                part = [Piece(prefix, NUMBER_COLOUR, False, False)] if number else []
                for look, run in groupby(chars[low:high], key=lambda c: c[1]):
                    text = "".join(char for char, _ in run)
                    part.append(Piece(text, look.color, look.bold, look.italic))
                lines.append(part)
        if index in listing.highlighted:
            highlighted.update(range(start, len(lines)))
    return Listing(
        text="\n".join("".join(p.text for p in pieces) for pieces in lines),
        lines=lines,
        highlighted=highlighted,
        highlight=listing.highlight,
        fontsize=listing.fontsize,
        gutter=listing.gutter,
        continuation=listing.continuation,
    )
