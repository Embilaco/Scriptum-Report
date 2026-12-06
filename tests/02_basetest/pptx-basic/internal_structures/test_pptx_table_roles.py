"""A PowerPoint table is a copy of the sample the template drew.

A table template is not filled where it stands: ``TableTemplate`` adds a
*new* table of the data's size to the slide, so nothing of the template was
in the result but the handful of attributes ``_pptx/attrs.py`` read off it
and wrote back -- and it wrote the fonts to the paragraph default
(``a:pPr/a:defRPr``), which the run's own look then overrode, skipped every
cell fill of a table carrying a style id, and left borders, merges and
vertical alignment alone. ``add_table`` split the box into even columns on
top of that, so a template whose first column is twice the others lost it,
and a template without a style id got python-pptx's *Medium Style 2 - Accent
1* underneath.

Every cell of the new table is now the ``a:tc`` of the sample where its row
role and its column role meet, and ``a:tblPr`` comes over whole. A table
filled where it stands keeps its own cells and only grows by role, as Word
does. The roles are ``element/table_roles.py``, the copying
``_pptx/tables/roles.py``.

The looks are read out of the XML here, never through python-pptx's own
properties: ``font.color`` is a mutating read (it calls ``fill.solid()``
first), and that is exactly the bug this file also pins -- an empty
``<a:solidFill/>`` is invalid, and PowerPoint answers a table carrying one
by dropping it from the file without a word.
"""

import pytest

pytest.importorskip('pptx')
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Emu, Inches, Pt

from Scriptum._pptx.tables.element import PptTableElement

#: the four row looks of the probe deck: header, odd, even, total
ROWS = [('1F4E79', 'FFFFFF', True, 'ctr', 11, 'Header'),
        ('DDEBF7', '000000', False, 'r', 9, 'odd'),
        ('FFFFFF', '000000', False, 'r', 9, 'even'),
        ('BDD7EE', '1F4E79', True, 'r', 10, 'Total')]

ALIGN = {'ctr': PP_ALIGN.CENTER, 'r': PP_ALIGN.RIGHT, 'l': PP_ALIGN.LEFT}

LOOK = ('header', 'odd', 'even', 'total')


class Source:
    """what a table value hands to fillTable (see element/protocols.py)"""

    def __init__(self, data):
        self.exists = True
        self.content = self
        self.data = data
        self.rows = len(data)
        self.cols = max(len(row) for row in data)


def table_data(rows, cols):
    return [[f'h{j}' for j in range(cols)]] + \
           [[f'r{i}c{j}' for j in range(cols)] for i in range(1, rows)]


@pytest.fixture
def slide():
    deck = Presentation()
    return deck.slides.add_slide(deck.slide_layouts[6])


def sample_table(slide, rows, cols, styled=False, **flags):
    """a template table: one of the four looks per row, no style of its own"""
    shape = slide.shapes.add_table(rows, cols, 0, 0, Inches(4.5), Inches(1.6))
    table = shape.table
    if not styled:
        properties = table._tbl.find(qn('a:tblPr'))
        for name in ('a:tableStyleId',):
            found = properties.find(qn(name))
            if found is not None:
                properties.remove(found)
    for name, value in flags.items():
        setattr(table, name, value)
    for i in range(rows):
        fill, colour, bold, align, size, label = ROWS[i % len(ROWS)]
        for j in range(cols):
            cell = table.cell(i, j)
            cell.text = f'{label}{j}'
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor.from_string(fill)
            paragraph = cell.text_frame.paragraphs[0]
            paragraph.alignment = ALIGN[align]
            font = paragraph.runs[0].font
            font.bold = bold or j == 0
            font.size = Pt(size)
            font.color.rgb = RGBColor.from_string(colour)
    return table


def new_table(slide, rows, cols, width=Inches(4.5)):
    return slide.shapes.add_table(rows, cols, 0, Inches(2), width,
                                  Inches(1.6)).table


def looks(cell):
    """(fill, colour, bold, size, alignment) as the XML itself says them

    The colour and the size of the *run* that holds the words, which is
    where PowerPoint reads them, not of the paragraph default.
    """
    tc = cell._tc
    fill = tc.find(f'{qn("a:tcPr")}/{qn("a:solidFill")}/{qn("a:srgbClr")}')
    paragraph = tc.find(f'{qn("a:txBody")}/{qn("a:p")}')
    pPr = paragraph.find(qn('a:pPr'))
    run = paragraph.find(qn('a:r'))
    rPr = None if run is None else run.find(qn('a:rPr'))
    colour = None if rPr is None else rPr.find(
        f'{qn("a:solidFill")}/{qn("a:srgbClr")}')
    return (None if fill is None else fill.get('val'),
            None if colour is None else colour.get('val'),
            None if rPr is None else rPr.get('b'),
            None if rPr is None else rPr.get('sz'),
            None if pPr is None else pPr.get('algn'))


def look_of(index, column=0):
    """what a cell of the row playing *index* must look like"""
    fill, colour, bold, align, size, _ = ROWS[index]
    return (fill, colour, '1' if (bold or column == 0) else '0',
            str(size * 100), align)


def row_looks(table):
    """which of the four looks each row wears, read off its second cell"""
    found = []
    for row in table.rows:
        wearing = [name for index, name in enumerate(LOOK)
                   if looks(row.cells[1]) == look_of(index, column=1)]
        found.append(wearing[0] if wearing else looks(row.cells[1]))
    return found


def widths(table):
    return [column.width for column in table.columns]


# ------------------------------------------- the template route: a new table

def test_a_table_built_beside_its_template_is_a_copy_of_it(slide):
    """Six data rows against the four-row sample, Total Row ticked."""
    sample = sample_table(slide, 4, 3, first_row=True, last_row=True,
                          horz_banding=True)
    filled = new_table(slide, 6, 3)

    PptTableElement(filled._graphic_frame, [], sample=sample).fillTable(
        Source(table_data(6, 3)))

    assert row_looks(filled) == ['header', 'odd', 'even', 'odd', 'even',
                                 'total']
    assert [cell.text for cell in filled.rows[0].cells] == ['h0', 'h1', 'h2']


def test_the_first_column_keeps_its_own_look(slide):
    sample = sample_table(slide, 2, 3, first_row=True, first_col=True)
    filled = new_table(slide, 4, 3)

    PptTableElement(filled._graphic_frame, [], sample=sample).fillTable(
        Source(table_data(4, 3)))

    for i in range(1, 4):
        assert looks(filled.cell(i, 0)) == look_of(1, column=0), f'row {i}'
        assert looks(filled.cell(i, 1)) == look_of(1, column=1), f'row {i}'


def test_the_table_is_exactly_the_size_of_the_data(slide):
    """Nothing of its own to keep means no surplus cells to keep either."""
    sample = sample_table(slide, 4, 3)
    filled = new_table(slide, 2, 2)

    PptTableElement(filled._graphic_frame, [], sample=sample).fillTable(
        Source(table_data(2, 2)))

    assert (len(filled.rows), len(filled.columns)) == (2, 2)


def test_the_style_id_and_the_six_options_come_from_the_sample(slide):
    """a:tblPr whole: a template without a style id gets none of ours."""
    sample = sample_table(slide, 2, 3, first_row=False, last_row=True,
                          first_col=True, last_col=True, horz_banding=False,
                          vert_banding=True)
    filled = new_table(slide, 3, 3)

    assert filled._tbl.find(f'{qn("a:tblPr")}/{qn("a:tableStyleId")}') \
        is not None, 'python-pptx starts with a style of its own'

    PptTableElement(filled._graphic_frame, [], sample=sample).fillTable(
        Source(table_data(3, 3)))

    assert filled._tbl.find(f'{qn("a:tblPr")}/{qn("a:tableStyleId")}') is None
    assert [filled.first_row, filled.last_row, filled.first_col,
            filled.last_col, filled.horz_banding, filled.vert_banding] \
        == [False, True, True, True, False, True]


def test_a_style_based_template_keeps_its_style(slide):
    sample = sample_table(slide, 2, 2, styled=True)
    wanted = sample._tbl.find(f'{qn("a:tblPr")}/{qn("a:tableStyleId")}').text
    filled = new_table(slide, 3, 2)

    PptTableElement(filled._graphic_frame, [], sample=sample).fillTable(
        Source(table_data(3, 2)))

    found = filled._tbl.find(f'{qn("a:tblPr")}/{qn("a:tableStyleId")}')
    assert found is not None and found.text == wanted


def test_the_column_proportions_are_the_samples(slide):
    """``add_table`` splits the box evenly; the sample says otherwise."""
    sample = sample_table(slide, 2, 3)
    sample.columns[0].width = Inches(2.5)
    sample.columns[1].width = Inches(1.0)
    sample.columns[2].width = Inches(1.0)
    filled = new_table(slide, 4, 3, width=Inches(9))

    assert len(set(widths(filled))) == 1, 'even columns to start with'

    PptTableElement(filled._graphic_frame, [], sample=sample).fillTable(
        Source(table_data(4, 3)))

    found = widths(filled)
    assert sum(found) == pytest.approx(Inches(9), rel=0.01), 'the box is kept'
    assert found[0] / found[1] == pytest.approx(2.5, rel=0.01)
    assert found[1] == found[2]


def test_the_row_heights_come_from_the_sample(slide):
    sample = sample_table(slide, 2, 2)
    sample.rows[0].height = Emu(900000)
    sample.rows[1].height = Emu(300000)
    filled = new_table(slide, 4, 2)

    PptTableElement(filled._graphic_frame, [], sample=sample).fillTable(
        Source(table_data(4, 2)))

    assert [row.height for row in filled.rows] == [900000, 300000,
                                                   300000, 300000]


def test_an_empty_sample_cell_keeps_the_look_of_its_words(slide):
    """An empty cell carries it in a:endParaRPr, there being no run."""
    sample = sample_table(slide, 2, 2)
    paragraph = sample.cell(1, 1)._tc.find(
        f'{qn("a:txBody")}/{qn("a:p")}')
    for run in paragraph.findall(qn('a:r')):
        paragraph.remove(run)
    paragraph.append(parse_xml(
        f'<a:endParaRPr {nsdecls("a")} sz="900" b="1"/>'))
    filled = new_table(slide, 3, 2)

    PptTableElement(filled._graphic_frame, [], sample=sample).fillTable(
        Source(table_data(3, 2)))

    for i in (1, 2):
        _, _, bold, size, _ = looks(filled.cell(i, 1))
        assert (bold, size) == ('1', '900'), f'row {i} lost the empty look'
        assert filled.cell(i, 1).text == f'r{i}c1'


def test_an_empty_solid_fill_is_not_carried_out_of_the_template(slide):
    """PowerPoint drops a table whose cells hold one -- silently."""
    sample = sample_table(slide, 2, 2)
    rPr = sample.cell(1, 1)._tc.find(
        f'{qn("a:txBody")}/{qn("a:p")}/{qn("a:r")}/{qn("a:rPr")}')
    for fill in rPr.findall(qn('a:solidFill')):
        rPr.remove(fill)
    rPr.append(parse_xml(f'<a:solidFill {nsdecls("a")}/>'))
    filled = new_table(slide, 3, 2)

    PptTableElement(filled._graphic_frame, [], sample=sample).fillTable(
        Source(table_data(3, 2)))

    for fill in filled._tbl.iter(qn('a:solidFill')):
        assert len(fill), 'an empty solidFill reached the deck'


def test_a_cloned_cell_drops_the_merge(slide):
    """A merge cannot survive being reshaped into another row."""
    sample = sample_table(slide, 2, 3)
    sample.cell(1, 0)._tc.set('gridSpan', '2')
    sample.cell(1, 1)._tc.set('hMerge', '1')
    filled = new_table(slide, 4, 3)

    PptTableElement(filled._graphic_frame, [], sample=sample).fillTable(
        Source(table_data(4, 3)))

    for row in filled.rows:
        for cell in row.cells:
            assert not {'gridSpan', 'hMerge', 'rowSpan', 'vMerge'} \
                & set(cell._tc.attrib), cell._tc.attrib


# --------------------------------------- the other route: filled in place

def test_a_table_filled_where_it_stands_keeps_its_own_cells(slide):
    """A table shape on a slide is its own sample, as in Word."""
    table = sample_table(slide, 2, 3, first_row=True, horz_banding=True)

    PptTableElement(table._graphic_frame, []).fillTable(
        Source(table_data(5, 3)))

    assert (len(table.rows), len(table.columns)) == (5, 3)
    assert row_looks(table) == ['header', 'odd', 'odd', 'odd', 'odd']
    assert [cell.text for cell in table.rows[4].cells] == ['r4c0', 'r4c1',
                                                           'r4c2']


def test_in_place_the_template_rows_stand_and_are_emptied(slide):
    """The 2026-12-05 rule, PowerPoint's in-place route included."""
    table = sample_table(slide, 4, 3)

    PptTableElement(table._graphic_frame, []).fillTable(
        Source(table_data(2, 3)))

    assert len(table.rows) == 4
    assert row_looks(table) == ['header', 'odd', 'even', 'total']
    assert [cell.text for cell in table.rows[3].cells] == ['', '', '']


def test_the_words_land_in_the_run_that_carries_the_look(slide):
    """What ``cell.text = ...`` used to flatten, in either library."""
    table = sample_table(slide, 2, 2)

    PptTableElement(table._graphic_frame, []).fillTable(
        Source(table_data(2, 2)))

    assert looks(table.cell(0, 1)) == look_of(0, column=1)
    assert looks(table.cell(1, 1)) == look_of(1, column=1)
    assert table.cell(1, 1).text == 'r1c1'
