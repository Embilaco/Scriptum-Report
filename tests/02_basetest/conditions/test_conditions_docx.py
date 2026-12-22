"""``_if_`` in a Word document, built and read back.

``conditions_docx.yaml`` asks every operator of a ``_test_`` on every source it
may be asked of, once holding and once not, and each ``_if_`` answers with a
green TRUE line from ``_then_`` or a red FALSE line from ``_else_``. Two further
sections show what a branch may hold -- a fill, whole subsections, another
``_if_``, an ``_include_`` -- and the last branch holds a whole section.

How a test is decided is the loader's business and is tested in
``yaml_loader/test_yaml_conditions.py``. This case is about the document that
comes out. ``CheckReport.ipynb`` beside this file is the manual companion.
"""

import pytest

docx = pytest.importorskip("docx")

from _setup_conditions import CASE_DIR, GROUPS, WARNED, config, missing_tests
from common_case import difference, reference, run_docx_case, said

from Scriptum import ReportDataFile

REFERENCE = CASE_DIR / "expected" / "conditions_docx.json"

GREEN, RED = "2E7D32", "C62828"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return run_docx_case(config("docx"), tmp_path_factory.mktemp("docx"))


def under(document, title, style="Heading 2"):
    """The paragraphs with text between the heading *title* and the next one."""
    found, inside = [], False
    for paragraph in document.paragraphs:
        if paragraph.style.name.startswith("Heading"):
            inside = paragraph.text == title and paragraph.style.name == style
        elif inside and paragraph.text.strip():
            found.append(paragraph)
    return found


def test_the_document_asks_every_operator_in_both_outcomes():
    """An operator added to the loader fails here until the case asks it."""
    assert missing_tests("docx") == []


def test_the_document_says_what_the_reference_says(built):
    """The digits are kept: no date in this document moves with the day."""
    expected, got = reference(REFERENCE, normalised=False), said(built)

    assert got == expected, difference(expected, got)
    assert not [line for line in got if line.startswith("WRONG")]


@pytest.mark.parametrize("title, begins", GROUPS.items())
def test_every_test_of_a_group_takes_the_same_branch(built, title, begins):
    description, *lines = under(docx.Document(built), title)

    assert description.text.startswith("Only ")
    assert lines
    assert [p.text for p in lines if not p.text.startswith(begins)] == []
    colour = GREEN if begins.startswith("TRUE") else RED
    assert {str(r.font.color.rgb) for p in lines for r in p.runs if r.text} == {colour}


def test_a_branch_brings_its_subsections_in_place(built):
    outline = [
        p.text
        for p in docx.Document(built).paragraphs
        if p.style.name.startswith("Heading")
    ]

    assert outline[outline.index("What a branch may hold") :] == [
        "What a branch may hold",
        "TRUE - first subsection of the branch",
        "TRUE - second subsection of the branch",
        "FALSE - only _else_, unless Status is failed",
        "FALSE - completed, but not over 100 iterations",
        "Includes inside a branch",
        "TRUE - from fragments/docx_then.yaml",
        "FALSE - from fragments/docx_else.yaml",
        "FALSE - a missing _include_ was not followed",
        "An _include_ inside a marker",
        "TRUE - the run is completed",
    ]


def test_an_include_in_a_branch_brings_its_fragment(built):
    document = docx.Document(built)

    def texts(title):
        return [p.text for p in under(document, title)]

    # the fragment holds an _if_ of its own, whose branch includes again
    assert texts("TRUE - from fragments/docx_then.yaml") == [
        "TRUE - from fragments/docx_line_a.yaml"
    ]
    # a glob inside a marker
    assert texts("An _include_ inside a marker") == [
        "TRUE - from fragments/docx_line_a.yaml",
        "TRUE - from fragments/docx_line_b.yaml",
    ]


def test_only_the_undecidable_tests_warn(built):
    warnings = ReportDataFile(built.parent / "conditions_docx.yaml").warnings

    assert len(warnings) == len(WARNED), warnings
    for warning, words in zip(warnings, WARNED, strict=True):
        assert words in warning
