#!/usr/bin/env python3
# coding: utf-8
#
# part of:
#   S C R I P T U M
#
"""Which row and column of a table template plays which part.

A table template is a *format sample*: its rows and columns stand for the
kinds of row and column the finished table has, and the data decides how
many of each there are. Which kind a sample row is, is not guessed from how
many rows it has -- it is what the author ticked in *Table Design*, the six
Table Style Options every table carries (Word in ``w:tblLook``, PowerPoint
in ``a:tblPr``):

====================== ==============================================
Header Row             the sample's first row is the header
Total Row              its last row is the total, and has to land last
Banded Rows            the rows between them alternate between two
First Column           the sample's first column is special
Last Column            its last column is special
Banded Columns         the columns between them alternate between two
====================== ==============================================

So a 2x4 sample with Header Row and Banded Rows ticked says: row 0 is the
header, row 1 is every body row. A 4-column sample with First Column, Last
Column and Banded Columns ticked says: first, odd, even, last. An author who
drew four rows and ticked no Total Row has four body rows, not a total.

**Keeping what the template drew.** By default the places the template
itself holds keep their own formatting (``keepOwn``): the fill writes words
into the cell that is already there, and only the rows and columns *beyond*
the sample are copies of a role. A template is often not a sample at all but
a fixed layout -- a form, a table whose empty cells are part of its design
-- and the rows it draws are its own, which is also what the 2026-12-05
decision about surplus cells says. Ticking **Total Row** says the opposite:
the table is a sample, the total belongs at the bottom whatever the data's
length, so then every cell is a copy of the role that belongs in its place
and the table comes out exactly as long as the data.

This module knows nothing of either library; the copying itself is each back
end's own, over ``w:tc`` or ``a:tc``.
"""

from typing import Any, List, Optional, Sequence, Tuple


class StyleOptions:
    """the six Table Style Options, as the template was drawn with them

    Both back ends read them off their own table and hand them over; the
    defaults are the two that a new table carries in Word and PowerPoint
    alike, a header row and banded rows.
    """

    def __init__(
        self,
        header: bool = True,
        total: bool = False,
        bandedRows: bool = True,
        firstCol: bool = False,
        lastCol: bool = False,
        bandedCols: bool = False,
    ) -> None:
        self.header = bool(header)
        self.total = bool(total)
        self.bandedRows = bool(bandedRows)
        self.firstCol = bool(firstCol)
        self.lastCol = bool(lastCol)
        self.bandedCols = bool(bandedCols)

    def __repr__(self) -> str:
        ticked = [
            name
            for name in (
                "header",
                "total",
                "bandedRows",
                "firstCol",
                "lastCol",
                "bandedCols",
            )
            if getattr(self, name)
        ]
        return f"StyleOptions({', '.join(ticked) or 'nothing ticked'})"


def roles(
    sample: int, count: int, first: bool, last: bool, banded: bool, keepOwn: bool = True
) -> List[int]:
    """which sample place plays each of *count* places, by index

    One axis of the role table, used for rows and for columns alike.
    *first* and *last* say whether the sample's first and last place are
    special -- a header row, a total row, a first or a last column -- and
    *banded* whether what lies between them alternates between two samples
    or all looks like the first of them.

    A special place needs a sample of its own to come from: *first* needs
    two places, *last* three where there is a first one, and with one place
    there are no roles at all. What is left over is the body, and banding
    takes the first two of those, the odd and the even look.
    """
    first = first and sample >= 2
    last = last and sample >= (3 if first else 2)

    body = list(range(1 if first else 0, sample - (1 if last else 0)))
    body = (body[:2] if banded else body[:1]) or [0]

    found = []
    for i in range(count):
        if keepOwn and i < sample:
            # the template drew this place: it keeps what it was given
            found.append(i)
        elif first and i == 0:
            found.append(0)
        elif last and i == count - 1:
            found.append(sample - 1)
        else:
            found.append(body[(i - (1 if first else 0)) % len(body)])
    return found


def rowRoles(
    sample: int, count: int, options: StyleOptions, keepOwn: bool = True
) -> List[int]:
    """the sample row behind each of *count* rows"""
    return roles(
        sample, count, options.header, options.total, options.bandedRows, keepOwn
    )


def colRoles(
    sample: int, count: int, options: StyleOptions, keepOwn: bool = True
) -> List[int]:
    """the sample column behind each of *count* columns"""
    return roles(
        sample, count, options.firstCol, options.lastCol, options.bandedCols, keepOwn
    )


def roleTable(
    sample: Tuple[int, int], size: Tuple[int, int], options: StyleOptions
) -> Tuple[List[int], List[int]]:
    """the two role lists of a table of *size*: (rows, columns)

    The one entry both back ends use, so that the rule about rebuilding is
    written once: an axis whose end is special -- Total Row for the rows,
    Last Column for the columns -- is built from the sample's roles all the
    way, because that end has to land last; every other axis leaves the
    places the sample holds as themselves.

    Whether a place that stays itself is *copied* is the back end's
    business, not this list's: a table built beside its template has
    nothing of its own, so it copies the sample even where the role is the
    place itself.
    """
    ownRows = not (options.total and sample[0] >= 2)
    ownCols = not (options.lastCol and sample[1] >= 2)
    return (
        rowRoles(sample[0], size[0], options, ownRows),
        colRoles(sample[1], size[1], options, ownCols),
    )


def tableSize(
    sample: Tuple[int, int],
    data: Tuple[int, int],
    options: StyleOptions,
    keepSurplus: bool = True,
) -> Tuple[int, int]:
    """how big the filled table is: (rows, columns)

    It grows to the data, always. Whether it also *shrinks* to it is what
    Total Row and Last Column say: a total that has to land last cannot sit
    in an empty row below the data, so a sample with one comes out exactly
    as long as the data. Without it the template's own rows stand and the
    cells the data does not reach are emptied where they are.

    A table with nothing of its own (``keepSurplus`` False, PowerPoint's
    table template) has no surplus cells to keep either: it is exactly the
    size of the data, which is what that route has always built.
    """
    if not keepSurplus:
        return max(data[0], 1), max(data[1], 1)
    rows = data[0] if options.total and sample[0] >= 2 else max(data[0], sample[0])
    cols = data[1] if options.lastCol and sample[1] >= 2 else max(data[1], sample[1])
    return max(rows, 1), max(cols, 1)


def widthRoles(sample: int, colRoles: List[int], cols: int) -> List[int]:
    """which sample column each column takes its width from

    A width is not a look. A column the sample holds keeps the width it was
    drawn with, whatever part it plays -- a template whose first column is
    twice the others means that, even where its columns all look alike --
    and only a column the sample does not hold takes the width of its role.
    The last column is the exception that shows the rule: where the sample's
    last column plays the part, it brings its own width with it.
    """
    last = sample - 1
    found = []
    for j in range(cols):
        role = colRoles[j] if j < len(colRoles) else last
        if j == cols - 1 and role == last:
            found.append(last)
        elif j < sample:
            found.append(j)
        else:
            found.append(min(role, last))
    return found


def wordsFor(data: Sequence[Sequence[Any]], i: int, j: int) -> Optional[str]:
    """what goes into the cell at (*i*, *j*), or None where the data ends

    None is not the empty string: a cell the data does not reach keeps its
    own formatting and only loses its words, which is not the same as being
    given an empty value.
    """
    if i >= len(data):
        return None
    row = data[i]
    if j >= len(row):
        return None
    return str(row[j])
