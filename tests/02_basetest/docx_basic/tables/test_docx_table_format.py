"""A filled Word table looks like the template that holds it.

python-docx throws a cell's formatting away twice over. ``_Cell.text`` is
``tc.clear_content()`` plus a bare ``w:p/w:r``, so the sample cell's
paragraph properties (alignment, style, spacing) and run properties (bold,
size, colour, font) go with the sample words; and ``add_row()`` makes a bare
``w:tc`` with nothing but a width, so every row a CSV adds past the template
arrives unformatted. Only the table *style* survived, which is why the
shipped fixtures -- all style-based -- never showed any of it, while a
template with a shaded header and white bold text shipped with black text on
white (``tests/xx_prototypes/tp_docx-1.png``).

Both halves are fixed the same way: the words go into the runs that are
already there, and a row or column the template does not hold is a copy of
the one that plays its part. Which row plays which part is what the author
ticked in *Table Design* -- Word keeps it in ``w:tblLook``, in the modern
attributes and in the old ``04A0`` bitmask alike -- see
``Scriptum/element/table_roles.py``.
"""

import sys
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Pt, RGBColor

THIS_DIR = Path(__file__).resolve().parent
CASE_ROOT = THIS_DIR.parent
if str(CASE_ROOT) not in sys.path:
    sys.path.append(str(CASE_ROOT))

from _setup_docx_basic import *  # noqa: F401,F403

from Scriptum._docx.tables import DocTableElement

#: the four row looks of the probe deck: header, odd, even, total
ROWS = [
    ("1F4E79", "FFFFFF", True, "CENTER", 11, "Header"),
    ("DDEBF7", "000000", False, "RIGHT", 9, "odd"),
    ("FFFFFF", "000000", False, "RIGHT", 9, "even"),
    ("BDD7EE", "1F4E79", True, "RIGHT", 10, "Total"),
]

LOOK = ("header", "odd", "even", "total")


class Source:
    """what a table value hands to fillTable (see element/protocols.py)"""

    def __init__(self, data):
        self.exists = True
        self.content = self
        self.data = data
        self.rows = len(data)
        self.cols = max(len(row) for row in data)


def table_data(rows, cols, head="h"):
    return [[f"{head}{j}" for j in range(cols)]] + [
        [f"r{i}c{j}" for j in range(cols)] for i in range(1, rows)
    ]


def sample(rows, cols, bold_first_col=True, **look):
    """a template table whose every row carries one of the four looks"""
    document = docx.Document()
    table = document.add_table(rows=rows, cols=cols)
    table.style = document.styles["Table Grid"]
    for i in range(rows):
        fill, colour, bold, align, size, label = ROWS[i % len(ROWS)]
        for j in range(cols):
            cell = table.cell(i, j)
            cell._tc.get_or_add_tcPr().append(
                parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:fill="{fill}"/>')
            )
            paragraph = cell.paragraphs[0]
            paragraph.alignment = getattr(WD_ALIGN_PARAGRAPH, align)
            run = paragraph.add_run(f"{label}{j}")
            run.bold = bold or (bold_first_col and j == 0)
            run.font.size = Pt(size)
            run.font.color.rgb = RGBColor.from_string(colour)
    if look:
        tblLook(table, **look)
    return table


def tblLook(table, bitmask=None, **flags):
    """write the Table Style Options the way Word does, or used to"""
    old = table._tbl.tblPr.find(qn("w:tblLook"))
    if old is not None:
        table._tbl.tblPr.remove(old)
    element = parse_xml(f"<w:tblLook {nsdecls('w')}/>")
    if bitmask is not None:
        element.set(qn("w:val"), bitmask)
    for name, value in flags.items():
        element.set(qn(f"w:{name}"), "1" if value else "0")
    table._tbl.tblPr.append(element)


def looks(cell):
    """(fill, colour, bold, alignment, size) of a cell, as Word reads it"""
    shd = cell._tc.find(f"{qn('w:tcPr')}/{qn('w:shd')}")
    paragraph = cell.paragraphs[0]
    run = paragraph.runs[0] if paragraph.runs else None
    return (
        None if shd is None else shd.get(qn("w:fill")),
        None if run is None or run.font.color.rgb is None else str(run.font.color.rgb),
        None if run is None else run.bold,
        paragraph.alignment,
        None if run is None or run.font.size is None else run.font.size.pt,
    )


def look_of(index, column=0):
    """what a cell of the row playing *index* must look like"""
    fill, colour, bold, align, size, _ = ROWS[index]
    return (
        fill,
        colour,
        bold or column == 0,
        getattr(WD_ALIGN_PARAGRAPH, align),
        float(size),
    )


def row_looks(table):
    """which of the four looks each row of *table* wears, by its first cell"""
    found = []
    for row in table.rows:
        wearing = [
            name
            for index, name in enumerate(LOOK)
            if looks(row.cells[1]) == look_of(index, column=1)
        ]
        found.append(wearing[0] if wearing else looks(row.cells[1]))
    return found


def test_a_row_the_csv_adds_looks_like_the_body_sample():
    """The 2xN template: five data rows, one body sample to look like."""
    table = sample(2, 3)

    DocTableElement(table).fillTable(Source(table_data(5, 3)))

    assert (len(table.rows), len(table.columns)) == (5, 3)
    assert row_looks(table) == ["header", "odd", "odd", "odd", "odd"]
    assert [cell.text for cell in table.rows[4].cells] == ["r4c0", "r4c1", "r4c2"]


def test_the_words_land_in_the_runs_that_carry_the_look():
    """Even inside the template's own rows, which cell.text used to flatten."""
    table = sample(2, 2)

    DocTableElement(table).fillTable(Source(table_data(2, 2)))

    assert looks(table.cell(0, 1)) == look_of(0, column=1)
    assert looks(table.cell(1, 1)) == look_of(1, column=1)
    assert table.cell(0, 1).text == "h1"


def test_banded_rows_alternate_past_the_sample():
    """Three rows with Banded Rows ticked: odd, even, odd, even, ..."""
    table = sample(3, 3)

    DocTableElement(table).fillTable(Source(table_data(6, 3)))

    assert row_looks(table) == ["header", "odd", "even", "odd", "even", "odd"]


def test_without_banded_rows_every_added_row_is_the_first_body_row():
    table = sample(3, 3, noHBand=True, firstRow=True)

    DocTableElement(table).fillTable(Source(table_data(5, 3)))

    assert row_looks(table) == ["header", "odd", "even", "odd", "odd"], (
        "the template keeps its own rows; what is added is the odd one"
    )


def test_a_ticked_total_row_lands_last():
    table = sample(4, 3, firstRow=True, lastRow=True, noHBand=False)

    DocTableElement(table).fillTable(Source(table_data(6, 3)))

    assert row_looks(table) == ["header", "odd", "even", "odd", "even", "total"]


def test_a_ticked_total_row_shrinks_the_table_to_the_data():
    """A total cannot sit in an empty row below the data."""
    table = sample(4, 3, firstRow=True, lastRow=True)

    DocTableElement(table).fillTable(Source(table_data(3, 3)))

    assert len(table.rows) == 3
    assert row_looks(table) == ["header", "odd", "total"]


def test_without_a_total_row_the_templates_own_rows_stand():
    """Four rows, no Total Row ticked: a layout, not a sample (2026-12-05)."""
    table = sample(4, 3)

    DocTableElement(table).fillTable(Source(table_data(2, 3)))

    assert len(table.rows) == 4, "the rows a template draws are its own"
    assert row_looks(table) == ["header", "odd", "even", "total"]
    assert [cell.text for cell in table.rows[2].cells] == ["", "", ""], (
        "kept, and emptied"
    )


def test_an_added_column_looks_like_the_body_column():
    table = sample(2, 2, bold_first_col=True)

    DocTableElement(table).fillTable(Source(table_data(2, 4)))

    assert len(table.columns) == 4
    for j in (1, 2, 3):
        assert looks(table.cell(1, j)) == look_of(1, column=1), f"column {j}"
    assert looks(table.cell(1, 0)) == look_of(1, column=0), "the first column"


def test_the_old_bitmask_is_read_like_the_attributes():
    """Word 2007 wrote only ``w:val``: 04A0 is header + first column."""
    table = sample(3, 3)
    tblLook(table, bitmask="04A0")

    DocTableElement(table).fillTable(Source(table_data(5, 3)))

    assert row_looks(table) == ["header", "odd", "even", "odd", "even"], (
        "04A0 has noVBand but not noHBand, so the rows band"
    )


def test_a_cloned_row_keeps_the_sample_row_height():
    table = sample(2, 2)
    table.rows[1]._tr.get_or_add_trPr().append(
        parse_xml(f'<w:trHeight {nsdecls("w")} w:val="567"/>')
    )

    DocTableElement(table).fillTable(Source(table_data(4, 2)))

    for i in (1, 2, 3):
        height = table.rows[i]._tr.find(f"{qn('w:trPr')}/{qn('w:trHeight')}")
        assert height is not None and height.get(qn("w:val")) == "567", (
            f"row {i} lost the sample height"
        )


def test_a_style_based_table_is_filled_as_it_was():
    """No direct formatting anywhere: nothing to copy, and nothing added."""
    document = docx.Document()
    table = document.add_table(rows=2, cols=2)
    table.style = document.styles["Table Grid"]
    for i in range(2):
        for j in range(2):
            table.cell(i, j).text = f"sample{i}{j}"

    DocTableElement(table).fillTable(Source(table_data(4, 2)))

    assert [[cell.text for cell in row.cells] for row in table.rows] == [
        ["h0", "h1"],
        ["r1c0", "r1c1"],
        ["r2c0", "r2c1"],
        ["r3c0", "r3c1"],
    ]
    for row in table.rows:
        for cell in row.cells:
            assert cell._tc.find(f"{qn('w:tcPr')}/{qn('w:shd')}") is None, (
                "nothing invented where the template said nothing"
            )
