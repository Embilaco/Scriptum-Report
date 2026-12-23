#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""A text block added at a marker is a copy of the block in the template.

Its list style, bullet, wrapping, run fonts, fill and outline come over, every
line of the content is a paragraph of its own and the box grows with them. The
width is not the template's: it is the marker's, or the ``width`` of the document.
"""

from types import SimpleNamespace

import pytest

pytest.importorskip("pptx")

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.util import Cm, Pt

from Scriptum._pptx.paragraphs.element import PptTextElement
from Scriptum._pptx.paragraphs.template import TextTemplate
from Scriptum.rdf.values import LengthValue
from Scriptum.tag.tag import getTag

LIST_STYLE = (
    '<a:lstStyle xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
    '<a:lvl1pPr marL="180000" indent="-180000"><a:buChar char="&#8594;"/>'
    '<a:defRPr sz="1200"/></a:lvl1pPr></a:lstStyle>'
)


def place(runs, content, actions=None, dress=None):
    """The text box a template of these runs makes of *content*.

    *dress* gets the sample before it is read, to format it further.
    """
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    sample = slide.shapes.add_textbox(0, 0, Cm(8), Cm(1))
    body = sample.text_frame._txBody
    body.replace(body.find(qn("a:lstStyle")), parse_xml(LIST_STYLE))
    sample.text_frame.word_wrap = True
    for text, bold in runs:
        run = sample.text_frame.paragraphs[0].add_run()
        run.text, run.font.bold = text, bold
    if dress:
        dress(sample)
    marker = slide.shapes.add_textbox(Cm(1), Cm(5), Cm(20), Cm(10))
    template = TextTemplate([PptTextElement(sample, getTag(sample.text))])
    before = sample._element.xml
    value = SimpleNamespace(
        type="str", load=lambda: None, object=SimpleNamespace(content=content)
    )
    template.copyAndFill(slide, marker, value, actions or {})
    assert before == sample._element.xml, "the template was changed"
    return template.placed[0][0]


def test_the_look_of_the_template_comes_over():
    box = place([("<text:list/>", True)], "one")
    body = box.text_frame._txBody
    assert body.find(".//" + qn("a:buChar")).get("char") == "→"
    assert body.find(".//" + qn("a:defRPr")).get("sz") == "1200"
    assert box.text_frame.word_wrap is True
    assert box.text_frame.paragraphs[0].runs[0].font.bold is True


@pytest.mark.parametrize("content", ["one\ntwo\nthree", "one\ntwo\nthree\n"])
def test_every_line_is_a_paragraph(content):
    box = place([("<", True), ("text:list", True), ("/>", True)], content)
    paragraphs = box.text_frame.paragraphs
    assert [p.text for p in paragraphs] == ["one", "two", "three"]
    assert all(p.runs[0].font.bold for p in paragraphs)


def test_text_around_the_tag_stays_around_the_content():
    box = place([("before ", False), ("<text:list/>", True), (" after", False)], "a\nb")
    assert [p.text for p in box.text_frame.paragraphs] == ["before a", "b after"]


def width(length):
    return {"width": SimpleNamespace(object=LengthValue(length))}


def test_width_is_the_markers_or_the_documents_never_the_samples():
    runs = [("<text:list/>", True)]
    assert place(runs, "a").width == Cm(20)
    assert place(runs, "a", width("15cm")).width == Cm(15)
    assert place(runs, "a", width("5cm")).width == Cm(5)
    assert place(runs, "a", width("50cm")).width == Cm(20), "beyond the marker"


def test_boxes_of_one_template_share_the_width():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    boxes = []
    for left, wide, tag in ((0, 6, "<text:a/>"), (6, 2, "<text:a:unit/>")):
        box = slide.shapes.add_textbox(Cm(left), 0, Cm(wide), Cm(1))
        box.text_frame.text = tag
        boxes.append(PptTextElement(box, getTag(box.text)))
    marker = slide.shapes.add_textbox(Cm(1), Cm(5), Cm(20), Cm(10))
    template = TextTemplate(boxes)
    value = SimpleNamespace(
        type="str", load=lambda: None, object=SimpleNamespace(content="x")
    )
    template.copyAndFill(slide, marker, value, width("16cm"))
    main, child = (shape for shape, _ in template.placed)
    assert (main.left, main.width) == (Cm(1), Cm(12))
    assert (child.left, child.width) == (Cm(13), Cm(4))


def test_fill_outline_and_font_colour_come_over():
    def dress(sample):
        sample.fill.solid()
        sample.fill.fore_color.rgb = RGBColor(1, 2, 3)
        sample.line.width = Pt(2)
        font = sample.text_frame.paragraphs[0].runs[0].font
        font.size, font.name = Pt(17), "Arial"
        font.color.theme_color = MSO_THEME_COLOR.ACCENT_2

    box = place([("<text:list/>", True)], "one\ntwo", dress=dress)
    assert box.fill.fore_color.rgb == RGBColor(1, 2, 3)
    assert box.line.width == Pt(2)
    for paragraph in box.text_frame.paragraphs:
        font = paragraph.runs[0].font
        assert (font.size, font.name) == (Pt(17), "Arial")
        assert font.color.theme_color == MSO_THEME_COLOR.ACCENT_2


def test_a_link_of_the_template_works_on_the_slide():
    """The sample stands in a layout: its relationship ids mean nothing here."""
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    other = prs.slides.add_slide(prs.slide_layouts[6])
    sample = other.shapes.add_textbox(0, 0, Cm(8), Cm(1))
    run = sample.text_frame.paragraphs[0].add_run()
    run.text = "<text:a/>"
    run.hyperlink.address = "https://example.com/"
    marker = slide.shapes.add_textbox(0, 0, Cm(20), Cm(10))
    template = TextTemplate([PptTextElement(sample, getTag(sample.text))])
    value = SimpleNamespace(
        type="str", load=lambda: None, object=SimpleNamespace(content="x")
    )
    template.copyAndFill(slide, marker, value, {})
    placed = template.placed[0][0].text_frame.paragraphs[0].runs[0]
    assert placed.hyperlink.address == "https://example.com/"


def test_the_box_grows_with_its_lines_up_to_the_marker():
    assert place([("<text:list/>", True)], "a\nb\nc").height == Cm(3)
    assert place([("<text:list/>", True)], "a\n" * 30).height == Cm(10)
