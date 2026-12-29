#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

from collections.abc import Sequence
from typing import Any

from pptx.dml.color import RGBColor
from pptx.util import Pt

from ..element import Element
from ..element.code import CODE_MODIFIERS, fontsizeOf, isCode, listing
from ..element.fit import current
from ..rdf.tasks import ReportTask
from ..tag.tag import CLOSING, OPENING, Tag
from .attrs import ShapeAttrs


class PptElement(Element):
    """all types of elements with some metadata for POWERPOINT documents
    unique ID - shape_id+layout/slidename
    highlevel element - python-pptx
    lowlever xml element - python-pptx, lxml
    objecttype:
        shape,
        ?table,
        groupshape
    """

    def __init__(self, shape: Any):
        super().__init__()
        self.id = shape.shape_id
        self.thing = shape
        self.isplaceholder = shape.is_placeholder
        self.tags = None

    def storeAttributes(self) -> None:
        """store attributes for future copy"""
        self.attrs = ShapeAttrs(self.thing)


def replaceById(text: str) -> str:
    """generate a unique ID from text

    @TODO: is that still required? cross check with function getSimpleTag!
    """

    _all = text.lower().replace(OPENING, "").replace(CLOSING, "").split()
    tagId = ":".join(_all)
    return tagId


def extractFontAndDecorators(paragraph: Any) -> dict[str, Any]:
    """extract everything required...
    tested for pptx only

    @todo: retest if really required!
    """
    rPr = paragraph._p.r_lst[0].get_or_add_rPr()

    fad = {
        name: val
        for name, val in rPr.items()
        if name in ["sz", "b", "i", "cap", "u", "strike"]
    }
    fad["typeface"] = rPr.latin.typeface
    fad["sz"] = int(fad["sz"]) / 100
    fad["b"] = bool(int(fad.get("b", 0)))
    fad["i"] = bool(int(fad.get("i", 0)))
    fad["alignment"] = paragraph.alignment
    return fad


def paintRun(run: Any, actions) -> None:
    """A ``color`` modifier paints the font of the text its fill wrote, and
    a ``fontsize`` modifier sizes it.

    ``run`` is whatever the replace handed back: the receiving run where the
    element can name one, ``True``/``False``/``None`` where it cannot (table
    cells, group shapes). Painting happens exactly where a run came back, so
    template-styled text that took no fill is never touched -- and a colour
    on a fill whose element cannot say where the text went is simply not
    painted rather than guessed at.
    """
    if not hasattr(run, "font"):
        return
    if (size := fontsizeOf(actions)) is not None:
        run.font.size = Pt(size)
    colour = actions.get("color") if actions else None
    if colour is None or colour.type != "color":
        return
    run.font.color.rgb = RGBColor(*colour.object.for_pptx)


def genericFill(
    elements: Element | Sequence[Element],
    task: ReportTask,
    onlyOne: bool = False,
) -> None:
    """decide the fill target on a single task
    the elements to fill in are identified
    maybe a structure or a single element

    ``elements`` is always normalized to an iterable so downstream
    processing can treat the input uniformly regardless of whether a
    single element or a sequence was passed.
    """
    if isinstance(elements, Element):
        iterable: list[Element] = [elements]
    else:
        iterable = list(elements)
    # the main action is given by task
    target = task.target
    value = task.value
    actions = task.actions if task.modified else {}

    # find the correct element for images
    if value.type == "file" and value.subtype == "image":
        # image handling is somewhat different in pptx and docx
        # so match is either a pptx or a docx element object
        if match := findTargetAndTagInElements(target, iterable):
            # returned an element and a tag
            # fillImage exists on the matching back-end elements, not on Element
            match[0].fillImage(match[1], task)  # pyright: ignore[reportAttributeAccessIssue]

    elif value.type == "file" and value.subtype == "video":
        # video handling is somewhat different in pptx and docx
        # so match is either a pptx or a docx element object
        if match := findTargetAndTagInElements(target, iterable):
            # returned an element and a tag
            # fillAnimation exists on the matching back-end elements, not on Element
            match[0].fillAnimation(match[1], task)  # pyright: ignore[reportAttributeAccessIssue]

    elif value.type == "file" and value.subtype == "text":
        value.load()
        _fillText(
            iterable,
            target,
            value.content,
            actions,
            onlyOne,
            filename=value.object.filename,
            missing=not value.object.exists,
            fromfile=True,
        )

    elif value.type == "parfile":
        value.load()
        if not value.object.exists:
            print(f"WARNING: {value.object.missing()} -- said where the value stood")
        # the reader types what it reads -- a count is an int, a mass a
        # float -- and a shape takes text only: python-pptx splits what it
        # is given on newlines, so a number ended the run. Word's fill and
        # the marker route have always written str() of it.
        _fillText(
            iterable,
            target,
            str(value.content),
            actions,
            onlyOne,
            missing=not value.object.exists,
            fromfile=True,
        )

    elif value.type == "float":
        _fillText(iterable, target, str(value.object), actions, onlyOne)

    else:
        _fillText(iterable, target, str(value), actions, onlyOne)

    # finally look in the task modifier if there is any
    if task.modified:
        actions = task.actions
        for ktag, action in actions.items():
            if ktag == "scale" and value.subtype in ("image", "video"):
                # the size of the picture, read where it was placed
                continue
            if ktag == "fontsize" or (
                ktag in CODE_MODIFIERS
                and (isCode(None, actions) or target == "text:code")
            ):
                # how a listing is shown, read where it was written
                continue
            what = action.type
            val = action.object
            if what in ["str", "datetime", "int", "float"]:
                val = str(val)
                if match := findTargetAndTagInElements(ktag, iterable):
                    # returned an element and a tag
                    # replaceAndBurnTag exists on the matching back-end elements,
                    # not on Element
                    match[0].replaceAndBurnTag(match[1], val)  # pyright: ignore[reportAttributeAccessIssue]


def _fillText(
    elements: Sequence[Element],
    target: str,
    text: str,
    actions: Any,
    onlyOne: bool,
    filename: str | None = None,
    missing: bool = False,
    fromfile: bool = False,
) -> None:
    """Write *text* at *target*; a listing is cut, numbered and coloured.

    A note standing in for a file or a parameter that is not there is never
    taken for code. A text from a file -- a listing among them -- that is
    all its placeholder holds is fitted into it the way PowerPoint fits,
    the placeholder keeping its size (``paragraphs/fitting.py``).
    """
    for element in elements:
        # an element that cannot name its tags writes plain text
        hastag = getattr(element, "hastag", None)
        tag = hastag(target) if hastag else None
        code = None
        if tag and not missing and isCode(tag, actions):
            code = listing(text, tag, actions, filename)
        shape = getattr(element, "thing", None)
        frame = getattr(shape, "text_frame", None)

        box = fitted = None
        fit = current("pptx")
        alone = (
            frame is not None
            and tag is not None
            and frame.text.strip() == getattr(tag, "rawtag", None)
        )
        if alone and (code is not None or fromfile):
            # paragraphs/ imports this module: asked for when it is needed
            from .paragraphs.fitting import Box, fitListing, fitText

            box = Box(shape)
            if code is not None:
                code, fitted = fitListing(box, code, None, fit)
            else:
                fitted = fitText(box, text.rstrip("\n"), None, fit, fontsizeOf(actions))

        written = code.text if code else text
        found = element.replaceTagInAll(target, written)
        paintRun(found, actions)
        if found and code is not None and frame is not None:
            from .paragraphs.code import paintListing

            paintListing(frame, code)
        if found and box is not None and fitted is not None:
            from .paragraphs.fitting import place

            place(box, fitted, written.count("\n") + 1, None, fit, target)
        if found and onlyOne:
            break


def findTargetAndTagInElements(
    target: str,
    elements: Sequence[Element],
) -> tuple[Element, Tag] | None:
    """find exactly one element and its tag that macthes the target
    This prevents us at this point to find possible multiple occurences
    of tag in the elements
    Which restricts for instance the tags to be unique in the given context!
    """
    for el in elements:
        for tag in el.tags:
            if tag.puretag == target:
                return el, tag
    print(f"WARNING: Target not identified: {target}")
    return None
