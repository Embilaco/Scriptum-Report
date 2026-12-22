from datetime import datetime

from _setup_parameter import *

from Scriptum.rdf.settings import SETTINGS  # pyright: ignore[reportMissingImports]
from Scriptum.rdf.values.namevalues_value import (  # pyright: ignore[reportMissingImports]
    NameValue,
    NameValueReader,
    strToTime,
)

#: The ``Modified`` stamp written into the .nv fixture below, and the instant
#: it stands for: 2019-08-28 12:44:25 UTC, which is 14:44:25 in CEST.
MODIFIED = 1566996265


def test_parameter_case1(tmp_path) -> None:
    """Timestamp-like entries in *.nv files are converted using ``strToTime``.

    In two halves, because only one of them reads the same on every machine.
    """

    write(
        tmp_path,
        "namevalue.yaml",
        """_scriptum_:
  version: 5
  documenttype: docx
_content_:
  - section:parameters:
      - position: {parfile: basic.nv, parameter: Modified}
""",
    )

    write(
        tmp_path,
        "basic.nv",
        """Title:WhatEver-F1
CreatedFrom:Variant B
Revision: 0815
FileIsOpen:0
Modified:1566996265000
this is a long text:'abc
def
geh
ijk'
""",
    )

    os.chdir(tmp_path)

    rdf = ReportDataFile("namevalue.yaml")

    task = next(t for t in rdf.tasks if t.target == "position")
    task.value.load()

    # The *instant* is absolute, and is pinned as one: thirteen digits are
    # milliseconds, and the datetime that comes back stands for exactly that
    # second, wherever the clock is set.
    assert strToTime(f"{MODIFIED}000").timestamp() == MODIFIED

    # The *rendering* is naive local time by decision -- `now` is the local
    # clock, a timestamp is converted to it, and no time zone is ever
    # attached (DateValue, docs/rdf.md). So the text depends on where the
    # report is built: 14:44:25 in CEST, 12:44:25 on a UTC runner. Asserting
    # either one pins the author's machine, which is what this line did until
    # the first CI run said so. What holds everywhere is that the fill
    # rendered *that* instant with datetimeformat, whose default is ISO 8601
    # (it was '%c': 'Wed Aug 28 14:44:25 2019').
    expected = datetime.fromtimestamp(MODIFIED).strftime("%Y-%m-%d %H:%M:%S")
    assert task.value.content == expected, f"value not correct: {task.value.content}"


def test_a_reader_whose_file_is_not_there_is_still_a_reader(tmp_path) -> None:
    """``NameValueReader`` left half of itself unbuilt when the file was gone.

    Only the ``exists`` flag was set in that branch, so the object had no
    ``parsed`` at all and the first read of it raised
    ``AttributeError: 'NameValueReader' object has no attribute 'parsed'``.
    An empty reader is the honest answer: there is nothing in a file that is
    not there.
    """
    os.chdir(tmp_path)
    reader = NameValueReader(NameValue("gone.nv", False, SETTINGS(), "Title"))

    assert reader.exists is False
    assert reader.parsed == {}
    assert reader.unparsed == {}


def test_a_parameter_from_a_file_that_is_not_there_says_so(tmp_path) -> None:
    """The value answers with the note instead of ending the run.

    A missing parameter was already reported this way -- ``Not found: 'X'``
    -- while a missing *file* raised, and the run stopped at the first
    document that asked for one (the pptx marker route) or wrote nothing at
    all (``Value.load()`` calls ``hasattr(object, 'content')``, which a
    raising property answers with False, so the value quietly became '').
    The wording is the one ``Value.words()`` and the Word fill already use
    for the same situation.
    """
    write(
        tmp_path,
        "missing.yaml",
        """_scriptum_:
  version: 5
  documenttype: docx
_content_:
  - section:parameters:
      - position: {parfile: gone.nv, parameter: Title}
""",
    )
    os.chdir(tmp_path)

    rdf = ReportDataFile("missing.yaml")
    task = next(t for t in rdf.tasks if t.target == "position")

    assert "file 'gone.nv' not found" in str(task.value.object.content)
    assert "file 'gone.nv' not found" in str(task.value.load())
    assert task.value.words() == task.value.object.content, (
        "one situation, one sentence, whichever route writes it"
    )
    assert "parameter 'Title'" in task.value.object.missing()


# ------------------------------------------------- what "empty" means


EMPTY_CASES = """_scriptum_:
  version: 5
  documenttype: docx
_content_:
  - section:parameters:
      - empty: {parfile: run.nv, parameter: Comment}
      - blanks: {parfile: run.nv, parameter: Padding}
      - missing: {parfile: run.nv, parameter: Nowhere}
      - noname: {parfile: run.nv, parameter: ''}
      - blankname: {parfile: run.nv, parameter: '   '}
      - nofile: {parfile: gone.nv, parameter: Title}
"""

#: the file holds an empty value, a value of blanks, and a line without a name
EMPTY_FILE = "Title:Hello\nComment:\nPadding:   \n:nameless\n"


@pytest.fixture
def empty_cases(tmp_path):
    write(tmp_path, "empty.yaml", EMPTY_CASES)
    write(tmp_path, "run.nv", EMPTY_FILE)
    os.chdir(tmp_path)
    rdf = ReportDataFile("empty.yaml")
    return rdf, {t.target: t for t in rdf.tasks if t.target}


@pytest.mark.parametrize(
    "target, written, state",
    [
        # (i) there, and empty: written as empty, and there to a condition
        ("empty", "", "found"),
        ("blanks", "", "found"),  # the blanks around a value are not content
        # (ii) a name the file does not hold
        ("missing", "Not found: 'Nowhere'", "noparameter"),
        # (iii) an empty name names nothing -- not the nameless line
        ("noname", "Not found: ''", "noparameter"),
        ("blankname", "Not found: '   '", "noparameter"),
        # (iv) no file
        ("nofile", "file 'gone.nv' not found", "nofile"),
    ],
)
def test_empty_is_not_missing(empty_cases, target, written, state) -> None:
    """The four cases of docs/rdf.md, *Parameter files*: an empty value is a
    value, an empty name is no name, and none of it stops the run."""
    _, tasks = empty_cases
    value = tasks[target].value
    value.load()

    assert value.content == written
    assert value.words() == value.content
    assert value.object.lookup()[0] == state


def test_no_view_of_a_parameter_raises(empty_cases) -> None:
    """``NameValue.__repr__`` returned None for an empty ``parameter``, so
    printing the task or ``ReportDataFile.inspect()`` -- the debug view the
    notebooks print -- raised ``TypeError: __repr__ returned non-string``."""
    rdf, tasks = empty_cases

    for task in tasks.values():
        assert "parameter to look for:" in repr(task.value.object)
        assert isinstance(repr(task), str)
        assert str(task.value) == ""  # a file-backed value never leaks a name
    assert "parameter to look for: ''" in str(rdf.inspect())


def test_the_blanks_around_a_value_are_not_part_of_it(tmp_path) -> None:
    """``Title: Hello`` is ``Hello``, like ``Title:Hello``. The reader kept
    everything after the separator, so a fill wrote a leading blank and a
    condition compared ``' Hello'`` with ``'Hello'``. And a blank before a
    quote, ``A: 'abc'``, failed the quote test and opened a multi-line
    value that took every following line of the file into it."""
    from Scriptum.rdf.values.namevalues_value import _readRawNVfile

    write(tmp_path, "run.nv", "Title: Hello  \nA: 'abc'\nB:next\nC: 'x\ny'\n")

    assert _readRawNVfile(str(tmp_path / "run.nv")) == [
        ("Title", "Hello"),
        ("A", "abc"),
        ("B", "next"),
        ("C", "x\ny"),
    ]


@pytest.mark.parametrize(
    "written, said",
    [
        ("'abc'", "abc"),
        ("  'abc'  ", "abc"),
        ("''", ""),
        ("' abc '", " abc "),  # blanks inside the quotes are the author's
        ("don't", "don't"),  # a quote inside opens nothing
        ("the dogs'", "the dogs'"),
        ("'it's'", "it's"),  # the outer two go, the inner one is text
        ("'a' or 'b'", "a' or 'b"),  # the same rule
        ('"abc"', '"abc"'),  # only the single quote is a quote here
        ('"123456789"', '"123456789"'),
    ],
)
def test_the_quotes_around_a_one_line_value_are_not_part_of_it(
    tmp_path, written, said
) -> None:
    """A value quoted over several lines always lost its quotes, one quoted on
    a single line kept them (decided 2026-12-22: it loses them too). The line
    after it is read as a line of its own -- an apostrophe in ``don't`` used
    to open a multi-line value and take the rest of the file into it."""
    from Scriptum.rdf.values.namevalues_value import _readRawNVfile

    write(tmp_path, "run.nv", f"A:{written}\nB:next\n")

    assert _readRawNVfile(str(tmp_path / "run.nv")) == [("A", said), ("B", "next")]


def test_a_quoted_parameter_reads_like_an_unquoted_one(tmp_path) -> None:
    """Once the quotes are off, the value is typed as any other: a fill writes
    the number the file wrote, and a condition is asked about the same text."""
    write(
        tmp_path,
        "quoted.yaml",
        """_scriptum_:
  version: 5
  documenttype: docx
_content_:
  - section:parameters:
      - mass: {parfile: run.nv, parameter: Mass, format: '.1f'}
      - status: {parfile: run.nv, parameter: Status}
""",
    )
    write(tmp_path, "run.nv", "Mass:'4.03'\nStatus:'done'\n")
    os.chdir(tmp_path)
    tasks = {t.target: t for t in ReportDataFile("quoted.yaml").tasks if t.target}

    assert tasks["mass"].value.object.content == "4.0"
    assert tasks["status"].value.object.content == "done"
    assert tasks["status"].value.object.lookup() == ("found", "done")


@pytest.mark.parametrize(
    "text, value",
    [
        ("A:'one\ntwo: 2\nthree'\n", "one\ntwo: 2\nthree"),
        ("A: 'one\nit's two'  \n", "one\nit's two"),
        ("A:'\none\n'\n", "\none\n"),
    ],
)
def test_a_value_over_several_lines_starts_and_ends_with_a_quote(
    tmp_path, text, value
) -> None:
    from Scriptum.rdf.values.namevalues_value import _readRawNVfile

    write(tmp_path, "run.nv", text + "B:next\n")

    assert _readRawNVfile(str(tmp_path / "run.nv")) == [("A", value), ("B", "next")]


UNCLOSED = """_scriptum_:
  version: 5
  documenttype: docx
_content_:
  - section:parameters:
      - open: {parfile: run.nv, parameter: Open Value}
      - next: {parfile: run.nv, parameter: Next}
      - serial: {parfile: run.nv, parameter: Serial}
"""


def test_a_quote_that_is_never_closed_is_warned_about(tmp_path, capsys) -> None:
    """The value stays as written and takes no other line with it; the run
    says so once, and only for the parameter that has the problem."""
    write(tmp_path, "open.yaml", UNCLOSED)
    write(tmp_path, "run.nv", 'Open Value:\'abc\nNext:x\nSerial:"123456789"\n')
    os.chdir(tmp_path)
    tasks = {t.target: t for t in ReportDataFile("open.yaml").tasks if t.target}

    said = {name: task.value.object.content for name, task in tasks.items()}
    assert said == {"open": "'abc", "next": "x", "serial": '"123456789"'}
    assert tasks["open"].value.object.content == "'abc"  # read again

    warnings = [w for w in capsys.readouterr().out.splitlines() if "WARNING" in w]
    assert len(warnings) == 1
    assert "'Open Value'" in warnings[0] and "line 1" in warnings[0]


def test_of_a_name_written_twice_only_the_last_can_be_unclosed(tmp_path) -> None:
    write(tmp_path, "open.yaml", UNCLOSED)
    write(tmp_path, "run.nv", "Open Value:'abc\nopenvalue:fine\n")
    os.chdir(tmp_path)
    tasks = {t.target: t for t in ReportDataFile("open.yaml").tasks if t.target}

    assert tasks["open"].value.object.content == "fine"
    assert tasks["open"].value.object.unclosed() is None
