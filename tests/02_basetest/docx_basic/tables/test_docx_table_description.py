"""A table's caption in Word says its words, wherever they come from.

The caption of a table is worked out by the table value, which knew a
literal and ``{from: row1}`` and wrote nothing for anything else: a caption
from a text file, from a parameter file or from a date left ``Table 4:``
with nothing behind it. The pptx twin, where the same gap raised, is
``pptx-basic/simple/test_pptx_modifier_words.py``.
"""

from pathlib import Path
import shutil
import sys

import pytest

docx = pytest.importorskip('docx')

THIS_DIR = Path(__file__).resolve().parent
CASE_ROOT = THIS_DIR.parent
if str(CASE_ROOT) not in sys.path:
    sys.path.append(str(CASE_ROOT))

from _setup_docx_basic import *          # noqa: F401,F403

DOCUMENT = """_scriptum_:
  version: 4
  documenttype: docx
  datadir: ./data
_content_:
  - section:title:
      - marker:content:
          - table:generic: {file: small.csv, description: %s}
"""

#: a modifier as the document writes it, and the words it carries
WORDS = [
    ('a literal', 'a literal'),
    ('{from: row1}', 'A'),
    ('{file: caption.txt}', 'words from a file'),
    ('{parfile: model.nv, parameter: Solver}', 'Abaqus 2026'),
    ('{parfile: model.nv, parameter: NPoints}', '12474'),
    ("{date: 2022-12-15, format: '%Y-%m-%d'}", '2022-12-15'),
]


def build(tmp_path, monkeypatch, written):
    import Scriptum

    shutil.copy(THIS_DIR / 'template.docx', tmp_path)
    (tmp_path / 'data').mkdir()
    (tmp_path / 'data' / 'caption.txt').write_text('words from a file',
                                                   encoding='utf-8')
    (tmp_path / 'data' / 'model.nv').write_text(
        'Solver:Abaqus 2026\nNPoints:12474\n', encoding='utf-8')
    (tmp_path / 'data' / 'small.csv').write_text('A;B\n1;2\n', encoding='utf-8')
    (tmp_path / 'case.yaml').write_text(DOCUMENT % written, encoding='utf-8')
    monkeypatch.chdir(tmp_path)

    rdf = Scriptum.ReportDataFile('case.yaml')
    document = Scriptum.ManagedDocx('template.docx', rdf)
    document.typesetting(rdf)
    document.save('out.docx')
    return [p.text.strip() for p in docx.Document('out.docx').paragraphs]


@pytest.mark.parametrize('written, words', WORDS)
def test_a_table_caption_says_its_words(written, words, tmp_path, monkeypatch):
    said = build(tmp_path, monkeypatch, written)

    assert any(text.startswith('Table') and text.endswith(f': {words}')
               for text in said), said
