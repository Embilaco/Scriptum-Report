"""The text-fit check: a filled text that overflows its box is warned about.

PowerPoint does not shrink a text on opening (``auto_size`` takes effect only
once the text is edited), so an overlong fill shows as text running out of
its box. ``Scriptum._pptx.textfit`` measures it at build time and prints one
WARNING naming the tag -- and changes nothing: no size, no font, no autofit.

The measuring needs a TrueType file, which python-pptx finds on Windows and
macOS only. The tests that measure are skipped where there is none; the skip
path itself is pinned everywhere, Linux included.
"""

import sys

import pytest

pytest.importorskip("pptx")  # Scriptum._pptx needs the library
from lxml import etree
from pptx import Presentation
from pptx.util import Inches, Pt

from Scriptum._pptx import textfit
from Scriptum._pptx.textfit import FitCheck, findFontFile, textStyle

LONG = " ".join(["a text far too long for the little box it is put in"] * 12)

FONT = findFontFile("Calibri", False, False) or findFontFile("Arial", False, False)
measuring = pytest.mark.skipif(FONT is None, reason="no font file to measure with")


@pytest.fixture
def slide():
    deck = Presentation()
    return deck.slides.add_slide(deck.slide_layouts[6])


def textbox(slide, text, size=18, family="Calibri", width=2, height=1):
    shape = slide.shapes.add_textbox(0, 0, Inches(width), Inches(height))
    run = shape.text_frame.paragraphs[0].add_run()
    run.text = text
    if size is not None:
        run.font.size = Pt(size)
    if family is not None:
        run.font.name = family
    return shape


def xml(shape):
    return etree.tostring(shape._element)


# ------------------------------------------------------------ measuring


@measuring
def test_an_overflowing_text_is_warned_about_with_its_tag(slide, capsys):
    shape = textbox(slide, LONG, family="Calibri" if "alibri" in FONT else "Arial")

    warning = FitCheck().check(shape, "text:summary")

    assert warning is not None
    assert warning.startswith("WARNING: text at 'text:summary' overflows its box")
    assert "written at 18 pt" in warning
    assert warning in capsys.readouterr().out


@measuring
def test_a_text_that_fits_says_nothing(slide, capsys):
    shape = textbox(slide, "short", family="Calibri" if "alibri" in FONT else "Arial")

    assert FitCheck().check(shape, "text:title") is None
    assert capsys.readouterr().out == ""


@measuring
def test_the_check_changes_nothing(slide):
    shape = textbox(slide, LONG, family="Calibri" if "alibri" in FONT else "Arial")
    before = xml(shape)

    FitCheck().check(shape, "text:summary")

    assert xml(shape) == before


@measuring
def test_a_one_line_field_lower_than_its_line_is_not_an_overflow(slide):
    """Templates draw form fields lower than a line plus margins (14 pt for
    10.5 pt text); PowerPoint draws the line whole. More lines than the box
    holds is the overflow, not that."""
    family = "Calibri" if "alibri" in FONT else "Arial"
    field = textbox(slide, "0815", size=10.5, family=family, height=0.2)
    wraps = textbox(slide, LONG, size=10.5, family=family, height=0.2)

    assert FitCheck().check(field, "proj_no") is None
    assert FitCheck().check(wraps, "summary") is not None


@measuring
def test_a_word_wider_than_its_box_is_measured_not_a_crash(slide):
    """python-pptx's own search raises TypeError when one word is wider than
    the box at a size it tries; that size simply does not fit."""
    family = "Calibri" if "alibri" in FONT else "Arial"
    shape = textbox(slide, "Donaudampfschifffahrt", size=24, family=family, width=1)

    warning = FitCheck().check(shape, "text:word")

    assert warning is not None and "fits at" in warning


def test_a_box_narrower_than_its_margins_is_not_measured(slide, monkeypatch):
    monkeypatch.setattr(textfit, "findFontFile", lambda *a: "unused.ttf")
    shape = textbox(slide, "x", width=0.1)

    assert FitCheck().check(shape, "text:x") is None


# --------------------------------------------------- what is measured


def test_with_runs_of_different_sizes_the_largest_counts(slide):
    shape = textbox(slide, "small ", size=10)
    paragraph = shape.text_frame.paragraphs[0]
    big = paragraph.add_run()
    big.text = "BIG"
    big.font.size = Pt(28)
    big.font.bold = True

    assert textStyle(shape) == (28.0, "Calibri", True, False)


def test_a_text_whose_size_nobody_states_is_not_checked(slide, capsys):
    shape = textbox(slide, LONG, size=None)

    assert textStyle(shape) is None
    assert FitCheck().check(shape, "text:summary") is None
    assert capsys.readouterr().out == ""


def test_an_unfilled_placeholder_still_holding_its_tag_is_skipped(slide, monkeypatch):
    asked = []
    monkeypatch.setattr(FitCheck, "check", lambda self, s, w: asked.append(w))

    FitCheck().checkAll([(textbox(slide, "<text:summary/>"), "text:summary")])

    assert asked == []


# --------------------------------------------- no font file: the skip path


def test_without_a_font_file_it_notes_once_per_report_and_warns_nothing(
    slide, monkeypatch, capsys
):
    """What every Linux run (WSL, CI) goes through, forced here everywhere."""
    monkeypatch.setattr(textfit, "findFontFile", lambda *a: None)
    check = FitCheck()

    found = check.checkAll(
        [
            (textbox(slide, LONG), "text:one"),
            (textbox(slide, LONG, family="Arial"), "text:two"),
        ]
    )

    out = capsys.readouterr().out
    assert found == []
    assert out.count("NOTE: text fit not checked") == 1
    assert "WARNING" not in out


@pytest.mark.skipif(
    sys.platform.startswith(("win32", "darwin")),
    reason="python-pptx knows the font directories here",
)
def test_on_linux_there_is_no_font_file_and_no_error():
    assert findFontFile("Calibri", False, False) is None
