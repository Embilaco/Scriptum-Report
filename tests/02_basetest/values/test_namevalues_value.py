"""Tests for :mod:`rdf.values.namevalues_value`, through a report document."""

from datetime import datetime

from _setup_values import *

from Scriptum.rdf.values.namevalues_value import NameValueReader, strToTime  # pyright: ignore[reportMissingImports]


# pytest fixture: injected by argument name -- each test that takes a
# 'workspace' parameter gets a fresh directory under pytest's per-test tmp_path.
@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    workdir = tmp_path / "workspace"
    workdir.mkdir()
    ensure_link(DATA_SOURCE, workdir / "data")
    return workdir


def _write_document(path: Path, settings: list[str], fills: list[str]) -> Path:
    """A document with ``section:parameters`` holding the given fills."""
    path.write_text(
        "\n".join(
            ["_scriptum_:", "  version: 5", "  documenttype: docx", "  datadir: ."]
            + [f"  {line}" for line in settings]
            + ["_content_:", "  - section:parameters:"]
            + [f"      - {line}" for line in fills]
        ),
        encoding="utf-8",
    )
    return path


def _create_nv_file(directory: Path, name: str) -> Path:
    nv_path = directory / name
    nv_path.write_text(
        "\n".join(
            [
                "CreatedNine:123456789",
                "CreatedTen:1234567890",
                "CreatedMilli:1234567890000",
                "PlainText:Hello World",
            ]
        )
    )
    return nv_path


def test_namevalue_parses_timestamp_fields(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """Timestamp-like entries in *.nv files are converted using ``strToTime``."""

    _create_nv_file(workspace, "params.nv")
    monkeypatch.chdir(workspace)
    document = _write_document(
        workspace / "namevalue.yaml",
        ["nvseparator: ':'", "datetimeformat: '%Y-%m-%d %H:%M:%S'"],
        [
            "nv:nine: {parfile: params.nv, parameter: CreatedNine}",
            "nv:ten: {parfile: params.nv, parameter: CreatedTen}",
            "nv:milli: {parfile: params.nv, parameter: CreatedMilli}",
        ],
    )

    rdf = ReportDataFile(str(document))
    tasks = {task.target: task for task in rdf.tasks if task.target.startswith("nv:")}
    assert all(task.value.type == "parfile" for task in tasks.values())
    readers = {
        target: NameValueReader(task.value.object) for target, task in tasks.items()
    }

    expected_nine = datetime.fromtimestamp(123456789).strftime("%Y-%m-%d %H:%M:%S")
    expected_ten = datetime.fromtimestamp(1234567890).strftime("%Y-%m-%d %H:%M:%S")
    expected_milli = datetime.fromtimestamp(1234567890).strftime("%Y-%m-%d %H:%M:%S")

    assert readers["nv:nine"]["CreatedNine"] == expected_nine
    assert readers["nv:ten"]["CreatedTen"] == expected_ten
    assert readers["nv:milli"]["CreatedMilli"] == expected_milli


def test_namevalue_missing_file_falls_back_to_message(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """Missing ``*.nv`` files do not crash and expose a helpful placeholder."""

    monkeypatch.chdir(workspace)
    document = _write_document(
        workspace / "missing_nv.yaml",
        [],
        ["nv:missing: {parfile: missing.nv, parameter: Foo}"],
    )

    rdf = ReportDataFile(str(document))
    task = next(t for t in rdf.tasks if t.target == "nv:missing")
    reader = NameValueReader(task.value.object)

    assert not reader.exists
    assert "missing.nv" in str(task.value.object)


def test_nonascii_parameter_values_read_verbatim(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """Umlauts, accents and symbols in a parameter file arrive unchanged --
    the file is read as UTF-8 like every other file-backed value (decided on
    the values board; the platform-default read dropped or mangled them)."""
    (workspace / "unicode.nv").write_text(
        "Notes:Größe äöü ß ✓ 100 €\n", encoding="utf-8"
    )
    monkeypatch.chdir(workspace)
    document = _write_document(
        workspace / "namevalue.yaml",
        ["nvseparator: ':'"],
        ["nv:notes: {parfile: unicode.nv, parameter: Notes}"],
    )

    rdf = ReportDataFile(str(document))
    task = next(t for t in rdf.tasks if t.target == "nv:notes")
    reader = NameValueReader(task.value.object)

    assert reader["Notes"] == "Größe äöü ß ✓ 100 €"


@pytest.mark.parametrize(
    "timestamp, expected",
    [
        ("1566995546", datetime.fromtimestamp(1566995546)),
        ("1566995546000", datetime.fromtimestamp(1566995546)),
        ("123456789", datetime.fromtimestamp(123456789)),
        ("12345", None),
        ("", None),
    ],
)
def test_strtotime_edge_cases(timestamp: str, expected: datetime | None) -> None:
    """``strToTime`` gracefully handles edge lengths and invalid input."""

    result = strToTime(timestamp)
    if expected is None:
        assert result is None
    else:
        assert result == expected


#: Two keys the reader casts -- ``numberof…`` to an int, ``wallclocktime…``
#: to a float -- once with a value the cast reads and once with one it cannot.
JOB_DIAGNOSTICS = [
    "Number of Elements_JobDiagnosticSummary_1:4047",
    "Wall Clock Time_JobDiagnosticSummary_1:12.5",
    "Number of Items:n/a",
    "Wall Clock Time Solver:10 s",
    "PlainText:Hello World",
]


def test_a_job_diagnostic_the_cast_cannot_read_stays_text(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """``Number of …:n/a`` and ``Wall Clock Time …:10 s`` are text.

    The two casts were bare, and the reader is built once per file: a single
    such line raised ``ValueError`` for *every* parameter a document took
    from that file, the plain text ones included -- where a missing file or
    a missing parameter only ever put a message into the document.
    """
    (workspace / "job.nv").write_text("\n".join(JOB_DIAGNOSTICS), encoding="utf-8")
    monkeypatch.chdir(workspace)
    document = _write_document(
        workspace / "namevalue.yaml",
        [],
        [
            "nv:plain: {parfile: job.nv, parameter: PlainText}",
            "nv:items: {parfile: job.nv, parameter: Number of Items}",
        ],
    )

    rdf = ReportDataFile(str(document))
    tasks = {task.target: task for task in rdf.tasks if task.target.startswith("nv:")}
    reader = NameValueReader(tasks["nv:plain"].value.object)

    assert reader["Number of Items"] == "n/a"
    assert reader["Wall Clock Time Solver"] == "10 s"
    # the fills of the document read through, the unrelated one included
    assert tasks["nv:plain"].value.load() == "Hello World"
    assert tasks["nv:items"].value.load() == "n/a"


def test_a_job_diagnostic_the_cast_reads_is_still_typed(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """What the cast can read keeps its type, and is still found without the
    ``_JobDiagnosticSummary_1`` suffix the platform appends to the name."""
    (workspace / "job.nv").write_text("\n".join(JOB_DIAGNOSTICS), encoding="utf-8")
    monkeypatch.chdir(workspace)
    document = _write_document(
        workspace / "namevalue.yaml",
        [],
        ["nv:elements: {parfile: job.nv, parameter: Number of Elements}"],
    )

    rdf = ReportDataFile(str(document))
    task = next(t for t in rdf.tasks if t.target == "nv:elements")
    reader = NameValueReader(task.value.object)

    assert reader["Number of Elements"] == 4047
    assert isinstance(reader["Number of Elements"], int)
    assert reader["Wall Clock Time"] == 12.5
    # the reader keeps the type it read; the document says what the file
    # said, which for a count is the same digits
    assert task.value.load() == "4047"


#: One file carrying three kinds of number at once, which is the reason a
#: format belongs to the fill rather than to the file.
MIXED_NUMBERS = [
    "Mass:4.0386641E-03",
    "Number of Nodes:12474",
    "Title:A Model",
]


def test_a_parameter_is_written_the_way_the_document_asks(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """``format`` beside a parameter decides how that one number is written.

    The reader types what it reads, so ``Mass`` arrives a float and was
    written as Python writes one -- ``0.0040386641``, eleven digits of a
    measurement nobody asked that precision of. A parameter with no format
    of its own says what its file said instead, and ``floatformat`` is
    still deliberately not read here: this document sets it to ``7.4f``,
    which would write that mass `` 0.0040``, and one spec cannot suit a
    mass, a count and a wall-clock time at once. Text is untouched whatever
    the format says, a name having nothing to format.
    """
    (workspace / "job.nv").write_text("\n".join(MIXED_NUMBERS), encoding="utf-8")
    monkeypatch.chdir(workspace)
    document = _write_document(
        workspace / "namevalue.yaml",
        ["floatformat: '7.4f'"],
        [
            "nv:mass: {parfile: job.nv, parameter: Mass, format: '.3e'}",
            "nv:rounded: {parfile: job.nv, parameter: Mass, format: '.4g'}",
            "nv:plain: {parfile: job.nv, parameter: Mass}",
            "nv:nodes: {parfile: job.nv, parameter: Number of Nodes, format: '.3e'}",
            "nv:title: {parfile: job.nv, parameter: Title, format: '.3e'}",
        ],
    )

    rdf = ReportDataFile(str(document))
    assert rdf.errors == []
    written = {
        t.target: t.value.load() for t in rdf.tasks if t.target.startswith("nv:")
    }

    assert written["nv:mass"] == "4.039e-03"
    assert written["nv:rounded"] == "0.004039"
    assert written["nv:nodes"] == "1.247e+04"
    assert written["nv:title"] == "A Model"
    assert written["nv:plain"] == "4.0386641E-03"


def test_a_parameter_can_have_its_format_chosen_for_it(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """``format: auto`` keeps what the file wrote, to six places.

    Which is the answer to the complaint that started this: a measurement
    written ``4.0386641E-03`` reached the document as eleven digits, and a
    spec per parameter is only worth writing where the default is wrong. A
    whole number stays whole, and text is text whatever the format says.
    """
    (workspace / "job.nv").write_text("\n".join(MIXED_NUMBERS), encoding="utf-8")
    monkeypatch.chdir(workspace)
    document = _write_document(
        workspace / "namevalue.yaml",
        [],
        [
            "nv:mass: {parfile: job.nv, parameter: Mass, format: auto}",
            "nv:nodes: {parfile: job.nv, parameter: Number of Nodes, format: AUTO}",
            "nv:title: {parfile: job.nv, parameter: Title, format: auto}",
        ],
    )

    rdf = ReportDataFile(str(document))
    assert rdf.errors == []
    written = {
        t.target: t.value.load() for t in rdf.tasks if t.target.startswith("nv:")
    }

    assert written["nv:mass"] == "0.004039"
    assert written["nv:nodes"] == "12474"
    assert written["nv:title"] == "A Model"


#: Four numbers whose written form is not how Python writes one.
AS_WRITTEN = [
    "Mass:4.0386641E-03",
    "Share:0.8713000",
    "Tiny:6.e-13",
    "Nodes:12474",
]


def test_a_parameter_stands_as_the_file_wrote_it(
    monkeypatch: pytest.MonkeyPatch, workspace: Path
) -> None:
    """With no ``format`` asked for, the file's own text is what the document
    says: the precision the file's author meant.

    The reader types what it reads, and until 2026-12-07 what it typed was
    written the way Python writes a float -- ``4.0386641E-03`` came out
    ``0.0040386641``, ``0.8713000`` lost the zeros its author wrote to say how
    far the measurement is trusted, and ``6.e-13`` came out ``6e-13``. None of
    that is the file's text, and nothing in the document asked for any of it.
    ``floatformat`` is set here to a spec that would rewrite all four, and
    does not reach a parameter.
    """
    (workspace / "job.nv").write_text("\n".join(AS_WRITTEN), encoding="utf-8")
    monkeypatch.chdir(workspace)
    document = _write_document(
        workspace / "namevalue.yaml",
        ["floatformat: '.3f'"],
        [
            "nv:mass: {parfile: job.nv, parameter: Mass}",
            "nv:share: {parfile: job.nv, parameter: Share}",
            "nv:tiny: {parfile: job.nv, parameter: Tiny}",
            "nv:nodes: {parfile: job.nv, parameter: Nodes}",
        ],
    )

    rdf = ReportDataFile(str(document))
    assert rdf.errors == []
    written = {
        t.target: t.value.load() for t in rdf.tasks if t.target.startswith("nv:")
    }

    assert written == {
        "nv:mass": "4.0386641E-03",
        "nv:share": "0.8713000",
        "nv:tiny": "6.e-13",
        "nv:nodes": "12474",
    }
