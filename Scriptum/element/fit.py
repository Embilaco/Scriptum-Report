#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""How a text from a file is fitted into its box -- the rules, back-end free.

PowerPoint's own fit ("resize shape to fit text") makes a box as high as its
insets plus its lines, a line being the font size times 1.2 times the line
spacing, a wrapped line counting as a line. Measured against PowerPoint on
2026-12-28 this agreed to 0.05 cm whenever no line wrapped; what was missing
was the count of wrapped lines, which a back end measures with the font and
hands in here as a *measure* function.

What happens when a text does not fit is the document's (``_scriptum_: fit:``,
see :class:`Fit`), in this order:

1. too wide -- prose wraps as it always does; code is shrunk until its
   longest line fits, down to ``minsize``, and below that wraps (``wrap``);
2. too high -- a box at a marker grows down to the marker's bottom
   (``grow``), a placeholder keeps its size; then the text is shrunk, down
   to ``minsize``;
3. still too high -- it stays at ``minsize`` and runs over, and the run says
   so (``overflow: warn``) or fails (``overflow: error``). Nothing is cut.

A fit never enlarges: a short text keeps the template's size and its box
just gets shorter. A ``fontsize`` given on the value is taken as written.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from math import floor
from typing import Any

#: a line of text is this many times its font size high (single spacing)
LINE = 1.2

#: the smallest size a text is shrunk to, by document type
MINSIZE = {"pptx": 10.0, "docx": 8.0}

#: a step of shrinking, in points
STEP = 0.5

#: the advance of one character of a monospaced family, in em -- used where
#: no font file can be measured (Linux, CI); unknown families take the widest
MONOSPACE = {
    "consolas": 0.55,
    "courier new": 0.6,
    "courier": 0.6,
    "lucida console": 0.6,
    "menlo": 0.602,
    "dejavu sans mono": 0.602,
    "liberation mono": 0.6,
    "cascadia code": 0.586,
    "cascadia mono": 0.586,
    "source code pro": 0.6,
}
MONOSPACE_DEFAULT = 0.6

#: the average advance of prose, in em, where nothing can be measured
PROSE = 0.5


@dataclass
class Fit:
    """The fit settings of one document (``_scriptum_: fit:``)."""

    minsize: float = 10.0
    wrap: bool = True
    grow: bool = True
    keeptogether: int = 15
    overflow: str = "warn"


def fitOf(written: Mapping[str, Any] | None, documenttype: str | None) -> Fit:
    """The fit of a document: what it wrote, the rest by its type."""
    fit = Fit(minsize=MINSIZE.get(documenttype or "", MINSIZE["pptx"]))
    for name, value in (written or {}).items():
        setattr(fit, name, value)
    return fit


_current: dict[str, Fit] = {}


def use(fit: Fit, kind: str) -> None:
    """Make *fit* the one the *kind* back end fits with until the next."""
    _current[kind] = fit


def current(kind: str) -> Fit:
    """The fit the *kind* back end uses now: the document's, or defaults."""
    return _current.get(kind) or fitOf(None, kind)


#: how wide a text is at a size, in points: (text, size) -> width
Measure = Callable[[str, float], float]


def estimate(family: str | None, monospace: bool) -> Measure:
    """A measure by character counts, for where no font file is at hand."""
    em = (
        MONOSPACE.get((family or "").lower(), MONOSPACE_DEFAULT) if monospace else PROSE
    )
    return lambda text, size: len(text) * em * size


def lineHeight(size: float, spacing: float = 1.0) -> float:
    return size * LINE * spacing


def wrappedLines(
    paragraphs: list[str], width: float, size: float, measure: Measure
) -> int:
    """How many lines *paragraphs* take at *size* in *width* points, broken
    between words the way PowerPoint and Word break prose; a word wider than
    the line takes a line of its own."""
    count = 0
    for paragraph in paragraphs:
        words = paragraph.split(" ")
        lines, line = 1, ""
        for word in words:
            trial = f"{line} {word}" if line else word
            if not line or measure(trial, size) <= width:
                line = trial
            else:
                lines += 1
                line = word
        count += lines
    return count


@dataclass
class Fitted:
    """What a fit decided: the size, where code breaks, and whether it fits."""

    size: float
    breakat: int | None  # characters per line code is broken at, or None
    lines: int  # lines the text takes, wrapped ones counted
    fits: bool


def sizes(start: float, fit: Fit, fixed: bool) -> list[float]:
    """The sizes tried, largest first: only *start* if the size is fixed."""
    if fixed or start <= fit.minsize:
        return [start]
    tried, size = [], start
    while size > fit.minsize:
        tried.append(size)
        size = round(size - STEP, 2)
    return [*tried, fit.minsize]


def fitCode(
    lines: list[str],
    start: float,
    width: float,
    height: float | None,
    fit: Fit,
    measure: Measure,
    fixed: bool = False,
    spacing: float = 1.0,
    gap: float = 0.0,
) -> Fitted:
    """The size a listing of *lines* is written at in a box *width* points
    wide and at most *height* high (None: as high as it needs).

    Shrunk for width first, then for height; broken for width only at the
    smallest size. *gap* is the space a paragraph adds before and after.
    """
    longest = max((len(line) for line in lines), default=0)
    last = None
    for size in sizes(start, fit, fixed):
        per = measure("M", size)
        room = floor(width / per) if per > 0 else longest
        breakat = None
        count = len(lines)
        if longest > room:
            if size > fit.minsize and not fixed:
                continue
            if fit.wrap and room > 0:
                breakat = room
                count = sum(max(1, -(-len(line) // room)) for line in lines)
        high = count * lineHeight(size, spacing) + len(lines) * gap
        wide = longest <= room or breakat is not None
        last = Fitted(size, breakat, count, wide and (height is None or high <= height))
        if last.fits:
            return last
    return last or Fitted(start, None, len(lines), True)


def fitProse(
    paragraphs: list[str],
    start: float,
    width: float,
    height: float | None,
    fit: Fit,
    measure: Measure,
    fixed: bool = False,
    spacing: float = 1.0,
    gap: float = 0.0,
) -> Fitted:
    """The size a prose text is written at: shrunk only for height."""
    last = None
    for size in sizes(start, fit, fixed):
        count = wrappedLines(paragraphs, width, size, measure)
        high = count * lineHeight(size, spacing) + len(paragraphs) * gap
        last = Fitted(size, None, count, height is None or high <= height)
        if last.fits:
            return last
    return last or Fitted(start, None, len(paragraphs), True)


class Overflow(Exception):
    """A text did not fit at the smallest size, and the document said
    ``overflow: error``."""


def overflowing(where: str, fitted: Fitted, fit: Fit) -> str:
    """Say that the text at *where* runs over its box -- or fail."""
    message = (
        f"text at {where!r} does not fit its box even at {fitted.size:g} pt "
        f"({fitted.lines} lines) -- shorten it, e.g. with lines: or function:"
    )
    if fit.overflow == "error":
        raise Overflow(message)
    print(f"WARNING: {message}")
    return message
