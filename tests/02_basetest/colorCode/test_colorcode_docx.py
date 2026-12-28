#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""Source code in a Word document, built and read back.

``colorcode_docx.yaml`` shows every option of a listing: one filled where its
tag stands, then one group per option, the head saying what it shows, the
listing added at the group's marker from a block of the template section. The
text must be what the reference says; the colours, the highlight and the size
are read off the runs.

How a listing is cut, numbered and coloured is tested in
``test_code_listing.py``, how it is painted in ``test_docx_code.py``. This case
is about the document that comes out. ``CheckReport.ipynb`` beside this file is
the manual companion.
"""

import pytest

docx = pytest.importorskip("docx")
pytest.importorskip("pygments")

from _setup_colorcode import CASE_DIR, KEYWORD, MONOKAI, config
from common_case import difference, fold, portable, reference, run_docx_case, said
from docx.oxml.ns import qn
from docx.shared import Pt

REFERENCE = CASE_DIR / "expected" / "colorcode_docx.json"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return run_docx_case(config("docx"), tmp_path_factory.mktemp("docx"))


@pytest.fixture(scope="module")
def document(built):
    return docx.Document(built)


def listings(document, head=None):
    """The ``Code`` paragraphs, all or those under the heading *head*."""
    found, inside = [], head is None
    for paragraph in document.paragraphs:
        if paragraph.style.name.startswith("Heading"):
            inside = head is None or paragraph.text == head
        elif inside and paragraph.style.name == "Code":
            found.append(paragraph)
    return found


def runs(paragraph):
    return [r for r in paragraph.runs if r.text.strip()]


def test_the_document_says_what_the_reference_says(built):
    """No dates in this document: the digits are kept."""
    expected = [fold(line) for line in reference(REFERENCE, normalised=False)]
    got = portable(said(built), built.parent)

    assert got == expected, difference(expected, got)


def test_one_paragraph_per_listing_lines_broken_inside(document):
    assert len(listings(document)) == 10
    (whole,) = listings(document, "A whole file, the language from its name")
    assert len(whole._p.findall(".//" + qn("w:br"))) == 7


def test_a_keyword_has_the_style_s_colour(document):
    (whole,) = listings(document, "A whole file, the language from its name")
    first = runs(whole)[0]
    assert (first.text, str(first.font.color.rgb), first.font.bold) == (
        "def",
        KEYWORD,
        True,
    )


def test_the_direct_fill_highlights_by_the_file_s_numbers(document):
    (direct,) = listings(document, "Source code in Word")
    shaded = "".join(
        r.text for r in direct.runs if r._r.find(".//" + qn("w:shd")) is not None
    )
    assert shaded.startswith("10") and "return math.pi" in shaded
    assert direct.text.split("\n")[0] == " 4  class Circle:"


def test_the_size_is_set_on_every_run(document):
    (small,) = listings(document, "Lines 3-7, numbered, 5-6 highlighted, 9 pt")
    assert {r.font.size for r in small.runs} == {Pt(9)}


def test_the_dark_block_takes_the_tag_s_style(document):
    (dark,) = listings(document, "A dark block names its own style")
    colours = {str(r.font.color.rgb) for r in runs(dark)} - {"F8F8F2"}
    assert colours and colours <= MONOKAI


def test_without_colours_nothing_is_painted(document):
    plain, missing = listings(
        document, "Without colours - unknown language, missing file"
    )
    assert {str(r.font.color.rgb) for r in runs(plain)} == {"333333"}
    assert missing.text.endswith("nothere.py' not found")


# ------------------------------------------------------------ the fit


def test_too_wide_for_the_page_shrinks_to_8_pt_and_breaks_with_the_mark(document):
    (wide,) = listings(
        document, "Too wide for the page - shrunk, then broken with a mark"
    )
    lines = wide.text.split("\n")
    assert {r.font.size for r in wide.runs if r.text.strip()} == {Pt(8)}
    assert len(lines) > 3
    assert any(line.lstrip().startswith("»") for line in lines)


def test_a_short_listing_is_kept_on_one_page(document):
    for paragraph in listings(document):
        if "not found" not in paragraph.text:  # a note, no listing
            assert paragraph.paragraph_format.keep_together, paragraph.text[:30]


def test_a_fontsize_sizes_any_text_not_only_code(document):
    (line,) = [p for p in document.paragraphs if p.text.startswith("This line is")]
    assert {r.font.size for r in line.runs} == {Pt(14)}
    (listing,) = listings(document, "Any text takes a fontsize")
    assert {r.font.size for r in listing.runs if r.text.strip()} == {Pt(9)}
