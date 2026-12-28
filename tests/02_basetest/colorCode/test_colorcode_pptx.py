#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""Source code on slides, built and read back.

``colorcode_pptx.yaml`` shows every option of a listing, one slide each, the
title saying what the slide shows. The text must be what the reference says;
the colours, the highlight and the size are read off the runs.

How a listing is cut, numbered and coloured is tested in
``test_code_listing.py``, how it is painted in ``test_pptx_code.py``. This case
is about the deck that comes out. ``CheckReport.ipynb`` beside this file is
the manual companion.
"""

import pytest

pptx = pytest.importorskip("pptx")
pytest.importorskip("pygments")

from _setup_colorcode import CASE_DIR, KEYWORD, MONOKAI, config
from common_case import difference, fold, portable, reference, run_pptx_case, said
from pptx.oxml.ns import qn
from pptx.util import Pt

REFERENCE = CASE_DIR / "expected" / "colorcode_pptx.json"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return run_pptx_case(config("pptx"), tmp_path_factory.mktemp("pptx"))


@pytest.fixture(scope="module")
def deck(built):
    return pptx.Presentation(built)


def code_box(deck, title, index=0):
    """The *index*-th box of the slide titled *title* that holds a listing."""
    (slide,) = [s for s in deck.slides if s.shapes.title.text_frame.text == title]
    boxes = [
        shape
        for shape in slide.shapes
        if shape.has_text_frame
        and shape != slide.shapes.title
        and any(
            r._r.rPr is not None and r._r.rPr.get("noProof")
            for p in shape.text_frame.paragraphs
            for r in p.runs
        )
    ]
    return boxes[index]


def runs(box):
    return [r for p in box.text_frame.paragraphs for r in p.runs if r.text.strip()]


def test_the_deck_says_what_the_reference_says(built):
    """No dates in this deck: the digits are kept."""
    expected = [fold(line) for line in reference(REFERENCE, normalised=False)]
    got = portable(said(built), built.parent)

    assert got == expected, difference(expected, got)


def test_a_keyword_has_the_style_s_colour(deck):
    box = code_box(deck, "A whole file, the language from its name")
    first = runs(box)[0]
    assert (first.text, str(first.font.color.rgb), first.font.bold) == (
        "def",
        KEYWORD,
        True,
    )
    assert all(r.font.name == "Consolas" for r in runs(box))


def test_highlighted_lines_and_the_size(deck):
    box = code_box(deck, "Lines 3-7, numbered, 5-6 highlighted, 18 pt")
    lines = box.text_frame.paragraphs
    lit = [
        any(r._r.rPr.find(qn("a:highlight")) is not None for r in p.runs) for p in lines
    ]
    assert lit == [False, False, True, True, False]
    assert {r.font.size for r in runs(box)} == {Pt(18)}
    assert [p.runs[0].text.strip() for p in lines] == ["3", "4", "5", "6", "7"]


def test_the_dark_block_takes_the_tag_s_style(deck):
    box = code_box(deck, "A dark block names its own style")
    colours = {str(r.font.color.rgb) for r in runs(box)} - {"F8F8F2"}
    assert colours and colours <= MONOKAI
    assert box.fill.fore_color.rgb == pptx.dml.color.RGBColor.from_string("272822")


def test_fortran_keeps_its_columns(deck):
    box = code_box(deck, "Fixed-form Fortran is shown as written")
    assert box.text_frame.paragraphs[1].text == "      PROGRAM AREA"


def test_a_placeholder_and_a_marker_side_by_side(deck):
    title = "In a placeholder, the language named"
    placeholder = code_box(deck, title, 0)
    marker = code_box(deck, title, 1)
    assert placeholder.is_placeholder
    assert placeholder.text_frame.paragraphs[2].runs[0].text == "for"
    assert marker.text_frame.text == "def unit():\n    return Circle(1)  # a tab before"
    assert {r.font.size for r in runs(marker)} == {Pt(12)}


def test_without_colours_the_runs_keep_the_template_s(deck):
    box = code_box(deck, "Without colours - unknown language, missing file")
    assert {r.font.color.rgb for r in runs(box)} == {
        pptx.dml.color.RGBColor.from_string("333333")
    }
