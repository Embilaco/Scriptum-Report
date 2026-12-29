#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

"""Tables of contents are emptied, not broken (``Scriptum._docx.fields``).

A TOC field runs over many paragraphs: begin, instruction and separate in the
first, the end in the last. The first cleaner emptied every paragraph after
the second and took the end with them, which left a field that never closed;
Word then found no table of contents in the file (checked over COM). These
tests hold the shape that works: every TOC field keeps begin, instruction,
separate and end, and only the stale result between separate and end goes.
That Word really updates such a field was checked by hand on 2026-12-29 --
Word is not part of the suite.
"""

from pathlib import Path

import pytest

pytest.importorskip("docx")  # Scriptum._docx needs the library
from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn

from Scriptum._docx.fields import (
    PLACEHOLDER,
    askToUpdateFields,
    emptyTablesOfContents,
    tocFields,
)

TEMPLATE = Path(__file__).resolve().parent.parent / "simple" / "template.docx"


def kinds(root):
    return [c.get(qn("w:fldCharType")) for c in root.iter(qn("w:fldChar"))]


def instructions(root):
    return [t.text.strip() for t in root.iter(qn("w:instrText"))]


def balanced(root):
    depth = 0
    for kind in kinds(root):
        depth += {"begin": 1, "end": -1}.get(kind, 0)
        if depth < 0:
            return False
    return depth == 0


def test_the_template_has_three_toc_fields_with_stale_entries():
    """The premise: contents, list of tables, list of figures -- the last two
    outside the content control -- and entries that point to bookmarks."""
    body = Document(str(TEMPLATE)).element.body
    tocs = [i for i in instructions(body) if i.startswith("TOC")]
    assert len(tocs) == 3
    assert any(i.startswith("PAGEREF") for i in instructions(body))
    assert len(tocFields(body)) == 3


def test_every_toc_field_keeps_its_frame_and_loses_its_entries():
    document = Document(str(TEMPLATE))
    body = document.element.body
    before = [i for i in instructions(body) if not i.startswith("PAGEREF")]

    assert emptyTablesOfContents(body) == 3

    assert balanced(body), "a field that begins must end"
    assert not any(i.startswith("PAGEREF") for i in instructions(body))
    assert instructions(body) == before, "the instructions stay as written"
    texts = [p.text for p in document.paragraphs]
    assert texts.count(PLACEHOLDER) == 2  # the two lists; the TOC is in an sdt
    sdt = body.find(qn("w:sdt")).find(qn("w:sdtContent"))
    paragraphs = sdt.findall(qn("w:p"))
    assert [p.xpath("string(.)") for p in paragraphs] == [
        "Contents",
        ' TOC \\o "1-3" \\h \\z \\u ' + PLACEHOLDER,
    ]
    assert kinds(sdt) == ["begin", "separate", "end"], (
        "the end of the TOC stays inside its content control"
    )


def test_emptying_twice_changes_nothing_more():
    body = Document(str(TEMPLATE)).element.body
    emptyTablesOfContents(body)
    once = body.xml
    assert emptyTablesOfContents(body) == 3
    assert body.xml == once


def test_no_placeholder_leaves_the_result_empty():
    document = Document(str(TEMPLATE))
    emptyTablesOfContents(document.element.body, placeholder="")
    assert PLACEHOLDER not in document.element.body.xml
    assert balanced(document.element.body)


def a_body(paragraphs):
    return parse_xml(f"<w:body {nsdecls('w')}>{''.join(paragraphs)}</w:body>")


BEGIN = '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
SEPARATE = '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
END = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'


def instr(text):
    return f'<w:r><w:instrText xml:space="preserve">{text}</w:instrText></w:r>'


def text(words):
    return f"<w:r><w:t>{words}</w:t></w:r>"


def test_a_field_in_one_paragraph():
    body = a_body(
        [
            "<w:p>"
            + text("before")
            + BEGIN
            + instr(" TOC \\o ")
            + SEPARATE
            + text("stale")
            + END
            + text("after")
            + "</w:p>"
        ]
    )
    assert emptyTablesOfContents(body, placeholder="new") == 1
    assert body.xpath("string(.)") == "before TOC \\o newafter"
    assert kinds(body) == ["begin", "separate", "end"]


def test_other_fields_are_left_alone():
    body = a_body(
        ["<w:p>" + BEGIN + instr(" PAGE ") + SEPARATE + text("3") + END + "</w:p>"]
    )
    assert emptyTablesOfContents(body) == 0
    assert body.xpath("string(.)") == " PAGE 3"


def test_a_shape_not_understood_is_named_and_left_alone(capsys):
    """A separate inside a hyperlink is not what Word writes; rather a stale
    table than a broken one."""
    body = a_body(
        [
            "<w:p>"
            + BEGIN
            + instr(" TOC ")
            + "<w:hyperlink>"
            + SEPARATE
            + text("stale")
            + "</w:hyperlink></w:p>",
            "<w:p>" + END + "</w:p>",
        ]
    )
    before = body.xml
    assert emptyTablesOfContents(body) == 0
    assert body.xml == before
    assert "WARNING" in capsys.readouterr().out


def test_word_is_asked_to_update_once_and_in_schema_order():
    document = Document(str(TEMPLATE))
    askToUpdateFields(document)
    askToUpdateFields(document)
    settings = document.settings.element
    flags = settings.findall(qn("w:updateFields"))
    assert len(flags) == 1
    assert flags[0].get(qn("w:val")) == "true"
    names = [child.tag for child in settings]
    position = names.index(qn("w:updateFields"))
    for later in ("w:compat", "w:rsids", "w:themeFontLang"):
        if qn(later) in names:
            assert names.index(qn(later)) > position, later


def test_a_plain_document_is_not_asked():
    assert Document(str(TEMPLATE)).settings.element.find(qn("w:updateFields")) is None


def test_save_asks_only_when_told(tmp_path, capsys):
    import Scriptum

    managed = Scriptum.ManagedDocx(str(TEMPLATE))
    managed.save(str(tmp_path / "plain.docx"))
    managed.save(str(tmp_path / "asked.docx"), updatefields=True)
    capsys.readouterr()

    def asks(name):
        settings = Document(str(tmp_path / name)).settings.element
        return settings.find(qn("w:updateFields")) is not None

    assert not asks("plain.docx")
    assert asks("asked.docx")
