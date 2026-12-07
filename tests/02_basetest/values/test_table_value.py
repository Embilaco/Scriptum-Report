# tests table values, read from a report document

from pathlib import Path

from _setup_values import *


def test_tables(monkeypatch: MonkeyPatch, tmp_path: Path):
    """A table's caption comes from a modifier -- a string, or ``{from: row1}``
    to read it out of the CSV itself -- and the modifiers are applied before
    the content is first read (see *Tables: applyActions before content*).
    Inside a marker the same fill is an ``add``.
    """

    workdir = tmp_path / "workspace"
    workdir.mkdir()

    ensure_link(DATA_SOURCE, workdir / "data")

    base = workdir / "testTable.yaml"
    base.write_text("\n".join([
        "_scriptum_:",
        "  version: 4",
        "  documenttype: docx",
        "  datadir: ./data",
        "_content_:",
        "  - section:new:",
        "      - table:generic: {file: table1.csv}",
        "      - table:generic: {file: table1.csv, description: {from: row1}}",
        "      - table:generic: {file: table2.csv, description: 'Hello world'}",
        "      - marker:foo:",
        "          - table:generic: {file: table3.csv, description: {from: row1}}",
        "          # not existing",
        "          - table:generic: {file: table4.csv, description: {from: row1}}",
    ]), encoding='utf-8')

    monkeypatch.chdir(workdir)

    rdf = ReportDataFile(str(base))

    assert rdf.errors == []

    tables = [t for t in rdf.tasks if t.target == 'table:generic']
    assert len(tables) == 5
    assert [t.what for t in tables] == ['', '', '', 'add', 'add']
    assert all(t.value.type == 'file' and t.value.subtype == 'table' for t in tables)

    third = next(t for t in tables if t.value.object.filename.endswith('table3.csv'))
    assert third.where == 'marker:foo::1'
    third.value.load()
    csv = third.value.content
    assert csv.caption == 'Speed records of cars'
    assert csv.rows == 4
    assert csv.cols == 5
    assert csv.data[1][1] == 'Thrust SSC'

    described = next(t for t in tables if t.value.object.filename.endswith('table2.csv'))
    described.value.load()
    assert described.value.content.caption == 'Hello world'

    missing = next(t for t in tables if t.value.object.filename.endswith('table4.csv'))
    assert not missing.value.object.exists


def test_an_empty_csv_cell_reads_as_a_blank(monkeypatch: MonkeyPatch, tmp_path: Path):
    """Decided 2026-08-25: an empty cell -- written empty, or missing from a
    short row -- reads as a single blank, so the table fill really overwrites
    a template cell instead of letting its sample text show through (which is
    exactly what the tables case's in-content blueprint used to pin)."""

    workdir = tmp_path / "workspace"
    workdir.mkdir()
    (workdir / "data").mkdir()
    (workdir / "data" / "holes.csv").write_text(
        "a;;c\nshort\nx;y;z\n", encoding='utf-8')

    base = workdir / "holes.yaml"
    base.write_text("\n".join([
        "_scriptum_:",
        "  version: 4",
        "  documenttype: docx",
        "  datadir: ./data",
        "_content_:",
        "  - section:new:",
        "      - table:generic: {file: holes.csv}",
    ]), encoding='utf-8')

    monkeypatch.chdir(workdir)
    rdf = ReportDataFile(str(base))
    task = next(t for t in rdf.tasks if t.target == 'table:generic')
    task.value.load()

    assert task.value.content.data == [
        ['a', ' ', 'c'],
        ['short', ' ', ' '],
        ['x', 'y', 'z']]


def test_a_table_is_written_the_way_the_document_asks(monkeypatch: MonkeyPatch,
                                                      tmp_path: Path):
    """``format`` beside the file decides how that one table's numbers are
    written, in place of the ``floatformat`` setting.

    One spec for every table in a report is what this closes: a column of
    masses and a column of counts do not want the same one. A cell that is no
    number is untouched, and one that reads as an int stays an int -- only the
    float branch formats.
    """
    workdir = tmp_path / "workspace"
    workdir.mkdir()

    ensure_link(DATA_SOURCE, workdir / "data")

    base = workdir / "testTableFormat.yaml"
    base.write_text("\n".join([
        "_scriptum_:",
        "  version: 4",
        "  documenttype: docx",
        "  datadir: ./data",
        "  floatformat: '.1f'",
        "_content_:",
        "  - section:new:",
        "      - table:own: {file: table1.csv, format: '.3f'}",
        "      - table:setting: {file: table1.csv}",
    ]), encoding='utf-8')

    monkeypatch.chdir(workdir)

    rdf = ReportDataFile(str(base))

    assert rdf.errors == []

    own = next(t for t in rdf.tasks if t.target == 'table:own')
    setting = next(t for t in rdf.tasks if t.target == 'table:setting')
    own.value.load()
    setting.value.load()

    # row 0 is the caption line of table1.csv, row 1 its header
    assert own.value.content.data[2] == [1, '0.300', 'mm']
    assert setting.value.content.data[2] == [1, '0.3', 'mm']


#: Four columns that want four different formats, which is the whole case for
#: deciding one per column: a mass, a count, a share and a quantity so small
#: that the default spec writes it as zero.
WIDE_CSV = [
    "Part;Mass;Count;Share;Tiny",
    "bracket;4.0386641E-03;12474;0.875;1.2e-07",
    "screw;1.5;8;0.5;3.4e-07",
    "n/a;n/a;0;0.125;5.6e-07",
]


def test_auto_gives_every_column_the_format_it_asks_for(monkeypatch: MonkeyPatch,
                                                        tmp_path: Path):
    """``format: auto`` reads the column and writes what the data says.

    The decimals are the most any cell of that column needs to come out as it
    was written, so nothing invents precision the file never carried and the
    column still aligns -- and where the cap cannot show a value at all the
    column goes to e-notation, because the ``7.4f`` default wrote that whole
    column as `` 0.0000``. An int stays an int, text stays text.
    """
    workdir = tmp_path / "workspace"
    workdir.mkdir()
    (workdir / "wide.csv").write_text("\n".join(WIDE_CSV), encoding='utf-8')

    base = workdir / "testAuto.yaml"
    base.write_text("\n".join([
        "_scriptum_:",
        "  version: 4",
        "  documenttype: docx",
        "  datadir: .",
        "_content_:",
        "  - section:new:",
        "      - table:auto: {file: wide.csv, format: auto}",
        "      - table:default: {file: wide.csv}",
    ]), encoding='utf-8')

    monkeypatch.chdir(workdir)

    rdf = ReportDataFile(str(base))

    assert rdf.errors == []

    auto = next(t for t in rdf.tasks if t.target == 'table:auto')
    default = next(t for t in rdf.tasks if t.target == 'table:default')
    auto.value.load()
    default.value.load()

    assert auto.value.content.data[1:] == [
        ['bracket', '0.004039', 12474, '0.875', '1.200e-07'],
        ['screw', '1.500000', 8, '0.500', '3.400e-07'],
        ['n/a', 'n/a', 0, '0.125', '5.600e-07'],
    ]
    # the one spec for everything, which is what `auto` is for: four
    # significant digits of the mass gone, and the last column all zeros
    assert default.value.content.data[1] == [
        'bracket', ' 0.0040', 12474, ' 0.8750', ' 0.0000']
