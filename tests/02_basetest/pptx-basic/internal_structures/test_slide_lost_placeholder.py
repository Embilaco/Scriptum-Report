#
# part of:
#   S C R I P T U M
#
"""A layout placeholder that finds no partner on the new slide.

Scriptum pairs the layout's tagged placeholders with the slide's by position
and size. One left over is named by its tags in a WARNING; building that
warning raised a ValueError (three values per entry, unpacked as two).
"""

from pathlib import Path

import pytest

pptx = pytest.importorskip("pptx")

from Scriptum._pptx.slide import Slide

THIS_DIR = Path(__file__).resolve().parent
TEMPLATE = THIS_DIR / "placeholders.pptx"


def test_a_placeholder_without_partner_is_named(capsys, monkeypatch):
    """A layout placeholder that finds no partner on the slide is warned
    about by its tag; the warning raised a ValueError instead."""
    prs = pptx.Presentation(str(TEMPLATE))
    layout = next(lay for lay in prs.slide_layouts if lay.name == "Blank")
    slides = type(prs.slides)
    add_slide = slides.add_slide

    def moved(self, slide_layout):
        slide = add_slide(self, slide_layout)
        # a slide placeholder shows none of the layout's text: find it by idx
        idx = next(
            ph.placeholder_format.idx
            for ph in slide_layout.placeholders
            if "<reference/>" in ph.text
        )
        reference = slide.placeholders[idx]
        reference.left = reference.left + 1
        return slide

    monkeypatch.setattr(slides, "add_slide", moved)
    capsys.readouterr()
    Slide(prs, layout)
    out = capsys.readouterr().out
    assert "we lost some placeholders" in out
    assert "<reference/>" in out
