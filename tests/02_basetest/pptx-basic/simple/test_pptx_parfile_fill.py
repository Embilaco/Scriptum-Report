"""A parameter-file value on a slide renders the parameter, whatever it reads as.

The pptx twin of ``docx_basic/simple/test_docx_parfile_fill.py``. The
parameter-file reader types what it reads -- ``NPoints:12474`` is an int,
``Mass:4.0386641E-03`` a float -- and ``genericFill`` handed that object to
the placeholder as it was. python-pptx splits the text it is given on
newlines, so a number raised ``AttributeError: 'int' object has no attribute
'split'`` and took the whole run with it, in ``_content_`` and in
``_global_`` alike. No case saw it: every parameter the pptx cases fill --
``Title``, ``Description``, ``Modified`` -- reads as text. Word never had the
problem, its fill writes ``str(value.content)``, and so does the marker
route; both are the behaviour pinned here for the placeholder.
"""

from datetime import datetime
from pathlib import Path
import shutil
import sys

import pytest

pptx = pytest.importorskip('pptx')

THIS_DIR = Path(__file__).resolve().parent
CASE_ROOT = THIS_DIR.parent
if str(CASE_ROOT) not in sys.path:
    sys.path.append(str(CASE_ROOT))

from _setup_pptx_basic import *          # noqa: F401,F403

#: The ``Modified`` stamp below is rendered in local time with the default
#: ``datetimeformat``, so what it reads as is asked of the machine.
MODIFIED = 1566996265

PARAMETERS = f"""NPoints:12474
Mass:4.0386641E-03
Title:WhatEver-F1
Modified:{MODIFIED}000
"""

HEAD = """_scriptum_:
  version: 4
  documenttype: pptx
  datadir: ./data
"""

#: parameter, and what the slide has to say for it
RENDERED = [
    ('NPoints', '12474'),                   # an int
    ('Mass', '4.0386641E-03'),              # a float, as the file wrote it
    ('Title', 'WhatEver-F1'),               # text, as before
    ('Modified', datetime.fromtimestamp(MODIFIED).strftime('%Y-%m-%d %H:%M:%S')),
]


def build(tmp_path, monkeypatch, body):
    import Scriptum

    shutil.copy(THIS_DIR / 'template.pptx', tmp_path)
    (tmp_path / 'data').mkdir()
    (tmp_path / 'data' / 'model.nv').write_text(PARAMETERS, encoding='utf-8')
    (tmp_path / 'case.yaml').write_text(HEAD + body, encoding='utf-8')
    monkeypatch.chdir(tmp_path)

    rdf = Scriptum.ReportDataFile('case.yaml')
    deck = Scriptum.ManagedPptx('template.pptx')
    deck.artist(rdf)
    deck.remove_slide(0)
    deck.save('out.pptx')
    return [shape.text_frame.text.strip()
            for slide in pptx.Presentation('out.pptx').slides
            for shape in slide.shapes if shape.has_text_frame]


@pytest.mark.parametrize('parameter, rendered', RENDERED)
def test_a_parfile_value_fills_a_placeholder(parameter, rendered,
                                             tmp_path, monkeypatch):
    texts = build(tmp_path, monkeypatch,
                  '_content_:\n'
                  '  - TitleSlide:\n'
                  f'      - title: {{parfile: model.nv, parameter: {parameter}}}\n')

    assert rendered in texts, texts


def test_a_numeric_parfile_value_fills_globally(tmp_path, monkeypatch):
    """``_global_`` takes the same branch after everything else has run."""
    texts = build(tmp_path, monkeypatch,
                  '_global_:\n'
                  '  reference: {parfile: model.nv, parameter: NPoints}\n'
                  '_content_:\n'
                  '  - TitleContent:\n'
                  '      - title: Counts\n')

    assert '12474' in texts, texts


def test_a_numeric_parfile_value_is_added_at_a_marker(tmp_path, monkeypatch):
    """The other route onto a slide, which always wrote ``str()`` of the
    value: a placeholder and a marker say the same thing for one parameter."""
    texts = build(tmp_path, monkeypatch,
                  '_content_:\n'
                  '  - TitleContent:\n'
                  '      - title: Counts\n'
                  '      - marker:content:\n'
                  '          - p:default: {parfile: model.nv, parameter: NPoints}\n')

    assert '12474' in texts, texts


#: the three routes a parameter reaches a slide by, each naming a file that
#: is not there
MISSING = [
    ('a placeholder',
     '_content_:\n'
     '  - TitleSlide:\n'
     '      - title: {parfile: gone.nv, parameter: Title}\n'),
    ('_global_',
     '_global_:\n'
     '  reference: {parfile: gone.nv, parameter: Title}\n'
     '_content_:\n'
     '  - TitleContent:\n'
     '      - title: Counts\n'),
    ('a marker',
     '_content_:\n'
     '  - TitleContent:\n'
     '      - title: Counts\n'
     '      - marker:content:\n'
     '          - p:default: {parfile: gone.nv, parameter: Title}\n'),
]


@pytest.mark.parametrize('document', [body for _, body in MISSING],
                         ids=[route for route, _ in MISSING])
def test_a_parameter_file_that_is_not_there_is_named_and_the_deck_is_written(
        document, tmp_path, monkeypatch, capsys):
    """Each route says so where the value stood, and the run goes on.

    The marker route ended the whole run on
    ``AttributeError: 'NameValueReader' object has no attribute 'parsed'``
    -- it reads ``value.object.content`` straight -- while the placeholder
    and ``_global_`` routes wrote nothing at all and said nothing about it,
    ``Value.load()`` having asked ``hasattr(object, 'content')``, which a
    raising property answers with False.
    """
    texts = build(tmp_path, monkeypatch, document)
    printed = capsys.readouterr().out

    assert any("gone.nv' not found" in text for text in texts), texts
    assert "parameter 'Title' wants" in printed, printed
