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

    document = write(
        tmp_path,
        "namevalue.yaml",
        """_scriptum_:
  version: 4
  documenttype: docx
_content_:
  - section:parameters:
      - position: {parfile: basic.nv, parameter: Modified}
""",
    )

    nv_path = write(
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
    document = write(
        tmp_path,
        "missing.yaml",
        """_scriptum_:
  version: 4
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
