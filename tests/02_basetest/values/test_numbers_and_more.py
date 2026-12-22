# tests integers and floats, read from a report document

from pathlib import Path

from _setup_values import *


def test_number_formats(monkeypatch: MonkeyPatch, tmp_path: Path):
    """A YAML integer is an int, a YAML float a float rendered with the
    configured ``floatformat``."""

    workdir = tmp_path / "workspace"
    workdir.mkdir()

    ensure_link(DATA_SOURCE, workdir / "data")

    base = workdir / "testCounters.yaml"
    base.write_text(
        "\n".join(
            [
                "# test report input",
                "_scriptum_:",
                "  version: 5",
                "  documenttype: docx",
                "  datadir: ./data",
                "# test floats and ints",
                "_content_:",
                "  - section:intro:",
                "      - value:count: 42",
                "      - mypi:pi: 3.141",
            ]
        ),
        encoding="utf-8",
    )

    monkeypatch.chdir(workdir)

    rdf = ReportDataFile(str(base))

    assert rdf.errors == [], f"Asserion failed: {rdf.errors}"

    contents = {}
    for task in rdf.tasks:
        task.value.load()
        if task.target:
            contents[task.target] = (task.value.type, task.value.content)

    assert contents == {
        "value:count": ("int", "42"),
        "mypi:pi": ("float", "3.141"),  # .6g, the default
    }


def test_a_float_literal_can_have_its_format_chosen_for_it(
    monkeypatch: MonkeyPatch, tmp_path: Path
):
    """``floatformat: auto`` writes a float the way the document wrote it.

    The setting takes the word too, so a report can have the precision of
    its own numbers kept without a `format` on every value: `3.141` is
    `3.141` where `7.4f` makes it ` 3.1410`, and a number too small for six
    places goes to e-notation rather than coming out as zero.
    """
    base = tmp_path / "testAutoFloats.yaml"
    base.write_text(
        "\n".join(
            [
                "_scriptum_:",
                "  version: 5",
                "  documenttype: docx",
                "  floatformat: auto",
                "_content_:",
                "  - section:intro:",
                "      - value:count: 42",
                "      - mypi:pi: 3.141",
                "      - tiny:mass: 0.0000012",
            ]
        ),
        encoding="utf-8",
    )

    monkeypatch.chdir(tmp_path)

    rdf = ReportDataFile(str(base))

    assert rdf.errors == [], f"Assertion failed: {rdf.errors}"

    contents = {}
    for task in rdf.tasks:
        task.value.load()
        if task.target:
            contents[task.target] = (task.value.type, task.value.content)

    assert contents == {
        "value:count": ("int", "42"),
        "mypi:pi": ("float", "3.141"),
        "tiny:mass": ("float", "1.200e-06"),
    }
