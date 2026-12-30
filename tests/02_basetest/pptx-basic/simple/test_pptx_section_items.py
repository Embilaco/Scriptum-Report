"""Section slides that list all items and highlight the current one.

The template draws one box per item, as many as may ever be needed, wherever
it likes. A box says which item it shows with the ``id`` argument every tag
already has, and one box carries ``highlight`` -- it shows the special look::

    <item:chapter id=1/>  <item:chapter id=2 highlight/>  <item:chapter id=3/>

Each section slide in the document writes its own item and no other::

    - AgendaSlide:
        - item:chapter: Introduction

The run collects the items of all slides made from that layout, writes the
whole list on each of them, and gives box *n* the highlight on slide *n*.
"""

import copy
import shutil
import sys
from pathlib import Path

import pytest

pptx = pytest.importorskip("pptx")
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn

THIS_DIR = Path(__file__).resolve().parent
CASE_ROOT = THIS_DIR.parent
if str(CASE_ROOT) not in sys.path:
    sys.path.append(str(CASE_ROOT))

from _setup_pptx_basic import *

HEAD = """_scriptum_:
  version: 5
  documenttype: pptx
  datadir: ./data
_content_:
"""

#: The two looks, as the shipped AgendaSlide draws them: (fill, text colour)
HIGHLIGHT = ("tx1", "bg1")
NORMAL = (None, "tx1")

#: Box *n* stands at PLACES[n - 1]: not a list, so that reading the boxes in
#: the order they stand on the slide would give the wrong numbers.
PLACES = [
    (5000000, 3000000),
    (700000, 1200000),
    (5000000, 1200000),
    (700000, 3000000),
]
SIZE = (3000000, 700000)


def make_template(path, boxes, highlighted, child=None, edit=None):
    """The shipped template, its AgendaSlide redrawn with numbered boxes.

    The looks are the ones of its own ``item:highlight`` and ``item:other``.
    *child* adds a second, smaller box per item, ``<item:chapter:child/>``.
    *edit* gets the layout once it is drawn.
    """
    shutil.copy(THIS_DIR / "template.pptx", path)
    deck = pptx.Presentation(path)
    layout = next(x for x in deck.slide_layouts if x.name == "AgendaSlide")
    samples = {
        shape.text: shape._element
        for shape in layout.placeholders
        if shape.text.startswith("<item:")
    }
    tree = layout.shapes._spTree

    def draw(tag, number, left, top, width, height):
        flag = " highlight" if number == highlighted else ""
        look = "highlight" if flag else "other"
        box = copy.deepcopy(samples[f"<item:{look}/>"])
        idx = 100 + len(tree)
        box.find(".//" + qn("p:cNvPr")).set("id", str(idx))
        box.find(".//" + qn("p:ph")).set("idx", str(idx))
        tree.append(box)
        shape = next(s for s in layout.placeholders if s.placeholder_format.idx == idx)
        shape.left, shape.top, shape.width, shape.height = left, top, width, height
        shape.text = f"<{tag} id={number}{flag}/>"

    for number, (left, top) in enumerate(PLACES[:boxes], start=1):
        draw("item:chapter", number, left, top, *SIZE)
        if child:
            below = top + SIZE[1]
            draw(f"item:chapter:{child}", number, left, below, SIZE[0], 300000)
    for sample in samples.values():
        tree.remove(sample)
    if edit:
        edit(layout)
    deck.save(path)


def build(tmp_path, monkeypatch, body, boxes=3, highlighted=1, child=None, edit=None):
    """The finished slides of *body*, a content sequence."""
    import Scriptum

    make_template(tmp_path / "template.pptx", boxes, highlighted, child, edit)
    (tmp_path / "data").mkdir()
    (tmp_path / "case.yaml").write_text(HEAD + body, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    deck = Scriptum.ManagedPptx("template.pptx")
    deck.artist(Scriptum.ReportDataFile("case.yaml"))
    deck.remove_slide(0)
    deck.save("out.pptx")
    return list(pptx.Presentation("out.pptx").slides)


def box(slide, number, lower=False):
    """Box *number* of a finished slide, or its child box; None if gone."""
    left, top = PLACES[number - 1]
    place = (left, top + SIZE[1] if lower else top)
    return next((s for s in slide.shapes if (s.left, s.top) == place), None)


def texts(slide, boxes=3):
    """What the boxes say, in the order of their numbers; None if gone."""
    found = [box(slide, number) for number in range(1, boxes + 1)]
    return [shape and shape.text_frame.text for shape in found]


def look(shape):
    """(fill, text colour) as PowerPoint shows them, layout included."""
    idx = shape.placeholder_format.idx
    parents = shape.part.slide_layout.placeholders
    parent = next(p for p in parents if p.placeholder_format.idx == idx)

    def colour(element):
        scheme = element.find(qn("a:solidFill") + "/" + qn("a:schemeClr"))
        return None if scheme is None else scheme.get("val")

    fills = [
        colour(sp.spPr)
        for sp in (shape._element, parent._element)
        if any(sp.spPr.find(qn(f"a:{k}")) is not None for k in ("solidFill", "noFill"))
    ]
    level = "/".join(qn(f"a:{k}") for k in ("lstStyle", "lvl1pPr", "defRPr"))
    written = [
        *shape._element.iter(qn("a:rPr")),
        *shape._element.txBody.findall(level),
        *parent._element.txBody.findall(level),
    ]
    inks = [ink for element in written if (ink := colour(element))]
    return fills[0], inks[0]


def looks(slide, boxes=3):
    return [look(box(slide, number)) for number in range(1, boxes + 1)]


THREE = """  - AgendaSlide:
      - item:chapter: Introduction
  - TitleContent:
      - title: Something in between
  - AgendaSlide:
      - item:chapter: Method
  - AgendaSlide:
      - item:chapter: Results
"""


def test_every_section_slide_lists_all_items(tmp_path, monkeypatch):
    """Items of later slides included; other layouts do not count."""
    first, _between, second, third = build(tmp_path, monkeypatch, THREE)

    for slide in (first, second, third):
        assert texts(slide) == ["Introduction", "Method", "Results"]


@pytest.mark.parametrize("highlighted", [1, 2, 3])
def test_slide_n_highlights_box_n(tmp_path, monkeypatch, highlighted):
    """Whichever box the template shows the highlight on. That box gets the
    normal look when it is not its turn, and no box moves (``box`` finds
    each one by its place)."""
    slides = build(tmp_path, monkeypatch, THREE, highlighted=highlighted)
    first, _between, second, third = slides

    assert looks(first) == [HIGHLIGHT, NORMAL, NORMAL]
    assert looks(second) == [NORMAL, HIGHLIGHT, NORMAL]
    assert looks(third) == [NORMAL, NORMAL, HIGHLIGHT]


def test_an_item_of_several_lines(tmp_path, monkeypatch):
    """One paragraph per line, and none for the break that ends the block."""
    body = """  - AgendaSlide:
      - item:chapter: |
          Results
          Static load
          Fatigue
"""
    (slide,) = build(tmp_path, monkeypatch, body, boxes=1)

    lines = [p.text for p in box(slide, 1).text_frame.paragraphs]
    assert lines == ["Results", "Static load", "Fatigue"]


def test_an_item_of_several_entries(tmp_path, monkeypatch):
    """The table-like form: each entry has a box of its own beside the item,
    ``<item:chapter:time id=1/>``, highlighted together with it."""
    body = """  - AgendaSlide:
      - item:chapter: {text: Method, time: 10 min}
  - AgendaSlide:
      - item:chapter: {text: Results, time: 25 min}
"""
    slides = build(tmp_path, monkeypatch, body, boxes=2, child="time")

    for slide in slides:
        assert texts(slide, boxes=2) == ["Method", "Results"]
        times = [box(slide, n, lower=True).text_frame.text for n in (1, 2)]
        assert times == ["10 min", "25 min"]
    second = slides[1]
    assert look(box(second, 1, lower=True)) == NORMAL
    assert look(box(second, 2, lower=True)) == HIGHLIGHT


def test_boxes_without_an_item_are_removed(tmp_path, monkeypatch):
    """Even the one the template shows the highlight on."""
    slides = build(tmp_path, monkeypatch, THREE, boxes=4, highlighted=4)

    for slide in (slides[0], slides[2], slides[3]):
        assert texts(slide, boxes=4) == ["Introduction", "Method", "Results", None]
    assert looks(slides[0]) == [HIGHLIGHT, NORMAL, NORMAL]


def test_more_items_than_boxes_warns_once(tmp_path, monkeypatch, capsys):
    """The report is still built: the boxes show the items they can, and the
    slide whose item has no box highlights none."""
    slides = build(tmp_path, monkeypatch, THREE, boxes=2)
    printed = capsys.readouterr().out

    warnings = [
        line
        for line in printed.splitlines()
        if line.startswith("WARNING:") and "item:chapter" in line
    ]
    assert len(warnings) == 1
    assert "'AgendaSlide'" in warnings[0]
    assert "3 items" in warnings[0]
    assert "2 boxes" in warnings[0]
    assert "Results" in warnings[0]  # the item that is not shown

    last = slides[-1]
    assert texts(last, boxes=2) == ["Introduction", "Method"]
    assert looks(last, boxes=2) == [NORMAL, NORMAL]


def test_a_slide_without_an_item_is_an_overview(tmp_path, monkeypatch):
    """It lists everything, highlights nothing and is not counted."""
    body = "  - AgendaSlide:\n      - title: Agenda\n" + THREE
    slides = build(tmp_path, monkeypatch, body)

    assert texts(slides[0]) == ["Introduction", "Method", "Results"]
    assert looks(slides[0]) == [NORMAL, NORMAL, NORMAL]
    assert looks(slides[1]) == [HIGHLIGHT, NORMAL, NORMAL]


def test_a_section_left_out_by_a_condition_is_no_item(tmp_path, monkeypatch):
    body = """  - AgendaSlide:
      - item:chapter: Introduction
  - _if_:
      _test_: {file: missing.csv, exists: yes}
      _then_:
        - AgendaSlide:
            - item:chapter: Measurements
  - AgendaSlide:
      - item:chapter: Results
"""
    slides = build(tmp_path, monkeypatch, body)

    assert len(slides) == 2
    for slide in slides:
        assert texts(slide) == ["Introduction", "Results", None]
    assert looks(slides[1], boxes=2) == [NORMAL, HIGHLIGHT]


def drawn(layout, number):
    """The template's own box *number*."""
    return next(s for s in layout.placeholders if (s.left, s.top) == PLACES[number - 1])


def test_boxes_with_one_id_belong_to_one_item(tmp_path, monkeypatch):
    """They say the same and are highlighted together."""

    def edit(layout):
        drawn(layout, 3).text = "<item:chapter id=1/>"

    slides = build(tmp_path, monkeypatch, THREE.split("  - Title")[0], edit=edit)

    assert texts(slides[0]) == ["Introduction", None, "Introduction"]
    assert look(box(slides[0], 1)) == look(box(slides[0], 3)) == HIGHLIGHT


def test_the_ids_are_an_order_and_may_have_gaps(tmp_path, monkeypatch):
    def edit(layout):
        for number, tag in ((1, "id=20 highlight"), (2, "id=5"), (3, "id=100")):
            drawn(layout, number).text = f"<item:chapter {tag}/>"

    slides = build(tmp_path, monkeypatch, THREE, edit=edit)

    assert texts(slides[0]) == ["Method", "Introduction", "Results"]
    assert looks(slides[0]) == [NORMAL, HIGHLIGHT, NORMAL]


def test_nothing_of_the_replaced_look_is_left(tmp_path, monkeypatch):
    """A line and a bold font only the highlight box states: another box gets
    them, and the highlight box loses them when it is not its turn."""

    def edit(layout):
        shape = drawn(layout, 1)
        shape.line.width = 38100
        level = "/".join(qn(f"a:{k}") for k in ("lstStyle", "lvl1pPr", "defRPr"))
        shape._element.txBody.find(level).set("b", "1")

    second = build(tmp_path, monkeypatch, THREE, edit=edit)[2]

    def bold(shape):
        level = "/".join(qn(f"a:{k}") for k in ("lstStyle", "lvl1pPr", "defRPr"))
        return shape._element.txBody.find(level).get("b")

    first_line = box(second, 1)._element.spPr.find(qn("a:ln"))
    assert first_line.find(qn("a:noFill")) is not None
    assert bold(box(second, 1)) == "0"
    assert box(second, 2).line.width == 38100
    assert bold(box(second, 2)) == "1"


def test_an_item_from_a_parameter_file_and_a_colour(tmp_path, monkeypatch, capsys):
    body = """  - AgendaSlide:
      - item:chapter: {parfile: gone.nv, parameter: Name}
  - AgendaSlide:
      - item:chapter: {text: Results, color: ff0000}
"""
    first, second = build(tmp_path, monkeypatch, body)

    assert "gone.nv', which is not there" in capsys.readouterr().out
    for slide in (first, second):
        run = box(slide, 2).text_frame.paragraphs[0].runs[0]
        assert (run.text, str(run.font.color.rgb)) == ("Results", "FF0000")


def test_slips_in_the_document_are_named(tmp_path, monkeypatch, capsys):
    body = """  - AgendaSlide:
      - item:chapter: Introduction
      - item:chapter: {text: Method, time: 10 min}
"""
    (slide,) = build(tmp_path, monkeypatch, body)
    printed = capsys.readouterr().out

    assert texts(slide) == ["Method", None, None]
    assert "'item:chapter' is written twice on one slide" in printed
    assert "'time' beside 'item:chapter' is written nowhere" in printed


def test_an_item_tag_without_a_number_stays_a_plain_one(tmp_path, monkeypatch):
    """What a template had before keeps working: each slide says its own."""

    def edit(layout):
        for number in (1, 2):
            drawn(layout, number).text = f"<item:plain{number}/>"

    body = """  - AgendaSlide:
      - item:plain1: one
  - AgendaSlide:
      - item:plain1: two
"""
    slides = build(tmp_path, monkeypatch, body, boxes=2, edit=edit)

    assert [texts(slide, boxes=2) for slide in slides] == [["one", " "], ["two", " "]]


def test_a_slide_written_with_its_namespace_is_built(tmp_path, monkeypatch):
    slides = build(tmp_path, monkeypatch, THREE.replace("- Agenda", "- slide:Agenda"))
    assert texts(slides[2]) == ["Introduction", "Method", "Results"]
    assert looks(slides[2]) == [NORMAL, HIGHLIGHT, NORMAL]


def test_a_fill_from_the_shape_style_moves_with_the_highlight(tmp_path, monkeypatch):
    """The highlight box coloured with a shape style: its fill is a reference
    to the theme, not a property of its own. The box that takes the highlight
    gets it all the same, written out, and the box that gives it up shows none.
    """

    def edit(layout):
        element = drawn(layout, 1)._element
        for fill in element.spPr.findall(qn("a:solidFill")):
            element.spPr.remove(fill)
        a = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
        style = parse_xml(
            f'<p:style {a} xmlns:p="http://schemas.openxmlformats.org/'
            'presentationml/2006/main">'
            '<a:lnRef idx="0"><a:schemeClr val="tx1"/></a:lnRef>'
            '<a:fillRef idx="1"><a:schemeClr val="tx1"/></a:fillRef>'
            '<a:effectRef idx="0"><a:schemeClr val="tx1"/></a:effectRef>'
            '<a:fontRef idx="minor"><a:schemeClr val="bg1"/></a:fontRef>'
            "</p:style>"
        )
        element.spPr.addnext(style)

    second = build(tmp_path, monkeypatch, THREE, edit=edit)[2]

    assert looks(second) == [NORMAL, HIGHLIGHT, NORMAL]


def test_an_item_keeps_the_level_of_its_prompt(tmp_path, monkeypatch):
    """A box whose prompt stands at level 2 shows the layout's look for
    level 2: its text is written at that level, every line of it."""

    def edit(layout):
        for number in (1, 2, 3):
            drawn(layout, number).text_frame.paragraphs[0].level = 1

    body = THREE.replace("Results", "|\n          Results\n          Fatigue")
    slides = build(tmp_path, monkeypatch, body, edit=edit)

    for slide in (slides[0], slides[2], slides[3]):
        for number in (1, 2, 3):
            levels = [p.level for p in box(slide, number).text_frame.paragraphs]
            assert set(levels) == {1}, (number, levels)
    assert len(box(slides[3], 3).text_frame.paragraphs) == 2


def test_a_swapped_look_brings_the_level_of_its_prompt(tmp_path, monkeypatch):
    """The two looks may stand at different levels: the highlight box's prompt
    at level 2, the others at level 1. A box that swaps its look writes its
    text at the level of the look it takes, where that look is styled."""

    def edit(layout):
        drawn(layout, 1).text_frame.paragraphs[0].level = 1

    first, _between, second, _third = build(tmp_path, monkeypatch, THREE, edit=edit)

    def levels(slide):
        return [
            {p.level for p in box(slide, number).text_frame.paragraphs}
            for number in (1, 2, 3)
        ]

    assert levels(first) == [{1}, {0}, {0}]
    assert levels(second) == [{0}, {1}, {0}]


def jumps(slide, slides, boxes=3):
    """Where each box jumps to in the slide show: the number of the target
    slide among *slides*, None for no jump or a gone box."""
    found = []
    for number in range(1, boxes + 1):
        shape = box(slide, number)
        target = shape and shape.click_action.target_slide
        found.append(None if target is None else slides.index(target))
    return found


def test_linked_items_jump_to_their_slides(tmp_path, monkeypatch):
    """One box saying ``link`` links every box of the name. Each jumps to the
    slide of its item, a later one included; the current item does not jump,
    and an overview links all."""

    def edit(layout):
        drawn(layout, 2).text = "<item:chapter id=2 link/>"

    body = "  - AgendaSlide:\n      - title: Agenda\n" + THREE
    slides = build(tmp_path, monkeypatch, body, edit=edit)
    overview, first, _between, second, third = slides

    assert jumps(overview, slides) == [1, 3, 4]
    assert jumps(first, slides) == [None, 3, 4]
    assert jumps(second, slides) == [1, None, 4]
    assert jumps(third, slides) == [1, 3, None]
    # a click action on the box, the text keeps its look
    for slide in slides:
        for link in slide._element.iter(qn("a:hlinkClick")):
            assert link.getparent().tag == qn("p:cNvPr")


def test_items_without_link_do_not_jump(tmp_path, monkeypatch):
    slides = build(tmp_path, monkeypatch, THREE)
    for slide in slides:
        assert not list(slide._element.iter(qn("a:hlinkClick")))
