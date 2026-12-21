"""``Section.delete`` takes ``verbose`` like the method it overrides.

``StructuredElement.delete(verbose=True)`` is the interface every element of a
docx structure is deleted through, and ``structure.py`` calls it as
``e.delete(verbose=verbose)``. ``Section`` overrode it as ``delete(self)``,
so a section reached through that interface would have died on a TypeError
(pyright: reportIncompatibleMethodOverride). It now accepts ``verbose`` and,
having no wrapped children to pass it on to, honours it: the header/footer
corrections are said only when verbose.
"""

import inspect
from types import SimpleNamespace

import pytest

pytest.importorskip("docx")  # Scriptum._docx needs the library
from docx import Document

from Scriptum._docx.section.section import Section
from Scriptum._docx.structure import StructuredElement


def test_the_override_keeps_the_base_signature():
    base = inspect.signature(StructuredElement.delete).parameters["verbose"]
    mine = inspect.signature(Section.delete).parameters["verbose"]
    assert mine.kind == base.kind
    assert mine.default == base.default is True


def a_section_with_its_own_header():
    """A python-docx section with content and an unlinked header and footer.

    ``delete`` reads nothing of the wrapper but the native section, so the
    wrapper is stood in for rather than built from a tagged template.
    """
    document = Document()
    document.add_paragraph("<section:foo>")
    document.add_paragraph("</section:foo>")
    native = document.sections[0]
    native.header.is_linked_to_previous = False
    native.footer.is_linked_to_previous = False
    return document, SimpleNamespace(section=native)


@pytest.mark.parametrize("verbose, said", [(True, True), (False, False)])
def test_verbose_decides_whether_the_corrections_are_said(capsys, verbose, said):
    document, section = a_section_with_its_own_header()

    Section.delete(section, verbose=verbose)

    out = capsys.readouterr().out
    assert ("INFO: Correcting header" in out) is said
    assert ("INFO: Correcting footer" in out) is said
    # the work is done either way
    assert section.section.header.is_linked_to_previous
    assert section.section.footer.is_linked_to_previous
    assert not [p for p in document.paragraphs if p.text]


def test_the_default_still_says_them(capsys):
    _, section = a_section_with_its_own_header()

    Section.delete(section)

    assert "INFO: Correcting header" in capsys.readouterr().out
