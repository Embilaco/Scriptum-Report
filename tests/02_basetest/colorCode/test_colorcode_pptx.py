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


# ------------------------------------------------------------ the fit


EMU_PER_PT = 12700


def powerpoint_height(box):
    """The height PowerPoint's own fit gives *box*: its insets plus its
    lines, each 1.2 times its size (checked against PowerPoint 2026-12-28)."""
    frame = box.text_frame
    insets = frame.margin_top + frame.margin_bottom
    lines = sum(1.2 * (p.runs[0].font.size or Pt(14)).pt for p in frame.paragraphs)
    return insets + round(lines * EMU_PER_PT)


@pytest.mark.parametrize(
    "title",
    [
        "A whole file, the language from its name",
        "Lines 3-7, numbered, 5-6 highlighted, 18 pt",
        "Fixed-form Fortran is shown as written",
        "Too wide at 14 pt - shrunk to fit",
        "Too wide at 10 pt - broken, with a mark",
    ],
)
def test_a_box_at_a_marker_is_as_high_as_powerpoint_would_make_it(deck, title):
    box = code_box(deck, title)
    assert abs(box.height - powerpoint_height(box)) < 2 * EMU_PER_PT
    autofit = box.text_frame._txBody.bodyPr.find(qn("a:spAutoFit"))
    assert autofit is not None  # and stays fitted when someone edits it


def test_too_wide_shrinks_until_the_longest_line_fits(deck):
    box = code_box(deck, "Too wide at 14 pt - shrunk to fit")
    assert {r.font.size for r in runs(box)} == {Pt(11.5)}
    assert len(box.text_frame.paragraphs) == 2  # not broken


def test_too_wide_at_the_minimum_breaks_with_the_mark(deck):
    box = code_box(deck, "Too wide at 10 pt - broken, with a mark")
    lines = [p.text for p in box.text_frame.paragraphs]
    assert {r.font.size for r in runs(box)} == {Pt(10)}
    assert len(lines) == 4
    assert (
        lines[3].startswith("       »") and lines[3].strip()[1:] in lines[2] + lines[3]
    )


def test_too_high_stops_at_the_marker_and_says_so(built, deck, capsys):
    box = code_box(deck, "Too high - 10 pt, then it runs over")
    assert {r.font.size for r in runs(box)} == {Pt(10)}
    assert box.height < powerpoint_height(box)  # the marker's bottom, not more
    assert box.text_frame._txBody.bodyPr.find(qn("a:spAutoFit")) is None


def test_the_run_says_what_does_not_fit(tmp_path_factory, capsys):
    run_pptx_case(config("pptx"), tmp_path_factory.mktemp("again"))
    said_ = capsys.readouterr().out
    assert said_.count("does not fit its box even at 10 pt (40 lines)") == 1
    assert "overflows its box" not in said_  # the fit has spoken for its boxes


def test_a_fontsize_sizes_any_text_not_only_code(deck):
    (slide,) = [
        s for s in deck.slides if s.shapes.title.text == "Any text takes a fontsize"
    ]
    title = slide.shapes.title.text_frame
    assert {r.font.size for p in title.paragraphs for r in p.runs} == {Pt(32)}
