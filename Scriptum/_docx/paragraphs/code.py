#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""Paint a listing over the run a Word fill wrote it into.

Word keeps a listing in the paragraph of its tag: the lines are separated by
line breaks, so the paragraph's style -- font, shading, border, spacing --
holds for the whole of it. The run that took the text is replaced by one run
per coloured piece, each a copy of it, so its own character format stays;
set are only colour, bold, italic, ``noProof``, the size a ``fontsize`` asks
for and the shading of a highlighted line.
"""

from copy import deepcopy
from typing import Any

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from docx.text.run import Run

from ...element.code import Listing, Piece

#: what follows w:shd in a run's properties
AFTER_SHADING = tuple(
    "w:" + name
    for name in (
        "fitText",
        "vertAlign",
        "rtl",
        "cs",
        "em",
        "lang",
        "eastAsianLayout",
        "specVanish",
        "oMath",
    )
)


def paintListing(run: Any, listing: Listing) -> bool:
    """Replace *run*, which holds the listing's text, by its coloured runs.

    False where the run holds anything else, in which case nothing changes.
    """
    if run.text != listing.text:
        return False
    r = run._r
    sample = deepcopy(r)
    for child in list(sample):
        if child.tag != qn("w:rPr"):
            sample.remove(child)

    built = []
    for i, pieces in enumerate(listing.lines):
        if i:
            brk = deepcopy(sample)
            brk.append(OxmlElement("w:br"))
            _size(brk, listing)
            built.append(brk)
        for piece in pieces:
            copy = deepcopy(sample)
            new = Run(copy, run._parent)
            new.text = piece.text
            _look(new, piece, listing, i in listing.highlighted)
            built.append(copy)

    for copy in built:
        r.addprevious(copy)
    r.getparent().remove(r)
    return True


def _size(r: Any, listing: Listing) -> None:
    if listing.fontsize:
        Run(r, None).font.size = Pt(listing.fontsize)  # pyright: ignore[reportArgumentType]


def _look(run: Any, piece: Piece, listing: Listing, highlighted: bool) -> None:
    font = run.font
    font.no_proof = True
    if piece.color:
        font.color.rgb = RGBColor.from_string(piece.color)
    if piece.bold:
        font.bold = True
    if piece.italic:
        font.italic = True
    _size(run._r, listing)
    if highlighted and listing.highlight:
        rPr = run._r.get_or_add_rPr()
        old = rPr.find(qn("w:shd"))
        if old is not None:
            rPr.remove(old)
        shading = OxmlElement("w:shd")
        shading.set(qn("w:val"), "clear")
        shading.set(qn("w:color"), "auto")
        shading.set(qn("w:fill"), listing.highlight)
        rPr.insert_element_before(shading, *AFTER_SHADING)
