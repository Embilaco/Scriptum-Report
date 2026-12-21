#!/usr/bin/env python3
# coding: utf-8
#
# part of:
#   S C R I P T U M
#
"""Role-cell cloning for Word tables: ``w:tr`` and ``w:tc`` copies.

``table.add_row()`` makes a bare ``w:tc`` carrying nothing but a width, so
every row a CSV adds past the template used to arrive unformatted -- no
shading, no fonts, no row height -- while the template's own rows kept
theirs. A row the template does not hold is now a copy of the row that plays
its part, and so is a column.

Which row plays which part is the six Table Style Options the author ticked
in *Table Design*, which Word keeps in ``w:tblLook``: once as the attributes
Word 2010 and later write, and once as the ``w:val`` bitmask Word 2007 wrote
alone -- both are read here, the attributes first. The roles themselves are
``Scriptum.element.table_roles``, shared with the PowerPoint side.
"""

from copy import deepcopy
from typing import Any, List, Optional, cast

from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from ...element.table_roles import StyleOptions, widthRoles

#: ``w:tblLook/@w:val``, the bitmask Word 2007 wrote instead of attributes
BITS = {
    "firstRow": 0x0020,
    "lastRow": 0x0040,
    "firstColumn": 0x0080,
    "lastColumn": 0x0100,
    "noHBand": 0x0200,
    "noVBand": 0x0400,
}

#: what a table carries when nothing says otherwise -- Word's own 04A0:
#: a header row, a first column, banded rows, and no banded columns
DEFAULTS = {
    "firstRow": True,
    "lastRow": False,
    "firstColumn": True,
    "lastColumn": False,
    "noHBand": False,
    "noVBand": True,
}

#: a cloned cell cannot keep a merge: the new row has the grid's own cells
MERGES = ("w:gridSpan", "w:vMerge", "w:hMerge")


def said(look: Any, name: str) -> bool:
    """one Table Style Option of a ``w:tblLook``, however it is written"""
    if look is None:
        return DEFAULTS[name]
    written = look.get(qn("w:" + name))
    if written is not None:
        return written not in ("0", "false", "off")
    bitmask = look.get(qn("w:val"))
    if bitmask:
        try:
            return bool(int(bitmask, 16) & BITS[name])
        except ValueError:
            pass
    return DEFAULTS[name]


def styleOptions(table: Any) -> StyleOptions:
    """the six Table Style Options of a Word table"""
    properties = table._tbl.find(qn("w:tblPr"))
    look = None if properties is None else properties.find(qn("w:tblLook"))
    return StyleOptions(
        header=said(look, "firstRow"),
        total=said(look, "lastRow"),
        bandedRows=not said(look, "noHBand"),
        firstCol=said(look, "firstColumn"),
        lastCol=said(look, "lastColumn"),
        bandedCols=not said(look, "noVBand"),
    )


def gridWidths(tbl: Any) -> List[Optional[int]]:
    """the ``w:tblGrid`` column widths, as far as they can be read"""
    grid = tbl.find(qn("w:tblGrid"))
    if grid is None:
        return []
    found = []
    for column in grid.findall(qn("w:gridCol")):
        written = column.get(qn("w:w"))
        try:
            found.append(int(written))
        except (TypeError, ValueError):
            found.append(None)
    return found


def setGrid(tbl: Any, widths: List[Optional[int]]) -> None:
    """write the column widths back, one ``w:gridCol`` each"""
    grid = tbl.find(qn("w:tblGrid"))
    if grid is None or None in widths:
        return
    for column in grid.findall(qn("w:gridCol")):
        grid.remove(column)
    for width in widths:
        column = OxmlElement("w:gridCol")
        column.set(qn("w:w"), str(width))
        grid.append(column)


def keepTotalWidth(
    widths: List[Optional[int]], wanted: List[Optional[int]]
) -> List[Optional[int]]:
    """scale *wanted* so that the table is as wide as it was

    A table that gains a column would otherwise grow past its margin, and
    one that loses columns would leave a gap. Where the template's own
    columns are kept, this is a scale of exactly one.
    """
    if None in widths or None in wanted:
        return wanted
    have = cast(List[int], widths)  # no None: checked just above
    want = cast(List[int], wanted)
    if not sum(want):
        return wanted
    factor = sum(have) / sum(want)
    return [int(width * factor) for width in want]


def setCellWidth(tc: Any, width: Optional[int]) -> None:
    """follow the grid, but only where the cell measures in twentieths

    A cell whose ``w:tcW`` is a percentage or ``auto`` means something else
    by its width, and the grid is what lays the table out in any case.
    """
    if width is None:
        return
    tcW = tc.find(f"{qn('w:tcPr')}/{qn('w:tcW')}")
    if tcW is not None and tcW.get(qn("w:type")) == "dxa":
        tcW.set(qn("w:w"), str(width))


def cloneCell(tc: Any, width: Optional[int]) -> Any:
    """a copy of a sample cell, ready to stand in a row of its own"""
    copied = deepcopy(tc)
    properties = copied.find(qn("w:tcPr"))
    if properties is not None:
        for name in MERGES:
            for merge in properties.findall(qn(name)):
                properties.remove(merge)
    setCellWidth(copied, width)
    return copied


def sizeByRole(table: Any, size, rowRoles: List[int], colRoles: List[int]) -> None:
    """make the table *size*, every place it did not have a copy of its role

    A row the template drew keeps itself, cells and all -- it is its own
    sample, and a template is as often a fixed layout as a format sample.
    What the template does not hold is built from the sample: the row from
    the ``w:tr`` that plays its part (so the row height and *repeat as
    header row* travel with it) and each of its cells from the ``w:tc``
    where its row role and its column role meet.
    """
    rows, cols = size
    tbl = table._tbl
    trs = tbl.findall(qn("w:tr"))
    if not trs:
        return
    own = [tr.findall(qn("w:tc")) for tr in trs]
    sampleRow = [deepcopy(tr) for tr in trs]
    sampleCell = [[deepcopy(tc) for tc in cells] for cells in own]

    widths = gridWidths(tbl)
    wanted = (
        keepTotalWidth(
            widths, [widths[role] for role in widthRoles(len(widths), colRoles, cols)]
        )
        if widths
        else [None] * cols
    )

    standing = []
    for i in range(rows):
        role = rowRoles[i]
        itsOwn = role == i and i < len(trs)
        tr = trs[i] if itsOwn else deepcopy(sampleRow[role])
        there = tr.findall(qn("w:tc"))
        sample = sampleCell[role]
        cells = []
        for j in range(cols):
            column = colRoles[j]
            if itsOwn and column == j and j < len(there):
                cells.append(there[j])  # its own cell, kept whole
            else:
                cells.append(cloneCell(sample[min(column, len(sample) - 1)], wanted[j]))
        for tc in there:
            tr.remove(tc)
        for tc in cells:
            tr.append(tc)
        standing.append(tr)

    for tr in trs:
        tbl.remove(tr)
    for tr in standing:
        tbl.append(tr)
    setGrid(tbl, wanted)
