#
# part of:
#   S C R I P T U M
#
"""``Value.words()``: what a value says where words are wanted.

A modifier that names no value class of its own carries words -- a
``description`` on a picture or a table, a placeholder of a text block
(docs/rdf.md, *What a modifier carries*). Every consumer wrote ``str()`` of
it, and ``str()`` of a file-backed value is ``''`` by design, so a filename
never leaks into a document: a caption taken from a text file or from a
parameter file therefore came out empty, without a word in the log. The
loader had read it correctly all along; these tests pin what the value then
says, one layer below the back ends that write it.
"""

from _setup_values import *

HEAD = """_scriptum_:
  version: 5
  documenttype: pptx
  datadir: ./data
_content_:
  - TitleContent:
      - marker:content:
          - image:generic: {file: screw.png, description: %s}
"""

#: a modifier as the document writes it, and the words it carries
WORDS = [
    ("a literal", "a literal"),
    ("{text: explicit text}", "explicit text"),
    ("42", "42"),
    ("{date: 2022-12-15, format: '%Y-%m-%d'}", "2022-12-15"),
    ("{file: caption.txt}", "words from a file"),
    ("{parfile: model.nv, parameter: Solver}", "FESolver 2026"),
    ("{parfile: model.nv, parameter: NPoints}", "12474"),  # typed as int
    ("{parfile: model.nv, parameter: Nope}", "Not found: 'Nope'"),
]


def modifier(tmp_path, monkeypatch, written):
    (tmp_path / "data").mkdir()
    ensure_link(DATA_SOURCE / "screw.png", tmp_path / "data" / "screw.png")
    (tmp_path / "data" / "caption.txt").write_text(
        "words from a file", encoding="utf-8"
    )
    (tmp_path / "data" / "model.nv").write_text(
        "Solver:FESolver 2026\nNPoints:12474\n", encoding="utf-8"
    )
    (tmp_path / "case.yaml").write_text(HEAD % written, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    rdf = ReportDataFile("case.yaml")
    task = next(t for t in rdf.tasks if t.target == "image:generic")
    return task.actions["description"]


@pytest.mark.parametrize("written, words", WORDS)
def test_a_modifier_says_its_words(written, words, tmp_path, monkeypatch):
    assert modifier(tmp_path, monkeypatch, written).words() == words


@pytest.mark.parametrize(
    "written, missing",
    [
        ("{file: not-there.txt}", "not-there.txt"),
        ("{parfile: not-there.nv, parameter: Solver}", "not-there.nv"),
    ],
)
def test_a_missing_file_is_named_instead_of_written_as_nothing(
    written, missing, tmp_path, monkeypatch
):
    words = modifier(tmp_path, monkeypatch, written).words()

    assert missing in words and "not found" in words, words


def test_a_value_that_is_no_words_says_nothing(tmp_path, monkeypatch):
    """A picture is placed, not written: asked for words it has none, and
    in particular not its filename."""
    (tmp_path / "data").mkdir()
    ensure_link(DATA_SOURCE / "screw.png", tmp_path / "data" / "screw.png")
    (tmp_path / "case.yaml").write_text(HEAD % "a literal", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    rdf = ReportDataFile("case.yaml")
    task = next(t for t in rdf.tasks if t.target == "image:generic")

    assert task.value.words() == ""
