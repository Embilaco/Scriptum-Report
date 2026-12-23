#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""A ``color`` modifier paints the font of the text its fill writes.

The first thing a colour actually *does* in a document: the loader has long
parsed and diagnosed colours (``values/test_color_value.py``, the yaml_loader
tests) while both back ends dropped them -- a direct ``color:`` fill erased
its tag and a ``color`` modifier was ignored. Now the run that receives the
fill's text is painted, and nothing else is. The docx twin is
``docx_basic/simple/test_docx_color_fill.py``; the template-*add* route (a
``p:default`` clone carrying ``color: green``) is pinned by the pptreport
example, whose fixture has said ``color: green`` all along without anything
reading it.
"""

import shutil
import sys
from pathlib import Path

import pytest

pptx = pytest.importorskip("pptx")
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_COLOR_TYPE

THIS_DIR = Path(__file__).resolve().parent
CASE_ROOT = THIS_DIR.parent
if str(CASE_ROOT) not in sys.path:
    sys.path.append(str(CASE_ROOT))

from _setup_pptx_basic import *

DOCUMENT = """_scriptum_:
  version: 5
  documenttype: pptx
  datadir: ./data
_content_:
  - TitleSlide:
      - title:
          text: Corporate Report
          color: '005596'
      - subtitle:
          text: DRAFT
          color: crimson
"""


#: ``Zero`` reads as the int 12345 to the parameter reader
PARAMETERS = "Brand:#005596\nZero:012345\n"

FROM_A_FILE = """_scriptum_:
  version: 5
  documenttype: pptx
  datadir: ./data
_global_:
  reference:
    text: Everywhere
    color: {parfile: c.nv, parameter: Zero}
_content_:
  - TitleContent:
      - title:
          text: Branded
          color: {parfile: c.nv, parameter: Brand}
      - marker:content:
          - p:default:
              text: Added
              color: {parfile: c.nv, parameter: Brand}
          - p:default:
              text: Stated
              color: {text: crimson}
          - p:default:
              text: Plain
              color: {parfile: gone.nv, parameter: Brand}
"""


def build(tmp_path, monkeypatch, body):
    """Fill the template with *body*; the font colour of every run by text."""
    import Scriptum

    shutil.copy(THIS_DIR / "template.pptx", tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "c.nv").write_text(PARAMETERS, encoding="utf-8")
    (tmp_path / "case.yaml").write_text(body, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    rdf = Scriptum.ReportDataFile("case.yaml")
    deck = Scriptum.ManagedPptx("template.pptx")
    deck.artist(
        rdf, directfill=True, globalfill=True, cleardust=True, setproperties=True
    )
    deck.remove_slide(0)
    deck.save("out.pptx", finish=False, createpdf=False)

    return {
        run.text.strip(): run.font.color
        for slide in pptx.Presentation("out.pptx").slides
        for shape in slide.shapes
        if shape.has_text_frame
        for paragraph in shape.text_frame.paragraphs
        for run in paragraph.runs
    }


def test_a_color_modifier_paints_the_placeholder_text(tmp_path, monkeypatch):
    colors = build(tmp_path, monkeypatch, DOCUMENT)

    assert colors["Corporate Report"].rgb == RGBColor(0x00, 0x55, 0x96)
    assert colors["DRAFT"].rgb == RGBColor(0xDC, 0x14, 0x3C)  # crimson


def test_a_colour_from_a_parameter_file_paints(tmp_path, monkeypatch, capsys):
    """A placeholder, ``_global_`` and a text added at a marker; a file that
    is not there leaves the colour the template gives."""
    colors = build(tmp_path, monkeypatch, FROM_A_FILE)
    printed = capsys.readouterr().out

    assert colors["Branded"].rgb == RGBColor(0x00, 0x55, 0x96)
    assert colors["Everywhere"].rgb == RGBColor(0x01, 0x23, 0x45)
    assert colors["Added"].rgb == RGBColor(0x00, 0x55, 0x96)
    assert colors["Stated"].rgb == RGBColor(0xDC, 0x14, 0x3C)  # crimson
    assert colors["Plain"].type == MSO_COLOR_TYPE.SCHEME, "the template's own"
    assert "'gone.nv' is not there" in printed
    assert "Target not identified" not in printed
