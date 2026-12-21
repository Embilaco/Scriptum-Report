"""Table element helpers."""

from pptx.oxml.ns import qn

from ...element import TableElement
from ..base import PptElement
from .roles import sizeByRole, styleOptions


class PptTableElement(PptElement, TableElement):
    """Tables and table placeholders.

    *sample* is the template's own ``a:tbl`` where this table was built
    beside one instead of being filled where it stands: a table template
    adds a new table of the data's size to the slide, so the look every
    cell is given -- and the roles that decide which look -- come from the
    template's table, not from this one. Filled in place, the table is its
    own sample and *sample* stays None.
    """

    def __init__(self, elem, tags, sample=None):
        super().__init__(elem)
        self.tags = tags
        self.type = "table"
        self.sample = sample

    def styleOptions(self):
        """what the template was drawn with, from a:tblPr"""
        return styleOptions(self.sampleTable())

    def sampleTable(self):
        """the table the roles and the look come from"""
        if self.sample is None:
            return self.thing.table
        return self.sample

    def sampleSize(self):
        if self.sample is None:
            return super().sampleSize()
        grid = self.sample._tbl.find(qn("a:tblGrid"))
        return (
            len(self.sample.rows),
            0 if grid is None else len(grid.findall(qn("a:gridCol"))),
        )

    def keepsSurplus(self) -> bool:
        """a table built beside its template has no surplus to keep"""
        return self.sample is None

    def sizeTable(self, size, rowRoles, colRoles) -> None:
        """size the table and give every new place the look of its role"""
        sizeByRole(
            self.thing.table,
            size,
            rowRoles,
            colRoles,
            None if self.sample is None else self.sample._tbl,
        )
