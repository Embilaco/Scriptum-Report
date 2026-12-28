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


# ------------------------------------------------------------------ fitting


def _style_chain(paragraph: Any) -> list[Any]:
    chain, style = [], paragraph.style
    while style is not None:
        chain.append(style)
        style = style.base_style
    return chain


def _size_and_family(run: Any, paragraph: Any) -> tuple[float, str]:
    """The size and font family the run is written in, inherited or not."""
    size, family = run.font.size, run.font.name
    for style in _style_chain(paragraph):
        size = size or style.font.size
        family = family or style.font.name
    if size is None:
        size = _default_size(paragraph)
    return (size.pt if size is not None else 11.0), family or ""


def _default_size(paragraph: Any) -> Any:
    """The document default size (w:docDefaults), or None."""
    styles = paragraph.part.document.styles.element
    sz = styles.find(
        f"{qn('w:docDefaults')}/{qn('w:rPrDefault')}/{qn('w:rPr')}/{qn('w:sz')}"
    )
    if sz is None:
        return None
    return Pt(int(sz.get(qn("w:val"))) / 2)


def _border_space(paragraph: Any) -> float:
    """Points a paragraph border takes from the width: its space and line."""
    for pPr in [paragraph._p.pPr] + [s.element.pPr for s in _style_chain(paragraph)]:
        border = pPr.find(qn("w:pBdr")) if pPr is not None else None
        if border is not None:
            taken = 0.0
            for side in ("w:left", "w:right"):
                line = border.find(qn(side))
                if line is not None:
                    taken += int(line.get(qn("w:space"), "0"))
                    taken += int(line.get(qn("w:sz"), "0")) / 8
            return taken
    return 0.0


def _indents(paragraph: Any) -> float:
    taken = 0.0
    for side in ("left_indent", "right_indent"):
        value = getattr(paragraph.paragraph_format, side)
        for style in _style_chain(paragraph):
            value = (
                value if value is not None else getattr(style.paragraph_format, side)
            )
        taken += value.pt if value is not None else 0.0
    return taken


def textWidth(document: Any, paragraph: Any) -> float:
    """Points a line of *paragraph* has: the narrowest page of the document,
    less the paragraph's indents and border."""
    widths = [
        (s.page_width - s.left_margin - s.right_margin) / 12700
        for s in document.sections
        if s.page_width is not None
    ]
    return min(widths or [451.0]) - _indents(paragraph) - _border_space(paragraph)


def fitListing(run: Any, code: Listing, fit: Any, where: str) -> Listing:
    """Fit the listing written into *run*: shrunk to its line, broken below
    the smallest size, kept on one page when it is short. Word lets the
    height run on, so only the width is fitted. Returns the listing to paint;
    the run holds its text."""
    from ...element.code import wrapped
    from ...element.fit import estimate, fitCode, overflowing

    paragraph = run._parent
    start, family = _size_and_family(run, paragraph)
    fitted = fitCode(
        code.text.split("\n"),
        code.fontsize or start,
        textWidth(paragraph.part.document, paragraph),
        None,
        fit,
        estimate(family, True),
        fixed=code.fontsize is not None,
    )
    if fitted.breakat:
        code = wrapped(code, fitted.breakat)
        run.text = code.text
    if fitted.size != start:
        code.fontsize = fitted.size
    if not fitted.fits:
        overflowing(where, fitted, fit)
    if len(code.lines) <= fit.keeptogether:
        paragraph.paragraph_format.keep_together = True
    return code
