#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""A listing in Word: one paragraph, its lines separated by line breaks.

The paragraph's style -- font, shading, border -- holds for the whole
listing. The run the fill wrote the code into becomes one run per coloured
piece, each a copy of it, with a run holding a line break between two lines.
"""

from types import SimpleNamespace

import pytest

pytest.importorskip("docx")
pytest.importorskip("pygments")

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

from Scriptum._docx.paragraphs.code import paintListing
from Scriptum._docx.paragraphs.element import DocParagraphElement
from Scriptum._docx.reportDocx import ManagedDocx
from Scriptum.element.code import listing
from Scriptum.tag.tag import getTag

CODE = "def f(x):\n\n    return x  # same\n"


def said(**modifiers):
    return {
        name: SimpleNamespace(words=lambda v=value: str(v), type="str")
        for name, value in modifiers.items()
    }


class Words:
    """A plain text value: written as its str()."""

    type, tostring, object = "str", True, None

    def __init__(self, text):
        self.text = text

    def load(self):
        return self.text

    def __str__(self):
        return self.text


def filled(actions, before="", after=""):
    """The paragraph ``before<text:code/>after`` once CODE is written there."""
    document = Document()
    paragraph = document.add_paragraph(before)
    run = paragraph.add_run("<text:code/>")
    run.font.name, run.font.size = "Consolas", Pt(10)
    if after:
        paragraph.add_run(after)
    element = DocParagraphElement(paragraph)
    tag = element.tags[0]
    ManagedDocx.fillGeneric(
        None,  # pyright: ignore[reportArgumentType]
        tag.puretag,
        tag,
        element,
        Words(CODE),
        actions,
    )
    return paragraph


def test_the_lines_are_broken_inside_one_paragraph():
    paragraph = filled(said(language="python"))
    assert paragraph.text == CODE.rstrip("\n")
    assert len(paragraph._p.findall(".//" + qn("w:br"))) == 2


def test_every_token_is_a_run_in_the_run_s_font():
    paragraph = filled(said(language="python"))
    tokens = [r for r in paragraph.runs if r.text]
    assert [r.text for r in tokens[:3]] == ["def", " ", "f"]
    assert all(r.font.name == "Consolas" and r.font.size == Pt(10) for r in tokens)
    assert str(tokens[0].font.color.rgb) == "008000" and tokens[0].font.bold
    assert tokens[0].font.no_proof


def test_text_beside_the_tag_stays():
    paragraph = filled(said(language="python"), before="See: ", after=" (end)")
    assert paragraph.text == "See: " + CODE.rstrip("\n") + " (end)"
    assert paragraph.runs[0].text == "See: "


def test_highlight_is_a_shading_of_the_line_s_runs():
    paragraph = filled(said(language="python", highlight="3", fontsize="8pt"))
    shaded = [
        r.text for r in paragraph.runs if r._r.find(".//" + qn("w:shd")) is not None
    ]
    assert "".join(shaded) == "    return x  # same"
    assert all(r.font.size == Pt(8) for r in paragraph.runs)


def test_a_run_that_holds_more_than_the_listing_is_left_alone():
    document = Document()
    run = document.add_paragraph().add_run("x = 1 and more")
    assert not paintListing(run, listing("x = 1", getTag("<text:code/>")[0]))
    assert run.text == "x = 1 and more"
