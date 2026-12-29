#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""A listing on a slide: written as text, then painted run by run.

At a marker the box is a copy of the template's ``<text:code/>`` box; in a
placeholder it is the placeholder. Either way every coloured piece is a copy
of the run the code went into, so the template's font stays, and text the
template holds around the tag keeps its own runs.
"""

from types import SimpleNamespace

import pytest

pytest.importorskip("pptx")
pytest.importorskip("pygments")

from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Cm, Pt

from Scriptum._pptx.base import genericFill
from Scriptum._pptx.paragraphs.element import PptTextElement
from Scriptum._pptx.paragraphs.template import TextTemplate
from Scriptum.tag.tag import getTag

CODE = "def f(x):\n\n    return x  # same\n"


def said(**modifiers):
    return {
        name: SimpleNamespace(words=lambda v=value: str(v), type="str")
        for name, value in modifiers.items()
    }


def text_value(content):
    return SimpleNamespace(
        type="str", load=lambda: None, object=SimpleNamespace(content=content)
    )


def at_marker(template_text, content, actions):
    """The box a template holding *template_text* makes at a marker."""
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    sample = slide.shapes.add_textbox(0, 0, Cm(8), Cm(1))
    run = sample.text_frame.paragraphs[0].add_run()
    run.text = template_text
    run.font.size, run.font.name = Pt(14), "Consolas"
    marker = slide.shapes.add_textbox(Cm(1), Cm(5), Cm(20), Cm(10))
    template = TextTemplate([PptTextElement(sample, getTag(sample.text))])
    template.copyAndFill(slide, marker, text_value(content), actions)
    return template.placed[0][0]


def test_every_token_is_a_run_in_the_template_s_font():
    box = at_marker("<text:code/>", CODE, said(language="python"))
    first = box.text_frame.paragraphs[0].runs
    assert [r.text for r in first] == ["def", " ", "f", "(", "x", ")", ":"]
    assert all(r.font.name == "Consolas" and r.font.size == Pt(14) for r in first)
    assert str(first[0].font.color.rgb) == "008000" and first[0].font.bold
    assert first[0]._r.rPr.get("noProof") == "1"
    assert box.text_frame.text == CODE.rstrip("\n")


def test_an_empty_line_keeps_its_run_so_it_keeps_its_height():
    box = at_marker("<text:code/>", CODE, said(language="python", fontsize="10pt"))
    empty = box.text_frame.paragraphs[1]
    assert empty.text == ""
    assert empty.runs[0].font.size == Pt(10)


def test_text_around_the_tag_keeps_its_runs():
    box = at_marker(
        "Listing: <text:code/> (end)", "x = 1\ny = 2", said(language="python")
    )
    first, last = box.text_frame.paragraphs
    assert first.runs[0].text == "Listing: "
    assert first.runs[0].font.color.type is None
    assert last.runs[-1].text == " (end)"
    assert box.text_frame.text == "Listing: x = 1\ny = 2 (end)"


def test_highlight_numbers_and_size():
    box = at_marker(
        "<text:code/>",
        CODE,
        said(language="python", linenumbers="yes", highlight="3", fontsize="18pt"),
    )
    paragraphs = box.text_frame.paragraphs
    assert paragraphs[2].runs[0].text == "3  "
    assert all(r.font.size == Pt(18) for p in paragraphs for r in p.runs)
    lit = [r._r.rPr.find(qn("a:highlight")) is not None for r in paragraphs[2].runs]
    assert all(lit)
    assert not any(
        r._r.rPr.find(qn("a:highlight")) is not None for r in paragraphs[0].runs
    )


def test_a_missing_file_s_note_is_not_coloured():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    sample = slide.shapes.add_textbox(0, 0, Cm(8), Cm(1))
    sample.text_frame.text = "<text:code/>"
    marker = slide.shapes.add_textbox(Cm(1), Cm(5), Cm(20), Cm(10))
    template = TextTemplate([PptTextElement(sample, getTag(sample.text))])
    missing = SimpleNamespace(
        type="file",
        load=lambda: None,
        object=SimpleNamespace(
            content="non existing file 'x.py'", exists=False, filename="x.py"
        ),
    )
    template.copyAndFill(slide, marker, missing, {})
    box = template.placed[0][0]
    assert box.text_frame.text == "non existing file 'x.py'"
    assert len(box.text_frame.paragraphs[0].runs) == 1


class Words:
    """A plain text value: written as its str()."""

    type, subtype = "str", None

    def __init__(self, text):
        self.text = text

    def __str__(self):
        return self.text


def test_a_placeholder_is_painted_too():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    body = slide.placeholders[1]
    element = PptTextElement(body, getTag("<text:body/>"))
    task = SimpleNamespace(
        target="text:body",
        value=Words(CODE),
        modified=True,
        actions=said(language="python", lines="3"),
    )
    genericFill([element], task)
    runs = body.text_frame.paragraphs[0].runs
    assert body.text_frame.text == "return x  # same"
    assert [r.text for r in runs][:2] == ["return", " "]
    assert runs[0].font.bold


# ------------------------------------------------------------ the fit


def in_placeholder(code, size=28):
    """A body placeholder holding only its tag, at *size* pt Consolas,
    filled with *code* as a listing; returns the placeholder and its height
    before the fill."""
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    body = slide.placeholders[1]
    body.text_frame.text = "<text:code/>"
    run = body.text_frame.paragraphs[0].runs[0]
    run.font.size, run.font.name = Pt(size), "Consolas"
    height = body.height
    element = PptTextElement(body, getTag("<text:code/>"))
    task = SimpleNamespace(
        target="text:code",
        value=Words(code),
        modified=True,
        actions=said(language="python"),
    )
    genericFill([element], task)
    return body, height


def sizes_in(body):
    return {r.font.size for p in body.text_frame.paragraphs for r in p.runs if r.text}


def test_a_short_listing_keeps_the_placeholder_s_size():
    body, height = in_placeholder("x = 1\ny = 2\n")
    assert sizes_in(body) <= {None, Pt(28)}  # nothing shrunk: as it inherits
    assert body.height == height


def test_a_long_listing_shrinks_in_a_placeholder_that_keeps_its_size():
    body, height = in_placeholder("".join(f"x{i} = {i}\n" for i in range(14)))
    (size,) = sizes_in(body)
    assert Pt(10) <= size < Pt(28)
    assert body.height == height


def test_too_long_for_a_placeholder_stays_at_the_minimum_and_says_so(capsys):
    body, height = in_placeholder("".join(f"x{i} = {i}\n" for i in range(60)))
    assert sizes_in(body) == {Pt(10)}
    assert body.height == height
    assert "does not fit its box even at 10 pt (60 lines)" in capsys.readouterr().out
