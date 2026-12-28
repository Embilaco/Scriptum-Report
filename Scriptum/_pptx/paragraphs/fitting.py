#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""A text from a file fitted into its slide box, the way PowerPoint fits.

The rules are back-end free (:mod:`Scriptum.element.fit`); this module
measures the box and the font and applies what they decide: the size of
every run, where a listing breaks, and the box height. A box at a marker
grows down to the marker's bottom and is marked "resize shape to fit text",
so it stays fitted when someone edits it; a placeholder keeps its size.
"""

from functools import cache
from typing import Any

from pptx.oxml.ns import qn
from pptx.util import Pt

from ...element.code import Listing, wrapped
from ...element.fit import (
    MONOSPACE,
    Fit,
    Fitted,
    Measure,
    estimate,
    fitCode,
    fitProse,
    lineHeight,
    overflowing,
)
from ..textfit import findFontFile, textStyle

EMU_PER_PT = 12700

#: the boxes fitted here in this run, by their element's id: the overflow
#: check leaves them to the fit, which has said already what does not fit
FITTED: set[int] = set()


@cache
def _pillow(font_file: str) -> Any:
    from PIL import ImageFont

    return ImageFont.truetype(font_file, 100)


def measureFor(family: str, bold: bool, italic: bool, monospace: bool) -> Measure:
    """How wide a text is in this font, measured where a font file is found."""
    if monospace and family.lower() not in MONOSPACE:
        # a code box that names no monospaced family: the widest estimate
        return estimate(None, True)
    font_file = findFontFile(family, bold, italic)
    if font_file is None:
        return estimate(family, monospace)
    font = _pillow(font_file)
    return lambda text, size: font.getlength(text) * size / 100


def _first_pPr(text_frame: Any) -> list[Any]:
    """The paragraph properties that decide spacing: the first paragraph's,
    then the text body's level-1 list style."""
    found = []
    paragraphs = text_frame._txBody.findall(qn("a:p"))
    if paragraphs is not None and len(paragraphs):
        pPr = paragraphs[0].find(qn("a:pPr"))
        if pPr is not None:
            found.append(pPr)
    lst = text_frame._txBody.find(qn("a:lstStyle"))
    if lst is not None and (lvl1 := lst.find(qn("a:lvl1pPr"))) is not None:
        found.append(lvl1)
    return found


def spacing(text_frame: Any) -> tuple[float, float]:
    """(line spacing as a factor, points a paragraph adds before and after)"""
    factor, gap = 1.0, 0.0
    seen_line = seen_before = seen_after = False
    for pPr in _first_pPr(text_frame):
        line = pPr.find(qn("a:lnSpc"))
        if not seen_line and line is not None:
            pct = line.find(qn("a:spcPct"))
            if pct is not None:
                factor = int(pct.get("val")) / 100000
                seen_line = True
        for name, seen in (("a:spcBef", seen_before), ("a:spcAft", seen_after)):
            space = pPr.find(qn(name))
            if not seen and space is not None:
                points = space.find(qn("a:spcPts"))
                if points is not None:
                    gap += int(points.get("val")) / 100
                if name == "a:spcBef":
                    seen_before = True
                else:
                    seen_after = True
    return factor, gap


def margins(text_frame: Any) -> tuple[int, int]:
    """(left + right, top + bottom) insets in EMU"""
    return (
        text_frame.margin_left + text_frame.margin_right,
        text_frame.margin_top + text_frame.margin_bottom,
    )


class Box:
    """A text box before it is filled: what a fit is measured against."""

    def __init__(self, shape: Any) -> None:
        self.shape = shape
        frame = shape.text_frame
        self.style = textStyle(shape)
        self.spacing, self.gap = spacing(frame)
        across, down = margins(frame)
        self.across, self.down = across, down
        self.width = max(0, shape.width - across) / EMU_PER_PT

    @property
    def size(self) -> float | None:
        return self.style[0] if self.style else None

    def measure(self, monospace: bool) -> Measure:
        _, family, bold, italic = self.style or (0, "", False, False)
        return measureFor(family, bold, italic, monospace)

    def room(self, height_emu: int) -> float:
        """Points of text a box *height_emu* high holds."""
        return max(0, height_emu - self.down) / EMU_PER_PT

    def height(self, fitted: Fitted, paragraphs: int) -> int:
        """The box height PowerPoint's fit would give the text, in EMU."""
        points = fitted.lines * lineHeight(fitted.size, self.spacing)
        return self.down + round((points + paragraphs * self.gap) * EMU_PER_PT)


def fitListing(
    box: Box, code: Listing, limit_emu: int | None, fit: Fit
) -> tuple[Listing, Fitted | None]:
    """The listing to write in *box*, broken for width, and how it fits.

    *limit_emu* is the most the box may be high (None: a placeholder's own
    height). A box whose size is unknown is left as it is.
    """
    start = code.fontsize or box.size
    if start is None:
        return code, None
    height = box.room(limit_emu if limit_emu is not None else box.shape.height)
    fitted = fitCode(
        code.text.split("\n"),
        start,
        box.width,
        height,
        fit,
        box.measure(True),
        fixed=code.fontsize is not None,
        spacing=box.spacing,
        gap=box.gap,
    )
    if fitted.breakat:
        code = wrapped(code, fitted.breakat)
    if fitted.size != box.size:
        code.fontsize = fitted.size
    return code, fitted


def fitText(
    box: Box,
    text: str,
    limit_emu: int | None,
    fit: Fit,
    fontsize: float | None = None,
) -> Fitted | None:
    """How a prose text from a file fits *box*; a *fontsize* the value asks
    for is taken as written."""
    start = fontsize or box.size
    if start is None:
        return None
    height = box.room(limit_emu if limit_emu is not None else box.shape.height)
    return fitProse(
        text.split("\n"),
        start,
        box.width,
        height,
        fit,
        box.measure(False),
        fixed=fontsize is not None,
        spacing=box.spacing,
        gap=box.gap,
    )


def setSize(text_frame: Any, size: float) -> None:
    """Every run, and the end of every paragraph, at *size* points."""
    for paragraph in text_frame.paragraphs:
        for run in paragraph.runs:
            run.font.size = Pt(size)
        end = paragraph._p.find(qn("a:endParaRPr"))
        if end is not None:
            end.set("sz", str(round(size * 100)))


def resizeToFit(text_frame: Any, fitting: str = "a:spAutoFit") -> None:
    """Mark the box "resize shape to fit text", as PowerPoint's own fit --
    or, with ``a:noAutofit``, keep it at the size it was given."""
    bodyPr = text_frame._txBody.find(qn("a:bodyPr"))
    if bodyPr is None:
        return
    for name in ("a:noAutofit", "a:normAutofit", "a:spAutoFit"):
        for old in bodyPr.findall(qn(name)):
            bodyPr.remove(old)
    mark = bodyPr.makeelement(qn(fitting), {})
    # after the shape's 3D/scene children would be wrong: autofit comes first
    first = next(
        (c for c in bodyPr if c.tag in (qn("a:scene3d"), qn("a:sp3d"), qn("a:flatTx"))),
        None,
    )
    if first is not None:
        first.addprevious(mark)
    else:
        bodyPr.append(mark)


def place(
    box: Box,
    fitted: Fitted,
    paragraphs: int,
    limit_emu: int | None,
    fit: Fit,
    where: str,
) -> None:
    """Give a filled box its height: PowerPoint's fit, as far as *limit_emu*;
    a placeholder (*limit_emu* None) keeps its own."""
    FITTED.add(id(box.shape._element))
    if fitted.size != box.size:
        setSize(box.shape.text_frame, fitted.size)
    if not fitted.fits:
        overflowing(where, fitted, fit)
    if limit_emu is None:
        return
    box.shape.height = min(box.height(fitted, paragraphs), limit_emu)
    # a text that runs over stays at the marker's bottom when edited too
    resizeToFit(box.shape.text_frame, "a:spAutoFit" if fitted.fits else "a:noAutofit")
