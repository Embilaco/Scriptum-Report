#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""``Section.delete`` leaves every other section's headers, footers and page
setup as they were -- the last section included.

Word keeps a section's settings (``w:sectPr``) at its end; the last section's
stand at the end of the body and cannot go. Deleting the last section used to
remove the previous section's break as well, which put that section's text
under the deleted section's settings, and then set "link to previous", which
gave it the header of the section before that (docs/Intro.md 2.1, *Removing a
section*). Now the previous ``w:sectPr`` moves to the end of the body in place
of the deleted one. A first or middle section takes its own ``w:sectPr`` with
its last paragraph and never had the problem; it is pinned here all the same.

``delete`` reads nothing of the wrapper but the native section, so the
wrapper is stood in for rather than built from a tagged template.

``verbose`` stays in the signature: ``StructuredElement.delete(verbose=True)``
is the interface every element of a docx structure is deleted through, and
``structure.py`` calls it as ``e.delete(verbose=verbose)``.
"""

import inspect
from types import SimpleNamespace

import pytest

pytest.importorskip("docx")  # Scriptum._docx needs the library
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Cm

from Scriptum._docx.section.section import Section
from Scriptum._docx.structure import StructuredElement


def test_the_override_keeps_the_base_signature():
    base = inspect.signature(StructuredElement.delete).parameters["verbose"]
    mine = inspect.signature(Section.delete).parameters["verbose"]
    assert mine.kind == base.kind
    assert mine.default == base.default is True


def three_sections():
    """Sections 1..3, each with its own header, footer and first-page header;
    section 2 is landscape so its page setup can be told apart. As in a
    template, the closing tag stands in the paragraph that carries the break
    (``add_section`` appends that paragraph)."""
    document = Document()
    for i in (1, 2, 3):
        document.add_paragraph(f"<section:s{i}>")
        document.add_paragraph(f"BODY-{i}")
        if i < 3:
            document.add_section()
            document.paragraphs[-1].text = f"</section:s{i}>"
        else:
            document.add_paragraph(f"</section:s{i}>")
    for i, section in enumerate(document.sections, 1):
        section.header.is_linked_to_previous = False
        section.footer.is_linked_to_previous = False
        section.header.paragraphs[0].text = f"HEADER-{i}"
        section.footer.paragraphs[0].text = f"FOOTER-{i}"
        section.different_first_page_header_footer = True
        section.first_page_header.is_linked_to_previous = False
        section.first_page_header.paragraphs[0].text = f"FIRST-{i}"
    second = document.sections[1]
    second.orientation = WD_ORIENT.LANDSCAPE
    second.page_width, second.page_height = Cm(29.7), Cm(21)
    return document


def delete(document, k):
    Section.delete(SimpleNamespace(section=document.sections[k - 1]))


def what_remains(document):
    return [
        (
            next(p.text for p in s.iter_inner_content() if "BODY" in p.text),
            s.header.paragraphs[0].text,
            s.footer.paragraphs[0].text,
            s.first_page_header.paragraphs[0].text,
        )
        for s in document.sections
    ]


def row(i):
    return (f"BODY-{i}", f"HEADER-{i}", f"FOOTER-{i}", f"FIRST-{i}")


@pytest.mark.parametrize(
    "k, kept",
    [(1, (2, 3)), (2, (1, 3)), (3, (1, 2))],
    ids=["first", "middle", "last"],
)
def test_every_other_section_keeps_its_headers_and_footers(k, kept):
    document = three_sections()

    delete(document, k)

    assert what_remains(document) == [row(i) for i in kept]
    assert not any(f"BODY-{k}" in p.text for p in document.paragraphs)


def test_the_last_section_hands_its_page_setup_back():
    document = three_sections()
    width = document.sections[1].page_width  # Cm(29.7), rounded to twips

    delete(document, 3)

    last = document.sections[-1]
    assert last.orientation == WD_ORIENT.LANDSCAPE
    assert last.page_width == width


def test_the_previous_sections_closing_paragraph_stays_while_it_says_something():
    document = three_sections()

    delete(document, 3)

    assert "</section:s2>" in [p.text for p in document.paragraphs]


def test_an_empty_closing_paragraph_goes_with_the_break():
    """With nothing left in it -- ``</section:s2>`` alone, blanked by the
    clean-up before ``section:template`` is removed -- the paragraph that
    carried the break would end the document as an empty line, or a blank
    page; cleardust never takes a section's last paragraph."""
    document = three_sections()
    closing = next(p for p in document.paragraphs if p.text == "</section:s2>")
    closing.text = ""
    count = len(document.paragraphs)

    delete(document, 3)

    assert [p.text for p in document.paragraphs][-1] == "BODY-2"
    assert len(document.paragraphs) == count - 4  # section 3, and the blank one
    assert len(document.sections) == 2


@pytest.mark.parametrize("k", [1, 2, 3])
def test_the_deleted_sections_header_parts_leave_the_file(k):
    document = three_sections()

    delete(document, k)

    texts = [
        rel.target_part.element.xpath("string(.)")
        for rel in document.part.rels.values()
        if rel.reltype.endswith(("/header", "/footer"))
    ]
    assert not [t for t in texts if t.endswith(f"-{k}")]
    assert len(texts) == 6  # two sections, a header, a first header, a footer


def test_nothing_is_said(capsys):
    delete(three_sections(), 3)

    assert capsys.readouterr().out == ""
