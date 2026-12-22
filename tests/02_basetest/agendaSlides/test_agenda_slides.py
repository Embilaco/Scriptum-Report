"""Agenda slides, built and read back: a simple agenda and a complex one.

``agenda_simple.yaml`` lists four sections top-down. ``agenda_complex.yaml`` has
an overview, an arrangement that turns back on itself, items with several lines
and with boxes for ``time`` and ``speaker``, items out of ``_if_``, ``_include_``
and a parameter file, a second agenda on another layout, and one item more than
there are boxes.

The single rules are tested in ``pptx-basic/simple/test_pptx_section_items.py``.
This case is about the decks that come out. ``CheckReport.ipynb`` beside this
file is the manual companion.
"""

import pytest

pptx = pytest.importorskip("pptx")
from _setup_agenda import CASE_DIR, KINDS, announced, config, highlighted
from common_case import difference, reference, run_pptx_case, said

REFERENCES = {
    "simple": CASE_DIR / "expected" / "agenda_simple.json",
    "complex": CASE_DIR / "expected" / "agenda_complex.json",
}


@pytest.fixture(scope="module", params=KINDS)
def built(request, tmp_path_factory):
    kind = request.param
    return kind, run_pptx_case(config(kind), tmp_path_factory.mktemp(kind))


def test_the_deck_says_what_the_reference_says(built):
    """The digits are kept: there is no date in these decks."""
    kind, deck = built
    expected, got = reference(REFERENCES[kind], normalised=False), said(deck)

    assert got == expected, difference(expected, got)
    assert not [line for line in got if line.startswith("WRONG")]


def test_every_agenda_slide_highlights_what_its_title_announces(built):
    slides = pptx.Presentation(built[1]).slides
    agenda = [slide for slide in slides if announced(slide) is not None]

    assert len(agenda) == {"simple": 4, "complex": 10}[built[0]]
    for slide in agenda:
        item = announced(slide)
        assert highlighted(slide) == ([item] if item else [])


def test_only_the_item_without_a_box_warns(tmp_path, capsys):
    run_pptx_case(config("complex"), tmp_path)
    warnings = [
        line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("WARNING")
    ]

    assert len(warnings) == 1, warnings
    assert "6 boxes" in warnings[0]
    assert "7 items - not shown: 'Appendix'" in warnings[0]
