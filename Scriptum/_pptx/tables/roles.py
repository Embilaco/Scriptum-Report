#!/usr/bin/env python3
# coding: utf-8
#
# part of:
#   S C R I P T U M
#
"""Role-cell cloning for PowerPoint tables: ``a:tr`` and ``a:tc`` copies.

A PowerPoint table template is not filled where it stands: ``TableTemplate``
builds a *new* table of the data's size beside it, so there was nothing of
the template in the result but the handful of attributes ``_pptx/attrs.py``
read off it and wrote back -- and it wrote the fonts to the paragraph
default (``a:pPr/a:defRPr``) rather than to the run that holds the text, so
PowerPoint showed the run's own look instead; it skipped every cell fill of
a table with a style id, borders, merges and vertical alignment; and
``add_table`` split the box into even columns, so the template's proportions
and python-pptx's default *Medium Style 2 - Accent 1* came out instead of
what the author drew.

The new table is now a copy of the sample: ``a:tblPr`` whole (the style id
and the six Table Style Options with it), the column widths scaled to the
box the template asked for, the row heights of the sample rows, and every
cell the ``a:tc`` of the sample where its row role and its column role meet.
A table filled where it stands -- a table shape on a slide -- keeps its own
cells instead and only grows by role, exactly as the Word side does.

The roles themselves are ``Scriptum.element.table_roles``, shared with Word.
"""

from copy import deepcopy
from typing import Any, List, Optional, cast

from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn

from ...element.table_roles import StyleOptions, widthRoles

#: a cloned cell cannot keep a merge: the row it joins has the grid's cells
MERGES = ("gridSpan", "rowSpan", "hMerge", "vMerge")


def styleOptions(table: Any) -> StyleOptions:
    """the six Table Style Options of a PowerPoint table

    python-pptx reads them off ``a:tblPr`` itself -- they are the boxes of
    PowerPoint's *Table Style Options* panel, and what the template was
    drawn with.
    """
    return StyleOptions(
        header=table.first_row,
        total=table.last_row,
        bandedRows=table.horz_banding,
        firstCol=table.first_col,
        lastCol=table.last_col,
        bandedCols=table.vert_banding,
    )


def gridWidths(tbl: Any) -> List[Optional[int]]:
    """the ``a:tblGrid`` column widths, as far as they can be read"""
    grid = tbl.find(qn("a:tblGrid"))
    if grid is None:
        return []
    found = []
    for column in grid.findall(qn("a:gridCol")):
        try:
            found.append(int(column.get("w")))
        except (TypeError, ValueError):
            found.append(None)
    return found


def setGrid(tbl: Any, widths: List[Optional[int]]) -> None:
    """write *widths* back as that many ``a:gridCol``

    Untouched where it would say what it already says: a ``a:gridCol`` also
    carries the column id PowerPoint gave it, and there is no reason to take
    that away from a table whose columns are all the template's own.
    """
    grid = tbl.find(qn("a:tblGrid"))
    if grid is None or None in widths or widths == gridWidths(tbl):
        return
    for column in grid.findall(qn("a:gridCol")):
        grid.remove(column)
    for width in cast(List[int], widths):  # no None: checked above
        grid.append(parse_xml(f'<a:gridCol {nsdecls("a")} w="{int(width)}"/>'))


def putCells(row: Any, cells: List[Any]) -> None:
    """give a row these cells, and nothing of the cells it had

    ``a:tr`` is ``a:tc``* and *then* ``a:extLst``, and a cell appended behind
    that extension list makes PowerPoint drop the whole table -- no repair
    dialog, no message, the table is simply not in the file it rewrites.
    The template's rows carry one, an ``a16:rowId``, so this is the order the
    cells go in by.
    """
    for cell in row.findall(qn("a:tc")):
        row.remove(cell)
    tail = row.find(qn("a:extLst"))
    for cell in cells:
        if tail is None:
            row.append(cell)
        else:
            tail.addprevious(cell)


def columnWidths(tbl: Any, sample: Any, colRoles: List[int]) -> List[Optional[int]]:
    """the sample's proportions, scaled to the width the table has now

    ``add_table`` splits its box into even columns, which is how a template
    whose first column is twice the others lost that. The sample says the
    proportions, the box says the total.
    """
    theirs = gridWidths(sample)
    mine = gridWidths(tbl)
    if not theirs or None in theirs:
        return mine
    known = cast(List[int], theirs)  # no None: checked just above
    total = sum(w for w in mine if w) or sum(known)
    wanted = [known[role] for role in widthRoles(len(known), colRoles, len(colRoles))]
    if not sum(wanted):
        return mine
    factor = total / sum(wanted)
    return [int(width * factor) for width in wanted]


def prepareRun(tc: Any) -> None:
    """give an empty cell the run its look is waiting in

    An empty cell in PowerPoint carries the look of its words in
    ``a:endParaRPr``, the end-of-paragraph properties, because there is no
    run to carry it. A cell cloned from such a sample would be given a bare
    run by the fill and lose it, so the run is made here, out of what the
    paragraph already says about it.
    """
    for paragraph in tc.iter(qn("a:p")):
        if paragraph.find(qn("a:r")) is not None:
            return
        end = paragraph.find(qn("a:endParaRPr"))
        run = parse_xml(f"<a:r {nsdecls('a')}><a:t></a:t></a:r>")
        if end is not None:
            properties = deepcopy(end)
            properties.tag = qn("a:rPr")
            run.insert(0, properties)
            end.addprevious(run)
        else:
            paragraph.append(run)
        return


def dropEmptyFills(tc: Any) -> None:
    """throw away an `<a:solidFill/>` that carries no colour

    It is invalid -- a solid fill has to say which colour -- and PowerPoint
    answers one by dropping the whole table, without a word. A template can
    hold one all the same: anything that reads a font colour through
    python-pptx writes one first (see `_pptx/attrs.colorOf`), and a cell is
    copied here, not merely looked at.
    """
    for fill in list(tc.iter(qn("a:solidFill"))):
        if len(fill) == 0:
            fill.getparent().remove(fill)


def cloneCell(tc: Any) -> Any:
    """a copy of a sample cell, ready to stand in a row of its own"""
    copied = deepcopy(tc)
    for name in MERGES:
        copied.attrib.pop(name, None)
    dropEmptyFills(copied)
    prepareRun(copied)
    return copied


def sizeByRole(
    table: Any, size, rowRoles: List[int], colRoles: List[int], sample: Any = None
) -> None:
    """make the table *size* (rows, columns), every new place by role

    With a *sample* -- the template's own ``a:tbl``, which this table was
    built beside rather than from -- nothing is the table's own and every
    cell is a copy. Without one the table is the sample: the places it
    already holds keep themselves and only what is added is copied.
    """
    rows, cols = size
    tbl = table._tbl
    fromSample = sample is not None
    source = sample if fromSample else deepcopy(tbl)

    properties = source.find(qn("a:tblPr"))
    if fromSample and properties is not None:
        # the style id and the six options, instead of python-pptx's default
        mine = tbl.find(qn("a:tblPr"))
        if mine is None:
            tbl.insert(0, deepcopy(properties))
        else:
            tbl.replace(mine, deepcopy(properties))

    sampleRows = source.findall(qn("a:tr"))
    sampleCells = [row.findall(qn("a:tc")) for row in sampleRows]
    if not sampleRows:
        return

    widths = columnWidths(tbl, source, colRoles)
    live = tbl.findall(qn("a:tr"))

    standing = []
    for i in range(rows):
        role = rowRoles[i]
        itsOwn = not fromSample and role == i and i < len(live)
        if itsOwn:
            row = live[i]
        else:
            row = deepcopy(sampleRows[role])
            # the row id in a:extLst names *that* row of the template; a
            # copy of it is a row of its own, and PowerPoint gives it one
            for extension in row.findall(qn("a:extLst")):
                row.remove(extension)
            height = sampleRows[role].get("h")
            if height is not None:
                row.set("h", height)
        there = row.findall(qn("a:tc"))
        pattern = sampleCells[role]
        cells = []
        for j in range(cols):
            column = colRoles[j]
            if itsOwn and column == j and j < len(there):
                cells.append(there[j])  # its own cell, kept whole
            else:
                cells.append(cloneCell(pattern[min(column, len(pattern) - 1)]))
        putCells(row, cells)
        standing.append(row)

    for row in live:
        tbl.remove(row)
    for row in standing:
        tbl.append(row)
    setGrid(tbl, widths)
