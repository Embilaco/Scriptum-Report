#
# part of:
#   S C R I P T U M
#
"""Does a filled text fit its box? -- a check that warns and changes nothing.

A text placeholder or a text box is filled with whatever the document says,
and PowerPoint does not shrink it on opening: ``auto_size`` only takes effect
once somebody edits the text. So an overlong fill shows as text running out
of its box, found by whoever looks at the slide. This check finds it at build
time and says so, one WARNING naming the tag; it never touches the shape or
its runs (``TextFrame.fit_text`` would: it rewrites every run to one font and
size).

The measuring is python-pptx's (``pptx.text.layout.TextFitter``, Pillow and a
TrueType file), which is not public API. It is used in :func:`measuredSize`
and nowhere else, so a change in python-pptx hits one function. The font file
is looked up by family; python-pptx knows where fonts live on Windows and
macOS only, so on Linux (WSL, CI) -- or for a family that is not installed --
there is nothing to measure with, and the check is skipped with a single NOTE
per report.
"""

from collections.abc import Iterable
from typing import Any

from ..tag import getTag

#: what a size, family, bold and italic of a text are measured with
Style = tuple[float, str, bool, bool]

#: python-pptx's default family, for runs that name none
DEFAULT_FAMILY = "Calibri"


def measuredSize(
    text: str, extents: tuple[int, int], max_size: int, font_file: str
) -> int | None:
    """The largest whole point size up to *max_size* at which *text* fits
    *extents* (EMU, margins taken off), or None if it fits at none.

    A box counts as at least one line high at *max_size*: a template's
    one-line field is often drawn lower than its line plus margins, and
    PowerPoint draws that line whole -- what overflows is more lines than
    the box holds, or a line wider than it.

    The one place that touches python-pptx's non-public text fitter. Its
    own search (``best_fit_font_size``) is not used: it raises TypeError as
    soon as one word is wider than the box at a size it tries, so the
    search is done here over its per-size test, such a size counting as
    one that does not fit.
    """
    from pptx.text.layout import TextFitter, _LineSource, _rendered_size

    width, height = extents
    line = _rendered_size("Ty", max_size, font_file)[1]
    fitter = TextFitter(_LineSource(text), (width, max(height, line)), font_file)
    test = fitter._fits_inside_predicate

    def fits(size: int) -> bool:
        try:
            return bool(test(size))
        except TypeError:  # a word wider than the box at this size
            return False

    best, low, high = None, 1, max_size
    while low <= high:
        size = (low + high) // 2
        if fits(size):
            best, low = size, size + 1
        else:
            high = size - 1
    return best


def findFontFile(family: str, bold: bool, italic: bool) -> str | None:
    """The TrueType file of a family on this system, or None.

    python-pptx raises OSError where it does not know the font directories
    (Linux) and KeyError for a family that is not installed.
    """
    from pptx.text.fonts import FontFiles

    try:
        return FontFiles.find(family, bold, italic)
    except (OSError, KeyError):
        return None


def _runStyles(text_frame: Any) -> list[Style]:
    """size, family, bold, italic of every run that states its size"""
    styles = []
    for paragraph in text_frame.paragraphs:
        for run in paragraph.runs:
            font = run.font
            if font.size is not None:
                styles.append(
                    (
                        font.size.pt,
                        font.name or "",
                        bool(font.bold),
                        bool(font.italic),
                    )
                )
    return styles


def _listStyle(text_frame: Any) -> Style | None:
    """the level-1 default size of the text body's own list style"""
    txBody = text_frame._txBody
    for lstStyle in txBody.findall(
        "{http://schemas.openxmlformats.org/drawingml/2006/main}lstStyle"
    ):
        for defRPr in lstStyle.iter(
            "{http://schemas.openxmlformats.org/drawingml/2006/main}defRPr"
        ):
            size = defRPr.get("sz")
            if size:
                latin = defRPr.find(
                    "{http://schemas.openxmlformats.org/drawingml/2006/main}latin"
                )
                family = latin.get("typeface", "") if latin is not None else ""
                return (int(size) / 100, family, False, False)
    return None


def textStyle(shape: Any) -> Style | None:
    """The style the text of *shape* is measured with, or None if unknown.

    With runs of different sizes the largest counts. A run that states no
    size inherits one; where the shape is a slide placeholder, the layout
    placeholder it comes from is asked next (its runs, then its list
    style). The master and the theme are not read: where nothing on the
    way states a size, the check is not made rather than guessed.
    """
    frames = [shape.text_frame]
    base = getattr(shape, "_base_placeholder", None)
    if base is not None and getattr(base, "has_text_frame", False):
        frames.append(base.text_frame)
    for frame in frames:
        styles = _runStyles(frame)
        if styles:
            size, family, bold, italic = max(styles, key=lambda s: s[0])
            return size, family or DEFAULT_FAMILY, bold, italic
    for frame in frames:
        style = _listStyle(frame)
        if style:
            return style[0], style[1] or DEFAULT_FAMILY, False, False
    return None


class FitCheck:
    """One per report: says once that it cannot measure, and keeps the font
    files it found."""

    def __init__(self) -> None:
        self.noted = False
        self.fonts: dict[tuple[str, bool, bool], str | None] = {}
        self.warnings: list[str] = []

    def check(self, shape: Any, where: str) -> str | None:
        """The warning for *shape* filled at tag *where*, printed, or None."""
        if not getattr(shape, "has_text_frame", False):
            return None
        from .paragraphs.fitting import FITTED

        if id(shape._element) in FITTED:
            return None  # fitted to its text, and said so if it could not be
        text_frame = shape.text_frame
        text = text_frame.text
        if not text.strip():
            return None
        style = textStyle(shape)
        if style is None:
            return None
        size, family, bold, italic = style
        key = (family, bold, italic)
        if key not in self.fonts:
            self.fonts[key] = findFontFile(family, bold, italic)
        font_file = self.fonts[key]
        if font_file is None:
            if not self.noted:
                self.noted = True
                print(
                    f"NOTE: text fit not checked: no font file for {family!r} "
                    "on this system"
                )
            return None
        written = int(size)
        width, _ = text_frame._extents
        if written < 1 or width <= 0:
            return None  # no box to measure against: narrower than its margins
        fits = measuredSize(text, text_frame._extents, written, font_file)
        if fits is not None and fits >= written:
            return None
        if fits is None:
            warning = (
                f"WARNING: text at {where!r} overflows its box: written at "
                f"{size:g} pt, fits at no size"
            )
        else:
            warning = (
                f"WARNING: text at {where!r} overflows its box: written at "
                f"{size:g} pt, fits at {fits} pt or less"
            )
        print(warning)
        self.warnings.append(warning)
        return warning

    def checkAll(self, filled: Iterable[tuple[Any, str]]) -> list[str]:
        """Check every (shape, tag) once; a shape left holding a tag was not
        filled and is not checked."""
        seen = set()
        found = []
        for shape, where in filled:
            if id(shape) in seen:
                continue
            seen.add(id(shape))
            if getTag(getattr(shape, "text", "") or ""):
                continue
            if warning := self.check(shape, where):
                found.append(warning)
        return found
