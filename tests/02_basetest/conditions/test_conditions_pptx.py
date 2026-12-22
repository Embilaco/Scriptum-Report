"""``_if_`` in a PowerPoint deck, built and read back.

``conditions_pptx.yaml`` asks what ``conditions_docx.yaml`` asks: every operator
of a ``_test_`` on every source it may be asked of, once holding and once not,
one slide per group. Each ``_if_`` answers with a green TRUE box from ``_then_``
or a red FALSE box from ``_else_``. The slides behind them show what a branch
may hold: a fill, whole slides, another ``_if_``, an ``_include_``.

How a test is decided is the loader's business and is tested in
``yaml_loader/test_yaml_conditions.py``. This case is about the deck that comes
out. ``CheckReport.ipynb`` beside this file is the manual companion.
"""

import pytest

pptx = pytest.importorskip("pptx")
from _setup_conditions import CASE_DIR, GROUPS, WARNED, config, missing_tests
from common_case import difference, reference, run_pptx_case, said, shapes
from pptx.enum.shapes import MSO_SHAPE_TYPE

from Scriptum import ReportDataFile

REFERENCE = CASE_DIR / "expected" / "conditions_pptx.json"

GREEN, RED = "2E7D32", "C62828"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return run_pptx_case(config("pptx"), tmp_path_factory.mktemp("pptx"))


def boxes(slide):
    return shapes(slide, MSO_SHAPE_TYPE.TEXT_BOX)


def slide_titled(deck, title):
    (slide,) = [s for s in deck.slides if s.shapes.title.text_frame.text == title]
    return slide


def test_the_deck_asks_every_operator_in_both_outcomes():
    """An operator added to the loader fails here until the case asks it."""
    assert missing_tests("pptx") == []


def test_the_deck_says_what_the_reference_says(built):
    """The digits are kept: no date in this deck moves with the day."""
    expected, got = reference(REFERENCE, normalised=False), said(built)

    assert got == expected, difference(expected, got)
    assert not [line for line in got if line.startswith("WRONG")]


@pytest.mark.parametrize("title, begins", GROUPS.items())
def test_every_test_of_a_group_takes_the_same_branch(built, title, begins):
    lines = boxes(slide_titled(pptx.Presentation(built), title))

    assert lines
    texts = [box.text_frame.text for box in lines]
    assert [text for text in texts if not text.startswith(begins)] == []
    colour = GREEN if begins.startswith("TRUE") else RED
    runs = [r for box in lines for p in box.text_frame.paragraphs for r in p.runs]
    assert {str(r.font.color.rgb) for r in runs if r.text.strip()} == {colour}
    # each at the `top` its own branch gave it, so none covers another
    tops = [box.top for box in lines]
    assert tops == sorted(set(tops))


def test_a_branch_brings_its_slides_in_place(built):
    titles = [s.shapes.title.text_frame.text for s in pptx.Presentation(built).slides]

    assert titles == [
        *GROUPS,
        "TRUE - the title comes from _then_",
        "TRUE - first slide of the branch",
        "TRUE - second slide of the branch",
        "FALSE - only _else_, unless Status is failed",
        "FALSE - completed, but not over 100 iterations",
        "TRUE - from fragments/pptx_then.yaml",
        "FALSE - from fragments/pptx_else.yaml",
        "FALSE - a missing _include_ was not followed",
        "An _include_ inside a marker",
    ]


def test_an_include_in_a_branch_brings_its_fragment(built):
    deck = pptx.Presentation(built)

    def texts(title):
        return [box.text_frame.text.strip() for box in boxes(slide_titled(deck, title))]

    # the fragment holds an _if_ of its own, whose branch includes again
    assert texts("TRUE - from fragments/pptx_then.yaml") == [
        "TRUE - from fragments/pptx_line_a.yaml"
    ]
    # a glob inside a marker
    assert texts("An _include_ inside a marker") == [
        "TRUE - from fragments/pptx_line_a.yaml",
        "TRUE - from fragments/pptx_line_b.yaml",
    ]


def test_only_the_undecidable_tests_warn(built):
    warnings = ReportDataFile(built.parent / "conditions_pptx.yaml").warnings

    assert len(warnings) == len(WARNED), warnings
    for warning, words in zip(warnings, WARNED, strict=True):
        assert words in warning
