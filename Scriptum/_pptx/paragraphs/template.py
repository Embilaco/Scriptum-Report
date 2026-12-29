#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""Paragraph template helpers."""

import re
from copy import deepcopy
from typing import Any

from pptx.oxml.ns import qn

from ...element.base import replaceTextInRuns
from ...element.code import fontsizeOf, isCode, listing
from ...element.fit import current
from ...tag.tag import RECOMPILEFLAGS, getReTag
from ..base import paintRun
from ..template_utils import (
    compute_template_bounds,
    resolve_template_box,
)
from .code import paintListing
from .fitting import Box, fitListing, fitText, place

#: the kinds of value whose text comes from a file and is fitted to its box
FROM_FILE = ("file", "parfile")

debug = True

jumpingfox = "The quick brown fox jumps over the lazy dog"
foxre = re.compile(jumpingfox, flags=RECOMPILEFLAGS)

#: how every attribute that names a relationship starts
RELATION = qn("r:id").removesuffix("id")


class TextTemplate:
    """A template describing how to duplicate text elements.
    where the shapes could be either a list with
    - a single shape
    - multiple shapes
    groupshapes do not exist anymore on this level, so we have to compute overall
    top, left, width, height from all shapes
    """

    def __init__(self, shapes):

        self.elements = shapes
        #: (text box, tag) for every box copyAndFill placed -- read by the
        #: text-fit check once the report is filled
        self.placed = []

        bounds = compute_template_bounds(shapes)
        self.top = bounds.top
        self.left = bounds.left
        self.width = bounds.width
        self.height = bounds.height

        for element in self.elements:
            element.storeAttributes()
            element.attrs.top -= self.top
            element.attrs.left -= self.left

    def copyAndFill(self, slide, baseshape, value, actions) -> None:
        """do the full copy and fill operation
        this will return nothing as it fills all content

        slide - the slide to place content on
        baseshape - the shape that defines the size
        actions - defined actions from rdf that may modify positions or contain more
        value - the main value object, here a table-value
        """

        box = resolve_template_box(
            baseshape,
            self.width,
            self.height,
            actions,
            default_width="available",
            default_height="available",
        )

        value.load()

        # A file or a parameter that is not there says so where it stood,
        # the value classes answering with that note, and the run says it
        # too. What stood here was a `warning` string this function computed
        # and never used -- the fail action it was waiting for.
        if value.type == "parfile" and not value.object.exists:
            print(f"WARNING: {value.object.missing()} -- said where the value stood")
        elif value.type == "file" and not value.object.exists:
            print(
                f"WARNING: text file {value.object.filename!r} is not "
                f"there -- said where the value stood"
            )

        # the look is the template's, the width is not: it is the marker's or
        # the `width` of the document. Several boxes share it in the
        # proportions they were drawn in, so none runs into its neighbour.
        stretch = box.width / self.width if self.width else 1.0

        for element in self.elements:
            attrs = element.attrs

            element_top = int(box.top) + attrs.top
            element_left = int(box.left) + round(attrs.left * stretch)
            element_width = round(attrs.width * stretch)
            element_height = attrs.height

            shape = slide.shapes.add_textbox(
                element_left, element_top, element_width, element_height
            )

            copyLook(element.thing, shape)
            text_frame = shape.text_frame

            oldre = getReTag(element.tags[0])

            # the main element is the one without a "child"

            if not element.tags[0].child:
                # in this case we take the content from value
                content = str(value.object.content)
                replaceInFrame(text_frame, foxre, "")

            else:
                # words(), not str(): a child read from a file or a
                # parameter file is '' to str()
                modifier = actions.get(element.tags[0].child)
                content = "undefined" if modifier is None else modifier.words()

            # source code: cut, numbered and coloured below
            code = None
            missing = value.type in ("file", "parfile") and not value.object.exists
            main = not element.tags[0].child
            if main and isCode(element.tags[0], actions) and not missing:
                filename = getattr(value.object, "filename", None)
                code = listing(content, element.tags[0], actions, filename)

            # a text from a file -- code among them -- is fitted the way
            # PowerPoint fits: measured before the tag is replaced, since
            # the tag's run holds the template's size and font
            fitting = fitted = None
            fit = current("pptx")
            limit = attrs.height
            if main and (code is not None or value.type in FROM_FILE):
                fitting = Box(shape)
                if fit.grow:
                    limit = max(attrs.height, box.height - attrs.top)
                if code is not None:
                    code, fitted = fitListing(fitting, code, limit, fit)
                else:
                    fitted = fitText(
                        fitting, content.rstrip("\n"), limit, fit, fontsizeOf(actions)
                    )
            if code is not None:
                content = code.text

            # the break that ends a block scalar or a file is no line
            content = content.rstrip("\n")
            written = replaceInFrame(text_frame, oldre, content)
            self.placed.append((shape, element.tags[0].puretag))
            if not element.tags[0].child:
                # a color modifier paints the main text; child elements
                # (descriptions and friends) keep the template's own style
                paintRun(written, actions)
            splitLines(text_frame)
            if code is not None:
                paintListing(text_frame, code)

            if fitting is not None and fitted is not None:
                place(
                    fitting,
                    fitted,
                    content.count("\n") + 1,
                    limit,
                    fit,
                    element.tags[0].puretag,
                )
            # the sample is as high as its own lines: more of them take more,
            # as far as the marker goes
            elif more := content.count("\n"):
                sample = len(element.thing.text_frame.paragraphs)
                shape.height = max(
                    attrs.height,
                    min(
                        round(attrs.height * (sample + more) / sample),
                        box.height - attrs.top,
                    ),
                )


def copyLook(sample: Any, shape: Any) -> None:
    """Give the text box *shape* everything of *sample* but place and size.

    The text body comes over as a copy, so list style, bullets, wrapping and
    fonts are the template's own, and so do fill, outline, effects and the
    shape style, which may hold the colour of the text.
    """
    target, source = shape._element, sample._element
    target.replace(shape.text_frame._txBody, deepcopy(sample.text_frame._txBody))

    look = [child for child in source.spPr if child.tag != qn("a:xfrm")]
    # a placeholder may inherit its geometry; the box then keeps its own
    if any(child.tag in (qn("a:prstGeom"), qn("a:custGeom")) for child in look):
        for child in list(target.spPr):
            if child.tag != qn("a:xfrm"):
                target.spPr.remove(child)
        target.spPr.extend(deepcopy(look))

    style = source.find(qn("p:style"))
    if style is not None:
        target.spPr.addnext(deepcopy(style))

    # a link, a picture bullet or a picture fill is named by an id of the part
    # it stands in: the slide needs a relationship of its own
    for node in target.iter():
        for name, rid in node.attrib.items():
            if name.startswith(RELATION) and rid:
                rel = sample.part.rels[rid]
                node.set(
                    name,
                    shape.part.relate_to(
                        rel.target_ref if rel.is_external else rel.target_part,
                        rel.reltype,
                        rel.is_external,
                    ),
                )


def replaceInFrame(text_frame: Any, regex: re.Pattern[str], replace: str) -> Any:
    """Replace *regex* in every paragraph, the run that took it comes back.

    A tag never spans paragraphs. The text is read off the runs: a line break
    between them counts in ``paragraph.text`` and would shift the match.
    """
    written = None
    for paragraph in text_frame.paragraphs:
        runs = paragraph.runs
        text = "".join(run.text for run in runs)
        if regex.search(text):
            written = replaceTextInRuns(runs, text, regex, replace) or written
            for run in runs:
                if not run.text and len(paragraph.runs) > 1:
                    paragraph._p.remove(run._r)
    return written


def splitLines(text_frame: Any) -> None:
    """Make every line of a run a paragraph of its own, as a placeholder does.

    Each one keeps the properties of the paragraph and of the run it comes
    from, so every line of a list has its bullet. What the template holds
    behind the tag follows the last line.
    """
    for paragraph in text_frame.paragraphs:
        p = paragraph._p
        while (run := next((r for r in p.r_lst if "\n" in r.text), None)) is not None:
            first, _, rest = run.text.partition("\n")
            following = deepcopy(p)
            index = p.index(run)
            for child in list(following)[:index]:
                if child.tag != qn("a:pPr"):
                    following.remove(child)
            for child in list(p)[index + 1 :]:
                if child.tag != qn("a:endParaRPr"):
                    p.remove(child)
            run.text = first
            following.r_lst[0].text = rest
            p.addnext(following)
            p = following
