#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""Paint a listing over the text a slide shape already holds.

The text is written as any text is -- one paragraph per line -- and then each
line is rebuilt as one run per coloured piece. Every run is a copy of the run
the code was written into, so font, size and everything else the template
gave it stay; set are only colour, bold, italic, ``noProof``, the size a
``fontsize`` asks for and the highlight of a highlighted line. Text the
template holds around the code in the same paragraph keeps its own runs.
"""

from copy import deepcopy
from typing import Any

from pptx.dml.color import RGBColor
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.text.text import _Run
from pptx.util import Pt

from ...element.code import Listing, Piece

#: what follows a:highlight in a run's properties
AFTER_HIGHLIGHT = tuple(
    "a:" + name
    for name in (
        "uLnTx",
        "uLn",
        "uFillTx",
        "uFill",
        "latin",
        "ea",
        "cs",
        "sym",
        "hlinkClick",
        "hlinkMouseOver",
        "rtl",
        "extLst",
    )
)


def _where(texts: list[str], lines: list[str]) -> tuple[int, list[int]] | None:
    """The first paragraph of the code and where in each line it starts."""
    count = len(lines)
    for first in range(len(texts) - count + 1):
        window = texts[first : first + count]
        if count == 1:
            if (at := window[0].find(lines[0])) >= 0:
                return first, [at]
            continue
        if not window[0].endswith(lines[0]) or not window[-1].startswith(lines[-1]):
            continue
        if window[1:-1] != lines[1:-1]:
            continue
        return first, [len(window[0]) - len(lines[0])] + [0] * (count - 1)
    return None


def paintListing(text_frame: Any, listing: Listing) -> bool:
    """Rebuild the paragraphs of *text_frame* that hold the listing.

    False if the text was not found as written, in which case nothing changes.
    """
    lines = listing.text.split("\n")
    paragraphs = list(text_frame.paragraphs)
    found = _where([p.text for p in paragraphs], lines)
    if found is None:
        return False
    first, starts = found
    for i, (line, start) in enumerate(zip(lines, starts, strict=True)):
        paragraph = paragraphs[first + i]
        _rebuild(
            paragraph,
            start,
            start + len(line),
            listing.lines[i],
            listing,
            i in listing.highlighted,
        )
    return True


def _rebuild(
    paragraph: Any,
    start: int,
    end: int,
    pieces: list[Piece],
    listing: Listing,
    highlighted: bool,
) -> None:
    p = paragraph._p
    if p.find(qn("a:br")) is not None or p.find(qn("a:fld")) is not None:
        return  # a line break or a field inside: the offsets do not hold
    runs = list(p.r_lst)
    spans, at = [], 0
    for run in runs:
        spans.append((run, at, at + len(run.text)))
        at += len(run.text)

    if listing.fontsize:
        # an empty line is as high as its end mark says
        end_mark = p.find(qn("a:endParaRPr"))
        if end_mark is None:
            end_mark = p.get_or_add_endParaRPr()
        end_mark.set("sz", str(round(listing.fontsize * 100)))
    if not runs:
        return
    if not pieces and not at:
        # an empty line keeps its empty run, whose size sets its height
        for run in runs:
            if listing.fontsize:
                _Run(run, paragraph).font.size = Pt(listing.fontsize)
        return

    sample = next((r for r, a, b in spans if a <= start < b), None)
    if sample is None:
        sample = runs[-1] if start >= at else runs[0]

    built = []
    for run, a, b in spans:
        if a < start:
            copy = deepcopy(run)
            copy.text = run.text[: min(b, start) - a]
            built.append(copy)
    for piece in pieces:
        copy = deepcopy(sample)
        copy.text = piece.text
        _look(_Run(copy, paragraph), piece, listing, highlighted)
        built.append(copy)
    for run, a, b in spans:
        if b > end:
            copy = deepcopy(run)
            copy.text = run.text[max(a, end) - a :]
            built.append(copy)

    for run in runs:
        p.remove(run)
    end_mark = p.find(qn("a:endParaRPr"))
    for copy in built:
        if end_mark is not None:
            end_mark.addprevious(copy)
        else:
            p.append(copy)


def _look(run: Any, piece: Piece, listing: Listing, highlighted: bool) -> None:
    font = run.font
    rPr = run._r.get_or_add_rPr()
    rPr.set("noProof", "1")
    if piece.color:
        font.color.rgb = RGBColor.from_string(piece.color)
    if piece.bold:
        font.bold = True
    if piece.italic:
        font.italic = True
    if listing.fontsize:
        font.size = Pt(listing.fontsize)
    if highlighted and listing.highlight:
        old = rPr.find(qn("a:highlight"))
        if old is not None:
            rPr.remove(old)
        mark = OxmlElement("a:highlight")
        colour = OxmlElement("a:srgbClr")
        colour.set("val", listing.highlight)
        mark.append(colour)
        rPr.insert_element_before(mark, *AFTER_HIGHLIGHT)
