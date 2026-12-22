"""``TableAttrs``: the role table a PowerPoint table template is read into.

``TableTemplate.copyAndFill`` does not clone the template's table, it builds a
new one of the data's size and re-applies what ``TableAttrs`` read off the
template.  What it reads is a *role table*: four row roles (header, odd, even,
total) times four column roles (first, odd, even, last), each holding the
sample cell that plays it, and ``setAttrs`` then asks the role table for every
cell of the new table.

Two things were wrong with filling it.  It was built in two branches, one for
``rows < 3 and cols < 3`` and one for ``rows >= 3 and cols >= 3``, so every
template between them -- 2xN, Nx2, 1xN -- fell through both and left the role
table empty, and ``setAttrs`` died on ``KeyError: 'header_row'``.  A header
plus one sample row is the most ordinary table template there is.  And the six
Table Style Options the template was drawn with were read and never written,
so the new table kept python-pptx's defaults: a template with *Header Row*
unticked still got a styled header.

The roles are pinned here through the cell margins, which ``CellAttrs`` copies
whatever the template's style: each sample cell carries its own row and column
in its margins, so the new table can be asked which sample served it.
"""

import pytest

pytest.importorskip("pptx")  # Scriptum._pptx needs the library
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches

from Scriptum._pptx.attrs import ShapeAttrs

#: one EMU step per row/column index, so a margin names its sample
STEP = 1000

FLAGS = (
    "first_row",
    "last_row",
    "first_col",
    "last_col",
    "horz_banding",
    "vert_banding",
)


@pytest.fixture
def slide():
    deck = Presentation()
    return deck.slides.add_slide(deck.slide_layouts[6])


def sample_table(slide, rows, cols, **flags):
    """A template table whose every cell says where it sits, in its margins."""
    shape = slide.shapes.add_table(rows, cols, 0, 0, Inches(4), Inches(2))
    table = shape.table
    for i in range(rows):
        for j in range(cols):
            cell = table.cell(i, j)
            cell.text = f"r{i}c{j}"  # a font to read, as a template has
            cell.margin_left = Emu(STEP * (i + 1))
            cell.margin_top = Emu(STEP * (j + 1))
    for name, value in flags.items():
        setattr(table, name, value)
    return shape


def new_table(slide, rows=5, cols=5):
    return slide.shapes.add_table(rows, cols, 0, 0, Inches(4), Inches(2)).table


def served_by(table):
    """(row, column) of the template sample each cell of *table* was given."""
    return [
        [
            (cell.margin_left // STEP - 1, cell.margin_top // STEP - 1)
            for cell in row.cells
        ]
        for row in table.rows
    ]


@pytest.mark.parametrize(
    "rows, cols",
    [
        (1, 1),
        (1, 5),
        (2, 1),
        (2, 2),
        (2, 4),
        (4, 2),
        (3, 3),
        (3, 5),
        (4, 4),
        (5, 5),
        (6, 6),
    ],
)
def test_a_template_of_any_size_has_a_role_table(rows, cols, slide):
    """No size falls between the branches any more, and none invents a cell."""
    template = sample_table(slide, rows, cols)
    filled = new_table(slide)

    ShapeAttrs(template).setTableAttrs(filled)

    for served in served_by(filled):
        for i, j in served:
            assert 0 <= i < rows and 0 <= j < cols, (
                f"{rows}x{cols} template served a cell from {(i, j)}"
            )


def test_a_header_and_one_sample_row_serve_every_row(slide):
    """2x4, the most common template, with all four role options ticked.

    Row 0 is the header; row 1 is every body row, the even role falling back
    on the odd one. There is no fourth row, so there is no distinct total row
    to copy and the last row stays a body row -- which is what ``setAttrs``
    does when the total role is empty. Column 0 is first, column 3 last, and
    columns 1 and 2 alternate in between.
    """
    template = sample_table(
        slide, 2, 4, first_row=True, last_row=True, first_col=True, last_col=True
    )
    filled = new_table(slide)

    ShapeAttrs(template).setTableAttrs(filled)

    header = [(0, 0), (0, 1), (0, 2), (0, 1), (0, 3)]
    body = [(1, 0), (1, 1), (1, 2), (1, 1), (1, 3)]
    assert served_by(filled) == [header, body, body, body, body]


def test_a_full_sample_keeps_its_total_row_and_last_column(slide):
    """4x4: every role has a sample of its own, the total row included."""
    template = sample_table(
        slide, 4, 4, first_row=True, last_row=True, first_col=True, last_col=True
    )
    filled = new_table(slide)

    ShapeAttrs(template).setTableAttrs(filled)

    served = served_by(filled)
    assert [
        cell[0]
        for cell in (
            served[0][0],
            served[1][0],
            served[2][0],
            served[3][0],
            served[4][0],
        )
    ] == [0, 1, 2, 1, 3], "header, odd, even, odd, total"
    assert served[0] == [(0, 0), (0, 1), (0, 2), (0, 1), (0, 3)]
    assert served[4] == [(3, 0), (3, 1), (3, 2), (3, 1), (3, 3)]


def test_the_six_table_style_options_reach_the_new_table(slide):
    """What the author ticked in *Table Design*, not python-pptx's defaults."""
    template = sample_table(
        slide,
        3,
        3,
        first_row=False,
        horz_banding=False,
        vert_banding=True,
        first_col=True,
        last_col=True,
        last_row=True,
    )
    filled = new_table(slide)

    assert [getattr(filled, name) for name in FLAGS] == [
        True,
        False,
        False,
        False,
        True,
        False,
    ], "python-pptx starts here"

    ShapeAttrs(template).setTableAttrs(filled)

    assert [getattr(filled, name) for name in FLAGS] == [
        getattr(template.table, name) for name in FLAGS
    ]
    assert [getattr(filled, name) for name in FLAGS] == [
        False,
        True,
        True,
        True,
        False,
        True,
    ]


def test_reading_a_font_colour_does_not_write_one(slide):
    """``ShapeAttrs`` reads the *template*, so it must not change it.

    ``font.color`` is a mutating read: python-pptx answers it with
    ``fill.solid()`` first, which puts an empty ``<a:solidFill/>`` into the
    run's ``a:rPr`` where there was no fill at all. That is invalid -- a
    solid fill has to say which colour -- and PowerPoint answers a table
    whose cells carry one by dropping the table from the file it rewrites,
    with no repair dialog and no message. It stayed invisible while the
    template's own cells were never copied anywhere; role-cell cloning
    copies them into the result, which is how it surfaced.
    """
    shape = slide.shapes.add_textbox(0, 0, Inches(2), Inches(1))
    shape.text_frame.paragraphs[0].add_run().text = "no colour of its own"
    run = shape.text_frame.paragraphs[0].runs[0]

    ShapeAttrs(shape)

    properties = run._r.find(qn("a:rPr"))
    fill = None if properties is None else properties.find(qn("a:solidFill"))
    assert fill is None, "reading the colour wrote an empty solidFill"


# ------------------------------------------------------ setCellBorder widths


@pytest.mark.parametrize("zero", [0, "0"])
def test_a_zero_border_width_draws_no_border_on_that_side(slide, zero):
    """``setCellBorder`` skips a side whose width is zero.

    It compared the width with ``0`` *after* turning it into a string, so the
    test never held and every side got a line, zero wide or not.
    """
    from Scriptum._pptx.tables import setCellBorder

    cell = slide.shapes.add_table(1, 1, 0, 0, Inches(1), Inches(1)).table.cell(0, 0)
    setCellBorder(cell, border_color="FF0000", border_width=(zero, 12700, zero, 12700))

    tcPr = cell._tc.tcPr
    assert tcPr.find(qn("a:lnL")) is None
    assert tcPr.find(qn("a:lnB")) is None
    assert tcPr.find(qn("a:lnR")).get("w") == "12700"
    assert tcPr.find(qn("a:lnT")).get("w") == "12700"
