"""What the two agenda cases, their test and their notebook share.

Every agenda slide of both documents says in its title what has to be
highlighted on it: ``Highlighted: Method``, ``Highlighted: nothing (overview)``.
The functions here read that, and what really is highlighted, off a finished
slide.
"""

from pathlib import Path

from common_case import CaseConfig

CASE_DIR = Path(__file__).resolve().parent

KINDS = ("simple", "complex")

#: The fill of the highlight box on AgendaSlide and on AgendaMap.
HIGHLIGHTS = {"tx1", "C55A11"}

ANNOUNCES = "Highlighted: "


def config(kind):
    """The case ``simple`` or ``complex``."""
    return CaseConfig(
        name=f"agenda_{kind}",
        case_dir=CASE_DIR,
        document_name=f"agenda_{kind}.yaml",
        template_doc_name="template.pptx",
        output_name=f"agenda_{kind}.pptx",
        include_patterns=["*.yaml", "fragments", "template.pptx"],
        data_source_dir=CASE_DIR / "data",
    )


def announced(slide):
    """The item the title announces, '' for nothing; None on another slide."""
    title = slide.shapes.title.text_frame.text
    if not title.startswith(ANNOUNCES):
        return None
    item = title.removeprefix(ANNOUNCES).split(" (")[0]
    return "" if item == "nothing" else item


def highlighted(slide):
    """The first line of every box that shows the highlight."""
    return [
        shape.text_frame.paragraphs[0].text
        for shape in slide.placeholders
        if fill(slide, shape) in HIGHLIGHTS
    ]


def fill(slide, shape):
    """The fill colour of *shape*, its own or the one its layout gives it."""
    idx = shape.placeholder_format.idx
    behind = [
        p for p in slide.slide_layout.placeholders if p.placeholder_format.idx == idx
    ]
    for candidate in [shape, *behind]:
        properties = candidate._element.spPr
        if properties.xpath("./a:noFill"):
            return None
        if values := properties.xpath("./a:solidFill/*/@val"):
            return values[0]
    return None
