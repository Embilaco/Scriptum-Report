#!/usr/bin/env python3
# coding: utf-8
#
# part of:
#   S C R I P T U M
#

from typing import Any, Optional

from ..tag.tag import Tag
from .base import Element
from .protocols import TableSource
from .table_roles import StyleOptions, roleTable, tableSize, wordsFor

# generic class that can work on tables 


def cellParagraphs(cell: Any) -> Any:
    """the paragraphs of a table cell, whichever library the cell is from

    python-docx hangs them on the cell, python-pptx behind its text frame,
    and this layer may import neither (Scriptum/AGENTS.md), so it asks the
    object -- the same duck typing that lets resizeTable call add_row for
    both libraries.
    """
    frame = getattr(cell, 'text_frame', None)
    return cell.paragraphs if frame is None else frame.paragraphs


def emptyCell(cell: Any) -> None:
    """take the words out of a cell and leave its formatting standing

    Not `cell.text = ''`: python-docx's setter clears the cell and puts a
    bare w:p/w:r in it, so the template's paragraph properties (alignment,
    style, spacing) and run properties (bold, size, colour) go with the
    words. Emptying the runs in place keeps every one of them, including the
    ones nobody thought to list.
    """
    for paragraph in cellParagraphs(cell):
        for run in paragraph.runs:
            run.text = ''


def writeCell(cell: Any, words: str) -> None:
    """put *words* into a cell and leave its formatting standing

    Not `cell.text = words` either, for the same reason as emptyCell: both
    libraries' setters throw the cell's content away and write a bare
    paragraph with a bare run, so the template's alignment, font, size and
    colour went with the sample words -- the look an author sees in the
    template and does not see in the report.

    The words go into the first run of the first paragraph, which is where
    the look lives, and every other run of the cell is emptied: the cell
    keeps its paragraphs, their properties and their runs, and only the
    words change. A cell with nothing in it gets a run, from whichever
    library it belongs to -- `add_run()` with no argument is the one call
    both of them answer.
    """
    paragraphs = list(cellParagraphs(cell))
    first = paragraphs[0]
    runs = first.runs
    if not runs:
        run = first.add_run()
        run.text = words
    else:
        runs[0].text = words
        for run in runs[1:]:
            run.text = ''
    for paragraph in paragraphs[1:]:
        for run in paragraph.runs:
            run.text = ''


class TableElement(Element):
    """TableElement class"""
    def __init__(self):
        """feed it with one element"""
        super().__init__()
        self.type = 'table'
        
    def __repr__(self) -> str:
        mystr = [f'element of type table: {self.id!r}']
        if hasattr(self.thing, 'is_placeholder') and self.thing.is_placeholder:
            mystr += [' so far, so empty - only a placeholder']
        else:
            try:
                mystr += [
                    f" cols={len(self.thing.table.rows[0].cells)} rows={len(self.thing.table.rows)}"
                ]
            except:
                mystr += [f'this is a {self.thing!r} {self.thing.shape_type}']
        return ':'.join(mystr)
        

    def resizeTable(self, ncols: int, nrows: int) -> None:
        """fix rows and columns compared to required ones if the element is a table
        yet we cannot remove rows and columns!
        """
        
        table = self.thing.table
        
        hasrows = len(table.rows)
        hascols = len(table.columns)
        
        if nrows > hasrows:
            for i in range(nrows-hasrows):
                table.add_row()
        if ncols > hascols:
            width = table.columns[-1].width
            for i in range(ncols-hascols):
                table.add_column(width)
        # can we delete as well? should we?
        # yet not possible, need to create a low level function

    def styleOptions(self) -> StyleOptions:
        """the six Table Style Options the template was drawn with

        They say which sample row and column plays which part, see
        table_roles. Each back end reads them off its own table -- Word from
        `w:tblLook`, PowerPoint from `a:tblPr` -- and a layer that cannot
        read them works with what a new table carries anyway.
        """
        return StyleOptions()

    def sampleSize(self):
        """the size of the table that says what the roles look like

        Normally the table being filled: it is its own sample, and the fill
        keeps the look of every row and column it finds. PowerPoint's table
        template is the exception -- there the new table is built *beside*
        the template, and the sample is the template's own table.
        """
        table = self.thing.table
        return (len(table.rows), len(table.columns))

    def keepsSurplus(self) -> bool:
        """whether the template's surplus rows and columns stand

        True where the table being filled is the template itself: the rows
        and columns it draws are part of its design and the cells the data
        does not reach are only emptied (2026-12-05). False where the table
        is built beside its template and has nothing of its own to keep, so
        that it comes out exactly the size of the data -- which is what
        PowerPoint's table template has always built.
        """
        return True

    def sizeTable(self, size, rowRoles, colRoles) -> None:
        """make the table *size* (rows, columns), by role

        Where a row or column of the template is not there, it is a copy of
        the one that plays its part, so that a table grown past its sample
        looks like the sample rather than like a bare new row -- which is
        each back end's own XML work, over `w:tr` or `a:tr`. This default
        does what the layer could always do: it grows the table with the
        library's own empty rows, and says so when a size would have to
        shrink, which needs a back end.
        """
        rows, cols = size
        table = self.thing.table
        if rows < len(table.rows) or cols < len(table.columns):
            print(f'NOTE: a table of {len(table.rows)}x{len(table.columns)} '
                  f'cannot shrink to {rows}x{cols} here')
        self.resizeTable(cols, rows)

    def fillTable(self, tableValueObject: TableSource) -> None:
        """how to fill a table
        
        """

        table = self.thing.table
        if tableValueObject.exists: # file exists
            data = tableValueObject.content.data
            cols = tableValueObject.content.cols
            rows = tableValueObject.content.rows
            #print('work in existing table', cols, rows, data)
            # the roles of the template: which of its rows and columns the
            # finished table's rows and columns are made after
            options = self.styleOptions()
            sample = self.sampleSize()
            size = tableSize(sample, (rows, cols), options,
                             self.keepsSurplus())
            self.sizeTable(size, *roleTable(sample, size, options))
            # the data is rectangular: Table pads a short row to the widest
            # one, which is the 2.1.0 rule that an empty cell is a blank
            for i,row in enumerate(table.rows):
                for j,cell in enumerate(row.cells):
                    words = wordsFor(data, i, j)
                    if words is None:
                        # the template is bigger than the CSV: this cell is
                        # part of its design and keeps its place, and only
                        # the sample words in it go
                        emptyCell(cell)
                    else:
                        writeCell(cell, words)
        else:
            # add a message: the source explains itself when it does not exist
            table.rows[0].cells[0].text = str(tableValueObject)


    
