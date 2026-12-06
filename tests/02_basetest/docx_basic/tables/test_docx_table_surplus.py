"""A template table bigger than the CSV keeps its cells and loses their words.

``resizeTable`` grows a table to the data and cannot shrink it, so a template
table wider or taller than its CSV keeps the surplus cells -- and kept the
sample text in them, because the fill walked every cell and swallowed the
``IndexError`` for the ones the data does not reach. ``Filled from CSV`` and
``overwritten`` therefore shipped in the finished document, in a cell no
author ever sees in the report they proof-read.

The surplus cells are now emptied where they stand. Emptied, not deleted:
rows and columns a template draws are part of its design. And emptied by
taking the words out of the runs rather than through ``cell.text = ''``,
whose setter drops the paragraph and run properties with them -- the
formatting the template keeps there is what the role-cell work still to come
builds on.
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

#: two rows, two columns -- narrower than every table template in the fixture
SMALL_CSV = 'A;B\n1;2\n'

#: the shipped template's ``table:orange`` is 2x3 and carries sample text in
#: its first row, which is what makes a surplus column observable
DOCUMENT = """_scriptum_:
  version: 4
  documenttype: docx
  datadir: ./data
_content_:
  - section:title:
      - table:orange: {file: small.csv, description: a narrow table}
"""

#: the same CSV as a value, for a table built in the test
VALUE_ONLY = """_scriptum_:
  version: 4
  documenttype: docx
  datadir: ./data
_content_:
  - section:title:
      - table:sample: {file: small.csv}
"""


def workspace(tmp_path, monkeypatch, document, name):
    (tmp_path / 'data').mkdir(exist_ok=True)
    (tmp_path / 'data' / 'small.csv').write_text(SMALL_CSV, encoding='utf-8')
    (tmp_path / name).write_text(document, encoding='utf-8')
    monkeypatch.chdir(tmp_path)


def test_a_template_column_the_csv_does_not_reach_is_emptied(tmp_path,
                                                             monkeypatch):
    """Through the whole chain: the third column of a 2x3 template."""
    import Scriptum

    shutil.copy(THIS_DIR / 'template.docx', tmp_path)
    workspace(tmp_path, monkeypatch, DOCUMENT, 'case.yaml')

    rdf = Scriptum.ReportDataFile('case.yaml')
    document = Scriptum.ManagedDocx('template.docx', rdf)
    document.typesetting(rdf)
    document.save('out.docx')

    tables = docx.Document('out.docx').tables
    filled = [table for table in tables
              if table.cell(0, 0).text.strip() == 'A']
    assert len(filled) == 1, [t.cell(0, 0).text for t in tables]
    table = filled[0]

    assert (len(table.rows), len(table.columns)) == (2, 3)
    assert [[cell.text.strip() for cell in row.cells] for row in table.rows] \
        == [['A', 'B', ''], ['1', '2', '']]


def table_value(tmp_path, monkeypatch):
    """The real value a document builds for ``small.csv``."""
    workspace(tmp_path, monkeypatch, VALUE_ONLY, 'value.yaml')

    rdf = ReportDataFile('value.yaml')
    task = next(task for task in rdf.tasks if task.target == 'table:sample')
    return task.value.object


def test_surplus_rows_and_columns_keep_their_formatting(tmp_path, monkeypatch):
    """A 4x3 template against a 2x2 CSV: four rows stand, two carry data.

    The cell the data does not reach keeps its run, and the run its
    properties, which is the whole reason for not writing ``cell.text = ''``.
    """
    from Scriptum._docx.tables import DocTableElement

    value = table_value(tmp_path, monkeypatch)

    table = docx.Document().add_table(rows=4, cols=3)
    for i in range(4):
        for j in range(3):
            run = table.cell(i, j).paragraphs[0].add_run(f'sample{i}{j}')
            run.bold = True

    value.fill(DocTableElement(table))

    assert (len(table.rows), len(table.columns)) == (4, 3)
    assert [[cell.text for cell in row.cells] for row in table.rows] == [
        ['A', 'B', ''],
        ['1', '2', ''],
        ['', '', ''],
        ['', '', ''],
    ]

    for position in ((0, 2), (3, 0), (3, 2)):
        paragraph = table.cell(*position).paragraphs[0]
        assert paragraph.runs, f'cell{position} lost its run'
        assert paragraph.runs[0].bold is True, f'cell{position} lost its font'


def test_a_template_smaller_than_the_csv_still_grows(tmp_path, monkeypatch):
    """The other direction is unchanged: the table grows to the data."""
    from Scriptum._docx.tables import DocTableElement

    value = table_value(tmp_path, monkeypatch)

    table = docx.Document().add_table(rows=1, cols=1)
    table.cell(0, 0).paragraphs[0].add_run('sample00')

    value.fill(DocTableElement(table))

    assert [[cell.text for cell in row.cells] for row in table.rows] == [
        ['A', 'B'], ['1', '2']]
