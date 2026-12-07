"""Cleanup blanks a tag; what carried it decides whether it goes too.

The shipped ``template.docx`` of this case holds ``<Image:MainModel
width=8cm/>`` **inside the first cell of the title table**, which makes the
element carrying that tag the whole table rather than a paragraph. A document
that does not fill the picture -- the one below fills a single product name
and nothing else -- leaves the tag to the cleanup pass, which blanks it and
then asks the element to go away if that left it empty.

For a table the answer is to stay (``DocElement.deleteIfEmpty``): it is the
block's layout and its other cells carry content of their own, so dropping it
would take the title page with it. Until that method existed, every build of
such a document printed ``FAILED to delete element 'DocTableElement' object
has no attribute 'deleteIfEmpty'`` once per generation -- a line naming
neither the tag nor the element, which is how it survived from `c86bae0`
to here. Three other callers of the method (the text block, the table block,
and the cleardust pass over ``markedForDeletion``) have no guard at all and
would have ended the run outright.

Why a document of its own: ``word_simple.yaml`` beside this file *does* fill
that picture, so the case test never walked this path. The colour, non-ascii
and parameter modules here all walked it on every run, with nobody reading
the line they printed.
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

#: One value in the title section and nothing else, so every other tag the
#: template carries -- the picture in the title table among them -- is left
#: to the cleanup pass.
DOCUMENT = """_scriptum_:
  version: 4
  documenttype: docx
  datadir: ./data
_content_:
  - section:title:
      - report:product_name:
          text: A Plain Screw
"""


def build(tmp_path, monkeypatch):
    """The shipped template, typeset with the sparse document above."""
    import Scriptum

    shutil.copy(THIS_DIR / 'template.docx', tmp_path)
    (tmp_path / 'data').mkdir()
    (tmp_path / 'case.yaml').write_text(DOCUMENT, encoding='utf-8')
    monkeypatch.chdir(tmp_path)

    rdf = Scriptum.ReportDataFile('case.yaml')
    document = Scriptum.ManagedDocx('template.docx')
    document.typesetting(rdf)
    document.save('out.docx')
    return docx.Document(tmp_path / 'out.docx')


def test_an_unfilled_tag_in_a_cell_keeps_its_table(tmp_path, monkeypatch):
    """The table stands -- emptied cell and all -- and the tag text is gone."""
    document = build(tmp_path, monkeypatch)

    title = document.tables[0]
    assert (len(title.rows), len(title.columns)) == (1, 2)

    assert 'MainModel' not in title.cell(0, 0).text, 'the tag was not cleaned'
    assert not title.cell(0, 0).text.strip(), 'nothing filled that cell'

    # the cell beside it carries the template's own labels and the one value
    # this document did fill -- which is what makes dropping the table the
    # wrong answer, and proves this was a real generation
    assert 'Designer:' in title.cell(0, 1).text
    assert 'A Plain Screw' in title.cell(0, 1).text


def test_the_cleanup_says_nothing_about_it(tmp_path, monkeypatch, capsys):
    """And it keeps the table without a word.

    Both message shapes are read for: the bare exception this used to print
    and the sharpened one ``DocImageBlockElement.clean`` would print if the
    element ever really could not be dropped.
    """
    build(tmp_path, monkeypatch)
    out = capsys.readouterr().out

    assert 'FAILED' not in out, out
    assert 'could not be dropped' not in out, out
