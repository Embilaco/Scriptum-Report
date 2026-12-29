#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""What the docx and the pptx colorCode case, their tests and notebook share.

Both documents show every option of a listing (docs/rdf.md, *Source code*):
a whole file, a range of lines with numbers and highlighted lines, a method
by name, code written in the document, a dark block with its own style,
fixed-form Fortran as written, and the cases without colours.
"""

from pathlib import Path

from common_case import CaseConfig

CASE_DIR = Path(__file__).resolve().parent

#: the colour Pygments' default style gives a Python keyword
KEYWORD = "008000"


def _monokai():
    """Every colour of Pygments' monokai style; empty without Pygments.

    Read from the style rather than written down: a Pygments release may
    retune a colour (the keys of YAML went from F92672 to FF4689).
    """
    try:
        from pygments.styles import get_style_by_name
    except ImportError:
        return frozenset()
    return frozenset(
        look["color"].upper()
        for _, look in get_style_by_name("monokai")
        if look["color"]
    )


#: what a block tagged style=monokai may be painted with
MONOKAI = _monokai()


def config(kind):
    """The case for one back end, ``docx`` or ``pptx``."""
    return CaseConfig(
        name=f"colorcode_{kind}",
        case_dir=CASE_DIR,
        document_name=f"colorcode_{kind}.yaml",
        template_doc_name=f"template.{kind}",
        output_name=f"colorcode.{kind}",
        include_patterns=[f"colorcode_{kind}.yaml", f"template.{kind}"],
        data_source_dir=CASE_DIR / "data",
    )
