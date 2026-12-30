#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

##################
# MODULE _pptx.items - the item boxes of a section slide
# PROVIDES
#   function collectItems - every item the document writes, per layout
#   function fillItems - write the boxes of one slide, highlight the current one
#   function linkItems - let the boxes jump to the slides of their items
#
"""Section slides: the whole list of items on each, the current one highlighted.

A layout draws one box per item, ``<item:chapter id=1/>``, ``id=2``, ... and
one of them carries ``highlight``. Each slide made from it writes its own item
only, so the list has to be known before the first slide is filled: it is
collected from the task list up front.

A box is an item box only where its layout numbers or highlights that name. A
lone ``<item:foo/>`` stays the plain placeholder it always was.

Where one box of a name says ``link``, every box of that name but the current
item's jumps to the slide of its item in the slide show. The slide may come
later than the box, so the links are set once all slides are there.
"""

import copy
from collections.abc import Iterable, Mapping
from typing import Any

from pptx.enum.shapes import PP_PLACEHOLDER_TYPE
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn

from ..rdf.tasks.report_task import GLOBAL_ROOT, ReportTask
from ..tag.tag import Tag, getTag
from .base import paintRun
from .paragraphs import PptTextElement
from .paragraphs.element import levelOf

NAMESPACE = "item"
HIGHLIGHT = "highlight"
LINK = "link"

#: What an item says: the child tag (None for the item itself) -> its
#: words and modifiers.
Item = dict[str | None, tuple[str, dict[str, Any]]]


def _a(*names: str) -> tuple[str, ...]:
    return tuple(qn(f"a:{name}") for name in names)


FILLS = _a("noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill")
EFFECTS = _a("effectLst", "effectDag")

#: The children of a shape's, a paragraph's and a font's properties, in the
#: order the schema wants them. One slot holds one of its alternatives.
SHAPE_SLOTS = (FILLS, _a("ln"), EFFECTS)
PARAGRAPH_SLOTS = (
    _a("lnSpc"),
    _a("spcBef"),
    _a("spcAft"),
    _a("buClrTx", "buClr"),
    _a("buSzTx", "buSzPct", "buSzPts"),
    _a("buFontTx", "buFont"),
    _a("buNone", "buAutoNum", "buChar", "buBlip"),
    _a("tabLst"),
    _a("defRPr"),
)
FONT_SLOTS = (
    _a("ln"),
    FILLS,
    EFFECTS,
    _a("highlight"),
    _a("uLnTx", "uLn"),
    _a("uFillTx", "uFill"),
    _a("latin"),
    _a("ea"),
    _a("cs"),
    _a("sym"),
)
#: What a font is where nothing says so; stated, or the box's own layout
#: would answer instead of the look it was given.
FONT_DEFAULTS = {"b": "0", "i": "0", "u": "none", "strike": "noStrike", "cap": "none"}


_TITLES = (PP_PLACEHOLDER_TYPE.TITLE, PP_PLACEHOLDER_TYPE.CENTER_TITLE)


def itemTag(tags: Iterable[Tag]) -> Tag | None:
    """The first tag of the ``item`` namespace, if there is one."""
    return next((tag for tag in tags if tag.ns == NAMESPACE and tag.name), None)


def itemNames(tags: Iterable[Tag | None]) -> set[str]:
    """The names among *tags* that are numbered or highlighted."""
    return {
        str(tag.name)
        for tag in tags
        if tag and ("id" in tag.args or HIGHLIGHT in tag.args)
    }


def collectItems(
    tasks: Iterable[ReportTask], layouts: Mapping[str, Any]
) -> dict[int, tuple[dict[str, int], dict[str, list[Item]]]]:
    """What each slide needs to know, by the serial of the task creating it.

    The value is the slide's own place in the list, per item name -- no entry
    where it writes none -- and the items of all slides of that layout.
    """
    names: dict[str, set[str]] = {}
    lists: dict[str, dict[str, list[Item]]] = {}
    slides = {}
    section = ""
    places: dict[str, int] = {}

    for task in tasks:
        if task.path[0] == GLOBAL_ROOT:
            continue
        if task.what == "copy":
            section = task.path[0]
            if section not in names:
                layout = layouts.get(section)
                boxes = layout.placeholders if layout is not None else ()
                names[section] = itemNames(itemTag(getTag(b.text)) for b in boxes)
                lists[section] = {name: [] for name in names[section]}
            places = {}
            slides[task.serial] = (places, lists[section])
            continue
        namespace, _, rest = task.target.partition(":")
        name, _, child = rest.partition(":")
        if task.what or namespace != NAMESPACE or name not in names.get(section, ()):
            continue
        items = lists[section][name]
        if name not in places:
            items.append({})
            places[name] = len(items)
        elif (child or None) in items[-1]:
            print(
                f"WARNING: {task.target!r} is written twice on one slide of "
                f"{section!r}, and the last one is used - each section slide "
                "writes its own item only"
            )
        item = items[-1]
        item[child or None] = (_words(task.value), task.actions)
        prefix = f"{NAMESPACE}:{name}:"
        for key, action in task.actions.items():
            if words := _words(action):
                item[key.removeprefix(prefix)] = (words, {})

    for section, items in lists.items():
        _checkBoxes(section, layouts.get(section), items)
    return slides


def _words(value: Any) -> str:
    """What a value says; the break that ends a block scalar is no line."""
    if value.type == "parfile":
        value.load()
        if not value.object.exists:
            print(f"WARNING: {value.object.missing()} -- said where the value stood")
        return str(value.content).rstrip("\n")
    return value.words().rstrip("\n")


def _numbers(tags: Iterable[Tag], name: str) -> list[int]:
    """The ids of the boxes of one name in their order: the first of them
    shows item 1, the second item 2. A gap in the ids is no gap in the list."""
    return sorted({tag.instance for tag in tags if tag.name == name})


def _checkBoxes(section: str, layout: Any, lists: dict[str, list[Item]]) -> None:
    """Say once per layout what the boxes cannot show."""
    if layout is None:
        return
    tags = [tag for box in layout.placeholders if (tag := itemTag(getTag(box.text)))]
    for name, items in lists.items():
        where = f"{NAMESPACE}:{name}"
        boxes = len(_numbers(tags, name))
        if len(items) > boxes:
            lost = ", ".join(
                repr(item[None][0].split("\n")[0]) if None in item else "(no text)"
                for item in items[boxes:]
            )
            print(
                f"WARNING: layout {layout.name!r} has {boxes} boxes for "
                f"{where!r} and the document writes {len(items)} items - "
                f"not shown: {lost}"
            )
        children = {tag.child for tag in tags if tag.name == name}
        for child in sorted({str(c) for item in items for c in item if c} - children):
            print(
                f"WARNING: {child!r} beside {where!r} is written nowhere - layout "
                f"{layout.name!r} has no <{where}:{child} id=.../>"
            )


# ------------------------------------------------------------------ one slide


def fillItems(
    slide: Any, places: Mapping[str, int], lists: Mapping[str, list[Item]]
) -> list[tuple[Any, str, int]]:
    """Write the item boxes of *slide* and give the current one the highlight.

    Boxes sharing an id belong to one item. A box with nothing to say is
    removed: left empty, a coloured one would look like a mistake.

    What comes back are the boxes to link: (shape, item name, item number),
    for every box left of a name one of whose boxes says ``link``, the
    current item's excepted.
    """
    boxes = [
        (element, tag)
        for element in slide.ph
        if isinstance(element, PptTextElement)
        and (tag := itemTag(element.tags))
        and tag.name in lists
    ]
    linked = {str(tag.name) for _, tag in boxes if LINK in tag.args}
    links = []
    # the looks are read off the layout, which no slide changes
    special: dict[str, Any] = {}
    normal: dict[str, Any] = {}
    for element, tag in sorted(boxes, key=lambda box: box[1].instance):
        looks = special if HIGHLIGHT in tag.args else normal
        looks.setdefault(tag.puretag, layoutBox(element.thing))

    for element, tag in boxes:
        name = str(tag.name)
        number = _numbers((t for _, t in boxes), name).index(tag.instance) + 1
        items = lists[name]
        item = items[number - 1] if number <= len(items) else {}
        text, actions = item.get(tag.child, ("", {}))
        if not text:
            slide.remove(element)
            continue

        painted = element.replaceTag(tag, text)
        current = number == places.get(name, 0)
        if current != (HIGHLIGHT in tag.args):
            look = (special if current else normal).get(tag.puretag)
            if look is not None:
                dress(element.thing, look)
                # the look is the one its own prompt's level shows
                level = levelOf(look, tag)
                for paragraph in element.thing.text_frame.paragraphs:
                    paragraph.level = level
        paintRun(painted, actions)
        if name in linked and not current:
            links.append((element.thing, name, number))
    return links


def linkItems(
    links: Iterable[tuple[Any, str, str, int]], slides: Mapping[tuple, Any]
) -> None:
    """Let each box of *links*, (shape, layout, item name, item number), jump
    to the slide of its item, found in *slides* by (layout, name, number).

    A click action on the shape, not a hyperlink on its text: PowerPoint
    paints linked text in the theme's link colour, which would set every item
    but the current one apart. The action works in the slide show.
    """
    for shape, section, name, number in links:
        target = slides.get((section, name, number))
        if target is not None:
            shape.click_action.target_slide = target


def layoutBox(shape: Any) -> Any:
    """The layout's placeholder a slide's placeholder was made from."""
    return shape._base_placeholder


# ------------------------------------------------------------------ the look


def dress(shape: Any, look: Any) -> None:
    """Give *shape* the fill, line, effects and text style of *look*, a
    placeholder of the layout. Place, size and outline stay its own.

    Everything is stated on the slide, what *look* inherits from the master
    included: what is left unsaid would come from the shape's own box in the
    layout, which is the look being replaced.
    """
    sources = [look]
    if (master := look._base_placeholder) is not None:
        sources.insert(0, master)

    properties = shape._element.spPr
    stated = []
    for source in sources:
        for element in shapeLook(source):
            _put(properties, copy.deepcopy(element), SHAPE_SLOTS)
            stated.append(element.tag)
    own = shapeLook(layoutBox(shape))
    for slot, nothing in zip(SHAPE_SLOTS, ("noFill", "ln", "effectLst"), strict=True):
        if any(tag in slot for tag in stated) or not any(
            element.tag in slot for element in own
        ):
            continue
        element = properties.makeelement(qn(f"a:{nothing}"), {})
        if nothing == "ln":
            element.append(element.makeelement(qn("a:noFill"), {}))
        _put(properties, element, SHAPE_SLOTS)

    body = shape._element.txBody
    old = body.find(qn("a:lstStyle"))
    style = body.makeelement(qn("a:lstStyle"), {})
    if old is not None:
        body.replace(old, style)
    else:
        body.insert(1, style)
    styles = [source._element.txBody.find(qn("a:lstStyle")) for source in sources]
    for level in range(1, 10):
        _dressLevel(style, _masterStyle(look), styles, qn(f"a:lvl{level}pPr"))


#: The reference of a shape style (``p:style``) standing in for each slot of
#: SHAPE_SLOTS, and the list of the theme's format scheme it points into.
STYLE_REFS = (
    ("fillRef", "fillStyleLst"),
    ("lnRef", "lnStyleLst"),
    ("effectRef", "effectStyleLst"),
)


def shapeLook(source: Any) -> list[Any]:
    """The fill, line and effects of the placeholder *source*, one element a
    slot: what its shape properties state, and for a slot they leave out, what
    its shape style takes from the theme.

    A box coloured in PowerPoint's "Shape Styles" has its fill there, as a
    ``fillRef`` to the theme, not in its properties. A slide placeholder does
    not see the style of another layout box, so the reference is resolved here
    and written out.
    """
    found = [
        element
        for element in source._element.spPr
        if any(element.tag in slot for slot in SHAPE_SLOTS)
    ]
    style = source._element.find(qn("p:style"))
    if style is None:
        return found
    for slot, (name, listed) in zip(SHAPE_SLOTS, STYLE_REFS, strict=True):
        ref = style.find(qn(f"a:{name}"))
        if ref is None or any(element.tag in slot for element in found):
            continue
        if (element := _themed(source, ref, listed, slot)) is not None:
            found.append(element)
    return found


def _themed(source: Any, ref: Any, listed: str, slot: tuple) -> Any:
    """What the style reference *ref* stands for: the entry of the theme's
    format scheme it numbers, its placeholder colour replaced by the colour
    the reference gives. None for index 0, which means none."""
    index = int(ref.get("idx", "0"))
    if index <= 0:
        return None
    if listed == "fillStyleLst" and index >= 1000:
        listed, index = "bgFillStyleLst", index - 1000
    theme = _theme(source)
    if theme is None:
        return None
    entries = theme.find(f".//{qn('a:fmtScheme')}/{qn(f'a:{listed}')}")
    if entries is None or index > len(entries):
        return None
    entry = entries[index - 1]
    if entry.tag == qn("a:effectStyle"):
        entry = next((e for e in entry if e.tag in slot), None)
        if entry is None:
            return None
    entry = copy.deepcopy(entry)
    colour = next(iter(ref), None)
    for placeholder in list(entry.iter(qn("a:schemeClr"))):
        if placeholder.get("val") != "phClr" or colour is None:
            continue
        given = copy.deepcopy(colour)
        given.extend(copy.deepcopy(child) for child in placeholder)
        placeholder.getparent().replace(placeholder, given)
    return entry


def _theme(source: Any) -> Any:
    """The theme of the master behind *source*, None if it has none."""
    master = source.part.slide_master.part
    try:
        return parse_xml(master.part_related_by(RT.THEME).blob)
    except KeyError:
        return None


def _masterStyle(look: Any) -> Any:
    """The master's text style behind a body placeholder."""
    master = look.part.slide_layout.slide_master._element
    kind = "title" if look.placeholder_format.type in _TITLES else "body"
    return master.find(f"{qn('p:txStyles')}/{qn(f'p:{kind}Style')}")


def _dressLevel(style: Any, master: Any, styles: list[Any], tag: str) -> None:
    """One outline level, the way PowerPoint resolves it: master style,
    master placeholder, layout placeholder, the later one winning."""
    level = style.makeelement(tag, {})
    font = level.makeelement(qn("a:defRPr"), dict(FONT_DEFAULTS))
    found = False
    for source in [master, *styles]:
        given = None if source is None else source.find(tag)
        if given is None:
            continue
        found = True
        _merge(level, given, PARAGRAPH_SLOTS[:-1])
        if (theirs := given.find(qn("a:defRPr"))) is not None:
            _merge(font, theirs, FONT_SLOTS)
    if found:
        level.append(font)
        style.append(level)


def _merge(target: Any, source: Any, slots: tuple, attributes: bool = True) -> None:
    """Lay what *source* states over *target*."""
    if attributes:
        for name, value in source.attrib.items():
            target.set(name, value)
    for element in source:
        if any(element.tag in slot for slot in slots):
            _put(target, copy.deepcopy(element), slots)


def _put(target: Any, element: Any, slots: tuple) -> None:
    """Insert *element* where the schema wants it, in place of its like."""
    mine = next(i for i, slot in enumerate(slots) if element.tag in slot)
    for other in list(target):
        if other.tag in slots[mine]:
            target.remove(other)
    later = [tag for slot in slots[mine + 1 :] for tag in slot]
    # what no slot names stands behind them (scene3d, extLst) or, in a
    # shape's properties, in front (xfrm and the outline)
    ahead = _a("xfrm", "prstGeom", "custGeom")
    known = [tag for slot in slots for tag in slot]
    for index, other in enumerate(target):
        if other.tag in later or (other.tag not in known and other.tag not in ahead):
            target.insert(index, element)
            return
    target.append(element)
