#!/usr/bin/env python3
# coding: utf-8
#
# part of:
#   S C R I P T U M

#
from typing import Any, Tuple

from pptx.enum.dml import MSO_COLOR_TYPE
from pptx.oxml.ns import qn
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR


class ShapeAttrs:
    """extract all attributes from the shapes if possible
    this includes fonts and colors"""

    def __init__(self, shape: Any):

        # basic settings/sizes
        self.top = shape.top
        self.left = shape.left
        self.width = shape.width
        self.height = shape.height
        self.x = self.left + 0.5 * self.width
        self.y = self.top + 0.5 * self.height
        self.shape_type = shape.shape_type
        self.table = None
        self.font = None

        if shape.has_text_frame:
            self.font = FontAttrs(shape.text_frame)

        if shape.has_table:
            self.table = TableAttrs(shape.table)

    def setTableAttrs(self, newtable: Any) -> None:
        if not self.table:
            pass  # no overwrite
        else:
            self.table.setAttrs(newtable)

    def setFontAttrs(self, newtext_frame: Any) -> None:
        assert self.font is not None  # only called for shapes with a text frame
        self.font.setAttrs(newtext_frame)


class TableAttrs:
    def __init__(self, table: Any):

        try:
            sid = table._tbl.find(qn("a:tblPr")).find(qn("a:tableStyleId")).text
            quiet = True
        except AttributeError:
            sid = None
            quiet = False
        self.tableStyle = sid

        if sid:
            skipColors = True
        else:
            skipColors = False

        # extract colors from table
        # experimental: alternate colors vertical and horizontal
        # see PPT "Table Design"
        self.horz_banding = table.horz_banding
        self.vert_banding = table.vert_banding
        self.first_col = table.first_col  # first col different to content
        self.first_row = table.first_row  # header different to content
        self.last_col = table.last_col  # last col different to content
        self.last_row = table.last_row  # total row different to content

        # The role table: four row roles (header, odd, even, total) times
        # four column roles (first, odd, even, last), each holding the sample
        # cell that plays it. setAttrs below reads it by those indices.
        #
        # A template rarely has four rows and four columns to offer, so a
        # role falls back on the nearest sample before it: an even row looks
        # like an odd one, the second column stands in for the third. The
        # total row and the last column have no stand-in -- without a fourth
        # row there IS no distinct total row to copy, and setAttrs then
        # treats the last row as a body row, which is what the template says.
        # Before, this was two branches, for rows and cols both < 3 and both
        # >= 3, and a 2xN, Nx2 or 1xN template -- a header and one sample row,
        # the most ordinary template there is -- fell through both and left
        # the role table empty, for a KeyError in setAttrs.
        rows = len(table.rows)
        cols = len(table.columns)

        def sample(row_role, col_role):
            """the sample cell for a role pair, or None if there is none"""
            row = row_role if row_role < 3 else (3 if rows > 3 else None)
            col = col_role if col_role < 3 else (3 if cols > 3 else None)
            if row is None or col is None:
                return None
            return CellAttrs(
                table.cell(min(row, rows - 1), min(col, cols - 1)), skipColors
            )

        self.tableDesign = {
            # per row role: first column, odd columns, even columns, last
            "header_row": [sample(0, j) for j in range(4)],
            "odd_row": [sample(1, j) for j in range(4)],
            "even_row": [sample(2, j) for j in range(4)],
            "total_row": [sample(3, j) for j in range(4)],
        }

        if rows < 3 and cols < 3 and not quiet:
            print(
                "NOTE: the size of the table template is too small, not much formating "
                "extracted!"
            )

        if (rows > 4 or cols > 4) and not quiet:
            print(
                "NOTE: the size of the table template is bigger than required, not all "
                "formating used!"
            )

    def setAttrs(self, newtable: Any) -> None:

        if self.tableStyle:
            try:
                newtable._tbl.find(qn("a:tblPr")).find(
                    qn("a:tableStyleId")
                ).text = self.tableStyle

            except AttributeError:
                pass

        # the six Table Style Options as the template was drawn with them:
        # a new table starts on python-pptx's own defaults (header row and
        # banded rows on, the rest off), so a template with 'Header Row'
        # unticked used to get a styled header all the same
        newtable.first_row = self.first_row
        newtable.last_row = self.last_row
        newtable.first_col = self.first_col
        newtable.last_col = self.last_col
        newtable.horz_banding = self.horz_banding
        newtable.vert_banding = self.vert_banding

        last_row = len(newtable.rows) - 1
        last_col = len(newtable.columns) - 1
        for i in range(len(newtable.rows)):
            for j in range(len(newtable.columns)):
                if i == 0 and self.first_row:
                    if j == 0 and self.first_col:
                        attr = self.tableDesign["header_row"][0]
                    elif (
                        j == last_col
                        and self.last_col
                        and self.tableDesign["header_row"][-1]
                    ):
                        attr = self.tableDesign["header_row"][-1]
                    elif j % 2 == 0:
                        attr = self.tableDesign["header_row"][2]
                    else:
                        attr = self.tableDesign["header_row"][1]
                elif (
                    i == last_row and self.last_row and self.tableDesign["total_row"][0]
                ):
                    if j == 0 and self.first_col:
                        attr = self.tableDesign["total_row"][0]
                    elif (
                        j == last_col
                        and self.last_col
                        and self.tableDesign["total_row"][-1]
                    ):
                        attr = self.tableDesign["total_row"][-1]
                    elif j % 2 == 0:
                        attr = self.tableDesign["total_row"][2]
                    else:
                        attr = self.tableDesign["total_row"][1]
                else:
                    if i % 2 == 0:
                        if j == 0 and self.first_col:
                            attr = self.tableDesign["even_row"][0]
                        elif (
                            j == last_col
                            and self.last_col
                            and self.tableDesign["even_row"][-1]
                        ):
                            attr = self.tableDesign["even_row"][-1]
                        elif j % 2 == 0:
                            attr = self.tableDesign["even_row"][2]
                        else:
                            attr = self.tableDesign["even_row"][1]
                    else:
                        if j == 0 and self.first_col:
                            attr = self.tableDesign["odd_row"][0]
                        elif (
                            j == last_col
                            and self.last_col
                            and self.tableDesign["odd_row"][-1]
                        ):
                            attr = self.tableDesign["odd_row"][-1]
                        elif j % 2 == 0:
                            attr = self.tableDesign["odd_row"][2]
                        else:
                            attr = self.tableDesign["odd_row"][1]

                # a sample is None only where its role cannot occur
                attr.setAttrs(newtable.cell(i, j))  # pyright: ignore[reportOptionalMemberAccess]


class CellAttrs:
    def __init__(self, cell: Any, skipColors: bool):
        if skipColors:
            self.color = None
        else:
            self.color = getColorFromSolidFill(cell._tc.tcPr.solidFill)
        self.font = FontAttrs(cell.text_frame)
        #
        # margins
        self.margin_left = cell.margin_left
        self.margin_top = cell.margin_top
        self.margin_right = cell.margin_right
        self.margin_bottom = cell.margin_bottom

    def setAttrs(self, newCell: Any) -> None:
        if self.color:
            setCellBackground(newCell, self.color)
        self.font.setAttrs(newCell.text_frame)

        newCell.margin_left = self.margin_left
        newCell.margin_top = self.margin_top
        newCell.margin_right = self.margin_right
        newCell.margin_bottom = self.margin_bottom


class FontAttrs:
    def __init__(self, text_frame: Any):

        # this is for.. what?
        self.margin_left = text_frame.margin_left
        self.margin_top = text_frame.margin_top
        self.margin_right = text_frame.margin_right
        self.margin_bottom = text_frame.margin_bottom
        self.vertical_anchor = text_frame.vertical_anchor

        # some attrs are stored in the runs not in the paragraphs...
        p0 = text_frame.paragraphs[0]
        # some attrs are stored in the runs not in the paragraphs...
        if len(p0.runs) >= 1:
            r0 = p0.runs[0]
            # p0.font.color.theme_color = MSO_THEME_COLOR.ACCENT_1
            self.alignment = p0.alignment
            self.font_size = r0.font.size
            self.font_italic = r0.font.italic
            self.font_bold = r0.font.bold
            self.font_underline = r0.font.underline
            self.font_name = r0.font.name
            self.font_color = colorOf(r0)
            # print('GETF',self.font_name, p0.font.bold, p0.text)
        else:
            self.alignment = None
            self.font_size = None  # do not set if not known
            self.font_italic = False
            self.font_bold = False
            self.font_underline = False
            self.font_name = None  # inherit
            self.font_color = None

        # #defaults
        # self.margin_left = Pt(5)
        # self.margin_top = Pt(8)
        # self.margin_right = Pt(5)
        # self.margin_bottom = Pt(5)
        # self.vertical_anchor = None
        # #p0.font.color.theme_color = MSO_THEME_COLOR.ACCENT_1

    def setAttrs(self, newtext_frame: Any) -> None:
        """set attrs to a new shape"""
        newtext_frame.margin_left = self.margin_left
        newtext_frame.margin_top = self.margin_top
        newtext_frame.margin_right = self.margin_right
        newtext_frame.margin_bottom = self.margin_bottom
        newtext_frame.vertical_anchor = self.vertical_anchor
        p0 = newtext_frame.paragraphs[0]
        # p0.font.color.theme_color = MSO_THEME_COLOR.ACCENT_1
        p0.alignment = self.alignment
        if self.font_size is not None:
            p0.font.size = self.font_size
        p0.font.italic = self.font_italic
        p0.font.bold = self.font_bold
        p0.font.underline = self.font_underline
        p0.font.name = self.font_name
        if self.font_color:
            if self.font_color.type == MSO_COLOR_TYPE.RGB:
                p0.font.color.rgb = self.font_color.rgb
            elif self.font_color.type == MSO_COLOR_TYPE.SCHEME:
                p0.font.color.theme_color = self.font_color.theme_color
            else:
                pass
        # print('APPLYFONT',p0.font.bold, p0.font.underline, p0.font.size, p0.font.name)


def colorOf(run: Any) -> Any:
    """the run's colour, read without writing one

    `font.color` is a mutating read: python-pptx answers it with
    `fill.solid()` first, which puts an empty `<a:solidFill/>` into the
    run's `a:rPr` where there was no fill at all. An empty solidFill is
    invalid -- it has to carry a colour -- and the shape being read here is
    the *template*, so reading it broke what was read: PowerPoint drops a
    table whose cells carry one, which is what role-cell cloning made
    visible by copying those cells into the result.

    So the fill is looked for first, and a run that has none keeps none.
    """
    properties = run._r.find(qn("a:rPr"))
    if properties is None or properties.find(qn("a:solidFill")) is None:
        return None
    return run.font.color


def getColorFromSolidFill(solidFill: Any) -> Tuple[str, Any]:
    """
    tested for pptx only"""
    try:
        if solidFill.srgbClr is not None:
            color = ("rgb", RGBColor.from_string(solidFill.srgbClr.values()[0]))
        elif solidFill.schemeClr is not None:
            color = ("theme", _mapSchemeColor(solidFill.schemeClr.values()[0]))
        else:
            color = ("unknown", "")
    except Exception as e:
        color = ("failed", f"Reason: {e}")

    return color


def _mapSchemeColor(xml_color: str) -> Any:
    """try to reverse map from MSO_THEME_COLOR
    tested for pptx only"""
    for col in MSO_THEME_COLOR:
        if col.xml_value == xml_color:
            # print(col.value)
            # return col.value
            return col
    else:
        return MSO_THEME_COLOR["NOT_THEME_COLOR"]


def setCellBackground(cell: Any, color: Tuple[str, Any]) -> None:
    """set a color given by a name for a cell
    tested for pptx only"""

    ctype, colorval = color
    if ctype == "rgb":
        cell.fill.solid()
        cell.fill.fore_color.rgb = colorval
    elif ctype == "theme":
        cell.fill.solid()
        cell.fill.fore_color.theme_color = colorval
    else:
        cell.fill.background()  # replace by no color


def UNUSED_setFontColor(run: Any, color: Tuple[str, Any]) -> None:
    """set a color given by a name for a given run
    tested for pptx only"""

    ctype, colorval = color
    # print(ctype,type(colorval))
    if ctype == "rgb":
        run.font.color.rgb = colorval
    elif ctype == "theme":
        run.font.color.theme_color = colorval
    else:
        pass  # do nothing
