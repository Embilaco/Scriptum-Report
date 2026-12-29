#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""``takestyle`` on a marker: what is added there wears the marker's style.

``<marker:content takestyle/>`` is the template saying *content added here
takes my paragraph style*. Like ``takeindent`` it sits on the marker, which
is the donor: one blueprint is added at many markers, and only the marker
knows which look it wants there.

What is taken, and what is not (decided with the user, 2026-12-29)
-------------------------------------------------------------------
* **Only the style name** -- ``w:pStyle``. The marker's direct paragraph
  formatting carries list membership and section breaks, and its character
  formatting belongs to the ``<marker:.../>`` text nobody ever sees.
* **Every added paragraph still in the default style** takes it. A paragraph
  whose blueprint named a style of its own -- a caption, a list item, a
  heading -- keeps it: a caption that loses ``Caption`` also drops out of
  the table of figures.
* **A paragraph that shows nothing** keeps its style -- the emptied one that
  carried the block's opening tag, or a ``breakbefore`` page break: in a
  heading style either would be an empty entry in the table of contents.
* **Paragraphs inside a table** belong to the table style and are left alone,
  and so is the formatting of every run.
"""

import sys
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")

from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Cm, RGBColor

THIS_DIR = Path(__file__).resolve().parent
CASE_ROOT = THIS_DIR.parent
if str(CASE_ROOT) not in sys.path:
    sys.path.append(str(CASE_ROOT))

from _setup_docx_basic import *  # brings reset_state, os

HEADER = "_scriptum_:\n  version: 5\n  documenttype: docx\n  datadir: .\n_content_:\n"


def template(flags="takestyle", markerStyle="Marker", blockLines=None):
    """One section holding one marker, plus one ``text:block`` blueprint.

    *flags* are written into the marker tag. *markerStyle* is the paragraph
    style the marker wears -- ``None`` leaves it in the default style.
    *blockLines* is a list of ``(text, style_or_None)`` making up the block.
    The ``Marker`` style indents by 2 cm and colours purple; ``Own`` is a
    second style a blueprint paragraph may choose for itself.
    """
    document = docx.Document()

    marker = document.styles.add_style("Marker", WD_STYLE_TYPE.PARAGRAPH)
    marker.paragraph_format.left_indent = Cm(2.0)
    marker.font.color.rgb = RGBColor(0x70, 0x30, 0xA0)
    document.styles.add_style("Own", WD_STYLE_TYPE.PARAGRAPH)

    document.add_paragraph("<section:main>MAIN")
    paragraph = document.add_paragraph(f"<marker:content {flags}/>")
    if markerStyle is not None:
        paragraph.style = document.styles[markerStyle]
    document.add_section()
    document.paragraphs[-1].text = "</section:main>"

    document.add_paragraph("<section:template>")
    document.add_paragraph("<text:block>")
    for text, style in blockLines or BLOCK:
        line = document.add_paragraph(text)
        if style is not None:
            line.style = document.styles[style]
    document.add_paragraph("<placeholder:one/>")
    document.add_paragraph("</text:block>")
    document.add_paragraph("</section:template>")
    return document


def generate(tmp_path, document, times=1):
    """Add ``text:block`` *times* at the marker; the finished document."""
    import Scriptum

    document.save(tmp_path / "built.docx")
    entries = "".join(
        "          - text:block:\n              placeholder:one: filled\n"
        for _ in range(times)
    )
    (tmp_path / "case.yaml").write_text(
        HEADER + "  - section:main:\n      - marker:content:\n" + entries,
        encoding="utf-8",
    )

    os.chdir(tmp_path)
    rdf = Scriptum.ReportDataFile("case.yaml")
    assert not rdf.errors, rdf.errors
    managed = Scriptum.ManagedDocx("built.docx", rdf)
    managed.typesetting(rdf)
    managed.save("out.docx")
    return docx.Document(tmp_path / "out.docx")


def stylesOf(document, text):
    """The style name of every paragraph saying *text*."""
    found = [p.style.name for p in document.paragraphs if p.text.strip() == text]
    assert found, f"{text!r} is not in {[p.text for p in document.paragraphs]}"
    return found


BLOCK = [("opening line", None), ("closing line", None)]


# ------------------------------------------------------- what it does


def test_without_the_flag_the_block_keeps_its_own_style(tmp_path):
    """A template that says nothing gets what it has always got."""
    out = generate(tmp_path, template(flags=""))

    assert stylesOf(out, "opening line") == ["Normal"]
    assert stylesOf(out, "closing line") == ["Normal"]


def test_every_added_paragraph_takes_the_markers_style(tmp_path):
    """All of them, not only the first -- the user's reading."""
    out = generate(tmp_path, template())

    assert stylesOf(out, "opening line") == ["Marker"]
    assert stylesOf(out, "closing line") == ["Marker"]
    assert stylesOf(out, "filled") == ["Marker"]


def test_a_style_the_blueprint_chose_is_kept(tmp_path):
    """A caption, a list item, a heading: chosen on purpose, so left alone."""
    out = generate(
        tmp_path,
        template(blockLines=[("opening line", None), ("own line", "Own")]),
    )

    assert stylesOf(out, "opening line") == ["Marker"]
    assert stylesOf(out, "own line") == ["Own"]


def test_a_marker_in_the_default_style_has_nothing_to_give(tmp_path):
    out = generate(tmp_path, template(markerStyle=None))

    assert stylesOf(out, "opening line") == ["Normal"]


def test_only_the_style_is_taken_not_the_runs(tmp_path):
    """The characters keep their own formatting: a bold run stays bold, and
    no run is given the marker's colour directly -- it comes from the style,
    so a run that sets its own colour still wins."""
    document = template()
    bold = next(p for p in document.paragraphs if p.text == "opening line")
    bold.runs[0].bold = True
    out = generate(tmp_path, document)

    paragraph = next(p for p in out.paragraphs if p.text == "opening line")
    assert paragraph.style.name == "Marker"
    assert paragraph.runs[0].bold is True
    assert all(run.font.color.rgb is None for run in paragraph.runs)


def test_with_takeindent_the_indent_is_not_counted_twice(tmp_path):
    """The style goes first, so takeindent measures the block in the
    marker's style already and finds nothing left to shift: the block sits
    at the marker's 2 cm through the style, not at 4 cm."""
    from Scriptum._docx.template import effectiveLeftIndent

    out = generate(tmp_path, template(flags="takestyle takeindent"))

    for text in ("opening line", "closing line"):
        paragraph = next(p for p in out.paragraphs if p.text == text)
        assert paragraph.style.name == "Marker"
        assert round(effectiveLeftIndent(paragraph).cm, 2) == 2.0


def test_the_blocks_emptied_opening_paragraph_keeps_its_style(tmp_path):
    """The paragraph that carried ``<text:block>`` is left empty once the tag
    is spent; in a heading style it would be an empty TOC entry. Every
    paragraph of the block that shows something takes the style."""
    out = generate(tmp_path, template(), times=2)

    assert stylesOf(out, "opening line") == ["Marker", "Marker"]
    shown = [p.text.strip() for p in out.paragraphs]
    first = shown.index("opening line")
    assert shown[first - 1] == "", shown
    assert out.paragraphs[first - 1].style.name == "Normal"


def test_a_table_keeps_its_cells_and_its_caption_takes_the_style(tmp_path):
    """The caption is a paragraph of the block like any other; the cells
    belong to the table style."""
    import Scriptum

    document = docx.Document()
    marker = document.styles.add_style("Marker", WD_STYLE_TYPE.PARAGRAPH)
    marker.paragraph_format.left_indent = Cm(2.0)
    document.add_paragraph("<section:main>MAIN")
    document.add_paragraph("<marker:content takestyle/>").style = marker
    document.add_section()
    document.paragraphs[-1].text = "</section:main>"
    document.add_paragraph("<section:template>")
    document.add_paragraph("<table:narrow>")
    document.add_table(rows=2, cols=2)
    document.add_paragraph("Table: <description/>")
    document.add_paragraph("</table:narrow>")
    document.add_paragraph("</section:template>")
    document.save(tmp_path / "built.docx")

    (tmp_path / "rows.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (tmp_path / "case.yaml").write_text(
        HEADER + "  - section:main:\n"
        "      - marker:content:\n"
        "          - table:narrow: {file: rows.csv, description: a caption}\n",
        encoding="utf-8",
    )

    os.chdir(tmp_path)
    rdf = Scriptum.ReportDataFile("case.yaml")
    assert not rdf.errors, rdf.errors
    managed = Scriptum.ManagedDocx("built.docx", rdf)
    managed.typesetting(rdf)
    managed.save("out.docx")
    out = docx.Document(tmp_path / "out.docx")

    assert stylesOf(out, "Table: a caption") == ["Marker"]
    assert len(out.tables) == 1
    cells = [p for row in out.tables[0].rows for c in row.cells for p in c.paragraphs]
    assert cells and all(p.style.name != "Marker" for p in cells)
