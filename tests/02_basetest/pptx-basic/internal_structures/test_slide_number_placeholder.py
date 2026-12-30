#
# part of:
#   S C R I P T U M
#
"""A layout's slide number placeholder is left to PowerPoint.

PowerPoint shows the slide number as a field, a hash between single angle
quotation marks on the layout. Scriptum does not fill it, and it no longer
names it among the placeholders it cannot use. The same typed as ``<#>`` is
taken the same way. A slide number placeholder that carries a tag is still
reported, since that tag would be lost.
"""

from pathlib import Path

import pytest

pptx = pytest.importorskip("pptx")
from pptx.enum.shapes import PP_PLACEHOLDER_TYPE
from pptx.oxml.ns import qn

from Scriptum._pptx.slide import Slide, isSlideNumber

THIS_DIR = Path(__file__).resolve().parent
TEMPLATE = THIS_DIR / "placeholders.pptx"
LAYOUT = "PlaceholderSlide"


def _layout(text=None):
    """The template's PlaceholderSlide, its slide number showing *text*."""
    prs = pptx.Presentation(str(TEMPLATE))
    layout = next(lay for lay in prs.slide_layouts if lay.name == LAYOUT)
    number = next(
        ph
        for ph in layout.placeholders
        if ph.placeholder_format.type == PP_PLACEHOLDER_TYPE.SLIDE_NUMBER
    )
    if text is not None:
        runs = number._element.iter(qn("a:t"))
        first = next(runs)
        first.text = text
        for rest in list(runs):
            rest.text = ""
    return prs, layout, number


def _warnings(capsys, text=None):
    prs, layout, number = _layout(text)
    capsys.readouterr()
    Slide(prs, layout)
    return number, capsys.readouterr().out


def test_template_shows_the_powerpoint_field():
    _prs, _layout_, number = _layout()
    assert number.text == "\u2039#\u203a"


@pytest.mark.parametrize("text", [None, "<#>", " <#> "])
def test_slide_number_is_not_reported(capsys, text):
    number, out = _warnings(capsys, text)
    assert isSlideNumber(number)
    # the layout has other placeholders Scriptum cannot use, so the
    # warning itself still comes -- only the slide number is not in it
    assert "cannot be used on layout" in out
    assert "#" not in out


def test_slide_number_with_a_tag_is_still_reported(capsys):
    number, out = _warnings(capsys, "<pagenumber/>")
    assert not isSlideNumber(number)
    assert "<pagenumber/>" in out
