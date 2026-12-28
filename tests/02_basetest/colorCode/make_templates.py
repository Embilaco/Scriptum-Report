#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""Make the two templates of the colorCode case from those of ``conditions``.

The Office libraries are imported where they are used: a venv without them
must still collect the folder (``architecture/test_backend_free_core.py``).

Run it from this folder after a change here; the templates are kept in the
repository, so the case does not depend on this script.

``template.pptx`` adds to the conditions deck:

* in ``Template:Defaults`` two code blocks for markers: ``<text:code/>``, a light
  box, and ``<text:darkcode style=monokai/>``, a dark one that names its
  Pygments style;
* the layout ``CodeBeside`` (was ``ResultsTwoBlocks``): its left placeholder
  says ``<text:code/>``, no bullets, Consolas; the right one stays a marker.

``template.docx`` keeps the conditions document's shape with sections about
code, and a paragraph style ``Code`` (Consolas, shading, border) for the
listings: ``<text:code/>`` filled directly, and the blocks ``<text:code/>`` and
``<text:darkcode style=monokai/>`` in ``<section:template>`` for markers.
"""

from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent

#: level 1 of a code placeholder: no bullet, no indent, no gap, Consolas 12
CODE_LIST_STYLE = (
    '<a:lstStyle xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
    '<a:lvl1pPr marL="0" indent="0"><a:spcBef><a:spcPts val="0"/></a:spcBef>'
    '<a:buNone/><a:defRPr sz="1200"><a:latin typeface="Consolas"/></a:defRPr>'
    "</a:lvl1pPr></a:lstStyle>"
)
SOURCE = HERE.parent / "conditions"


def code_box(slide, tag, top, fill, text, line):
    """A text box for a listing: Consolas, insets, a fill and an outline."""
    from pptx.dml.color import RGBColor
    from pptx.util import Cm, Pt

    box = slide.shapes.add_textbox(Cm(1.5), Cm(top), Cm(14), Cm(1.1))
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = Cm(0.4)
    frame.margin_top = frame.margin_bottom = Cm(0.25)
    run = frame.paragraphs[0].add_run()
    run.text = tag
    run.font.name, run.font.size = "Consolas", Pt(14)
    run.font.color.rgb = RGBColor.from_string(text)
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor.from_string(fill)
    box.line.color.rgb = RGBColor.from_string(line)
    return box


def pptx_template():
    from pptx import Presentation
    from pptx.oxml import parse_xml
    from pptx.oxml.ns import qn

    prs = Presentation(str(SOURCE / "template.pptx"))
    layouts = {layout.name: layout for layout in prs.slide_layouts}

    # python-pptx adds shapes to slides only: draw them on a scratch slide
    # and move them into the layout
    scratch = prs.slides.add_slide(layouts["Blank"])
    defaults = layouts["Template:Defaults"]
    for box in (
        code_box(scratch, "<text:code/>", 13.0, "F4F6F8", "333333", "9DC3DB"),
        code_box(
            scratch,
            "<text:darkcode style=monokai/>",
            15.0,
            "272822",
            "F8F8F2",
            "272822",
        ),
    ):
        # a shape id is unique within its layout
        box._element.nvSpPr.cNvPr.id = defaults.shapes._next_shape_id
        defaults.shapes._spTree.append(box._element)
    scratch_id = prs.slides._sldIdLst[-1]
    prs.slides._sldIdLst.remove(scratch_id)
    prs.part.drop_rel(scratch_id.rId)

    beside = layouts["ResultsTwoBlocks"]
    beside._element.cSld.set("name", "CodeBeside")
    for shape in beside.placeholders:
        if shape.text_frame.text.startswith("<marker:left/>"):
            frame = shape.text_frame
            frame.text = "<text:code/>"
            # a slide placeholder takes its look from the layout's list
            # style, not from the runs written here
            body = frame._txBody
            body.replace(body.find(qn("a:lstStyle")), parse_xml(CODE_LIST_STYLE))
    prs.save(str(HERE / "template.pptx"))


def code_style(document):
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn as wqn
    from docx.shared import Pt as WPt

    style = document.styles.add_style("Code", WD_STYLE_TYPE.PARAGRAPH)
    style.base_style = document.styles["Normal"]
    style.font.name, style.font.size = "Consolas", WPt(10)
    pPr = style.element.get_or_add_pPr()
    border = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        line = OxmlElement(f"w:{side}")
        for name, value in (("val", "single"), ("sz", "4"), ("space", "4")):
            line.set(wqn(f"w:{name}"), value)
        line.set(wqn("w:color"), "9DC3DB")
        border.append(line)
    pPr.append(border)
    shading = OxmlElement("w:shd")
    for name, value in (("val", "clear"), ("color", "auto"), ("fill", "F4F6F8")):
        shading.set(wqn(f"w:{name}"), value)
    pPr.append(shading)
    return style


def write(paragraph, text, style=None):
    """Give *paragraph* this text in one run, keeping the first run's look."""
    from docx.shared import RGBColor

    runs = paragraph.runs
    runs[0].text = text
    for run in runs[1:]:
        run._r.getparent().remove(run._r)
    if style is not None:
        paragraph.style = style
        # the conditions template paints its lines; a listing's plain text
        # is dark grey
        runs[0].font.color.rgb = RGBColor.from_string("333333")


def docx_template():
    import docx
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn as wqn
    from docx.shared import RGBColor
    from docx.text.paragraph import Paragraph

    document = docx.Document(str(SOURCE / "template.docx"))
    code = code_style(document)
    paragraphs = document.paragraphs

    # the first section: a listing filled where it stands, then a group
    # whose marker takes the blocks of the template section
    write(paragraphs[0], "<section:listings>Source code in Word")
    write(paragraphs[1], "<text:description/>")
    after = deepcopy(paragraphs[1]._p)
    paragraphs[1]._p.addnext(after)
    write(
        Paragraph(after, paragraphs[1]._parent),
        "<text:code/>",
        code,
    )
    paragraphs = document.paragraphs
    write(paragraphs[7], "</section:listings>")  # the old end of operators

    # the other sections of the conditions document go, but the template one
    starts = [i for i, p in enumerate(paragraphs) if p.text.startswith("<section:")]
    template = next(
        i for i, p in enumerate(paragraphs) if p.text == "<section:template>"
    )
    for p in paragraphs[starts[1] : template]:
        p._p.getparent().remove(p._p)

    paragraphs = document.paragraphs
    template = next(
        i for i, p in enumerate(paragraphs) if p.text == "<section:template>"
    )
    write(paragraphs[template + 1], "A listing added at a marker looks like this:")
    write(paragraphs[template + 2], "<text:code/>", code)
    dark = paragraphs[template + 3]
    write(dark, "<text:darkcode style=monokai/>", code)
    shading = dark._p.get_or_add_pPr()
    fill = OxmlElement("w:shd")
    for name, value in (("val", "clear"), ("color", "auto"), ("fill", "272822")):
        fill.set(wqn(f"w:{name}"), value)
    shading.append(fill)
    dark.runs[0].font.color.rgb = RGBColor.from_string("F8F8F2")
    document.save(str(HERE / "template.docx"))


if __name__ == "__main__":
    pptx_template()
    docx_template()
    print("written:", HERE / "template.pptx", HERE / "template.docx")
