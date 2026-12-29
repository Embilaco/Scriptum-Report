"""``_if_``: content that is read only when a test holds.

::

    - _if_:
        _test_: {parfile: run.nv, parameter: ValueX, is: 1}
        _then_:
          - subsection:run2:
              - table:results: {file: run2.csv}
        _else_:
          - text:note: 'ValueX is not 1.'

Worth reading for, in this order:

* the branch that holds is **spliced where the entry sits**, like an include,
  so only what is taken is numbered;
* the branch that does not hold is still **checked**, so a mistake in it does
  not wait for the day the condition flips;
* a value that is **missing** makes a test false and says so -- under
  ``isnot`` as well, which would otherwise be true of a value nobody read;
* a parameter is compared **as the file wrote it**: a fill turns a run of
  nine digits into a date, and a comparison must not;
* ``_if_`` is **not read in** ``_global_`` (decided 2026-12-18).
"""

from __future__ import annotations

import textwrap

import pytest

from Scriptum.rdf.loader import (
    Container,
    Diagnostics,
    DocumentError,
    YamlSource,
    load,
    read_content,
    read_global,
    read_root,
    walk,
)

SETTINGS = "_scriptum_:\n  version: 5\n  documenttype: docx\n  datadir: ./data\n"

PARAMETERS = """
ValueX:1
Mass:4.0386641E-03
Status:COMPLETED
Count:123456789
Model Name:007
Ratio:0.5
Empty:
"""


def write(tmp_path, name, text):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return path


def workspace(tmp_path):
    write(tmp_path, "data/run.nv", PARAMETERS)
    write(tmp_path, "data/status.txt", "Done\n")
    return tmp_path


def read(tmp_path, content):
    """Write *content* as a root document beside its data and walk it."""
    workspace(tmp_path)
    path = write(tmp_path, "doc.yaml", SETTINGS + textwrap.dedent(content))

    diagnostics = Diagnostics()
    source = YamlSource.from_path(path, diagnostics)
    header = read_root(source, diagnostics)
    tree = read_content(header.content_node, source, header.settings, diagnostics)
    return tree, diagnostics


def taken(tmp_path, test):
    """'then', 'else' -- which branch a test takes -- and the diagnostics."""
    tree, diagnostics = read(
        tmp_path,
        f"""
        _content_:
          - section:a:
              - _if_:
                  _test_: {test}
                  _then_:
                    - head: then
                  _else_:
                    - head: else
    """,
    )
    heads = [str(e.value) for e in walk(tree) if e.address.name == "head"]
    return (heads[0] if heads else None), diagnostics


def canonicals(entries):
    return [e.address.canonical for e in entries]


# ------------------------------------------------------------- splicing


def test_the_branch_that_holds_lands_where_the_entry_sits(tmp_path):
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - head: before
              - _if_:
                  _test_: {parfile: run.nv, parameter: ValueX, is: 1}
                  _then_:
                    - head: taken
                    - subsection:b:
                        - head: nested
                  _else_:
                    - head: not taken
              - head: after
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert not diagnostics.warnings
    children = tree[0].children
    assert canonicals(children) == [
        ":head::1",
        ":head::2",
        "subsection:b::1",
        ":head::3",
    ]
    assert [str(c.value) for c in children if c.address.name == "head"] == [
        "before",
        "taken",
        "after",
    ]
    assert isinstance(children[2], Container)
    assert children[2].canonical_path == ("section:a::1",)


def test_only_what_is_taken_is_numbered(tmp_path):
    """The other branch counts nothing: the entries behind the ``_if_`` are
    numbered as if it had never been written."""
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _if_:
                  _test_: {parfile: run.nv, parameter: ValueX, is: 2}
                  _then_:
                    - subsection:b:
                    - subsection:b:
                    - subsection:b:
                  _else_:
                    - subsection:b:
              - subsection:b:
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert canonicals(tree[0].children) == ["subsection:b::1", "subsection:b::2"]


def test_a_branch_at_the_top_level_holds_sections(tmp_path):
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - _if_:
              _test_: {file: status.txt, exists: yes}
              _then_:
                - section:a:
                    - head: there
          - section:z:
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert canonicals(tree) == ["section:a::1", "section:z::1"]


def test_a_branch_inside_a_marker_adds_at_that_marker(tmp_path):
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - marker:content:
                  - _if_:
                      _test_: {file: status.txt, exists: yes}
                      _then_:
                        - image:generic: {file: a.png}
    """,
    )

    assert not diagnostics, diagnostics.report()
    marker = tree[0].children[0]
    assert [c.marker for c in marker.children] == [marker.address.canonical]


def test_an_if_without_else_and_a_false_test_brings_nothing(tmp_path):
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _if_:
                  _test_: {parfile: run.nv, parameter: ValueX, is: 2}
                  _then_:
                    - head: no
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert not diagnostics.warnings
    assert tree[0].children == []


def test_an_if_with_only_else_reads_as_unless(tmp_path):
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _if_:
                  _test_: {file: nothing.txt, exists: yes}
                  _else_:
                    - head: unless
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert [str(c.value) for c in tree[0].children] == ["unless"]


def test_an_if_may_stand_inside_a_branch(tmp_path):
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _if_:
                  _test_: {parfile: run.nv, parameter: ValueX, is: 1}
                  _then_:
                    - _if_:
                        _test_: {parfile: run.nv, parameter: Status, is: failed}
                        _then_:
                          - head: failed
                        _else_:
                          - head: one and not failed
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert [str(c.value) for c in tree[0].children] == ["one and not failed"]


def test_a_fragment_may_hold_an_if_and_a_branch_an_include(tmp_path):
    write(
        tmp_path,
        "part.yaml",
        """
        - _if_:
            _test_: {parfile: run.nv, parameter: ValueX, atleast: 1}
            _then_:
              - _include_: deeper.yaml
    """,
    )
    write(tmp_path, "deeper.yaml", "- head: from the deepest\n")
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _include_: part.yaml
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert [str(c.value) for c in tree[0].children] == ["from the deepest"]


def test_the_keys_read_in_any_case(tmp_path):
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _IF_:
                  _Test_: {ParFile: run.nv, Parameter: ValueX, IS: 1}
                  _THEN_:
                    - head: yes
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert len(tree[0].children) == 1


# ------------------------------------------------------------ the tests


@pytest.mark.parametrize(
    "test, branch",
    [
        # numbers compare as numbers, however either side is written
        ("{parfile: run.nv, parameter: ValueX, is: 1}", "then"),
        ("{parfile: run.nv, parameter: ValueX, is: '1'}", "then"),
        ("{parfile: run.nv, parameter: ValueX, is: 1.0}", "then"),
        ("{parfile: run.nv, parameter: ValueX, is: 2}", "else"),
        ("{parfile: run.nv, parameter: ValueX, isnot: 2}", "then"),
        ("{parfile: run.nv, parameter: ValueX, isnot: 1}", "else"),
        ("{parfile: run.nv, parameter: Mass, is: 0.0040386641}", "then"),
        ("{parfile: run.nv, parameter: Model Name, is: '007'}", "then"),
        ("{parfile: run.nv, parameter: Model Name, is: 7}", "then"),
        # words compare without regard to case, and without their blanks
        ("{parfile: run.nv, parameter: Status, is: COMPLETED}", "then"),
        ("{parfile: run.nv, parameter: Status, is: completed}", "then"),
        ("{parfile: run.nv, parameter: Status, is: ' Completed '}", "then"),
        ("{parfile: run.nv, parameter: Status, is: failed}", "else"),
        ("{parfile: run.nv, parameter: status, is: completed}", "then"),
        # a list
        ("{parfile: run.nv, parameter: Status, in: [done, completed]}", "then"),
        ("{parfile: run.nv, parameter: Status, in: [done, failed]}", "else"),
        ("{parfile: run.nv, parameter: ValueX, in: [3, 2, 1.0]}", "then"),
        ("{parfile: run.nv, parameter: Status, in: ['a, b', completed]}", "then"),
        # ordering
        ("{parfile: run.nv, parameter: Ratio, greaterthan: 0.4}", "then"),
        ("{parfile: run.nv, parameter: Ratio, greaterthan: 0.5}", "else"),
        ("{parfile: run.nv, parameter: Ratio, atleast: 0.5}", "then"),
        ("{parfile: run.nv, parameter: Ratio, lessthan: 0.5}", "else"),
        ("{parfile: run.nv, parameter: Ratio, atmost: 0.5}", "then"),
        ("{parfile: run.nv, parameter: Ratio, lessthan: '1e0'}", "then"),
        ("{parfile: run.nv, parameter: Mass, lessthan: 0.005}", "then"),
        # several operators must all hold: a range
        ("{parfile: run.nv, parameter: Ratio, atleast: 0, lessthan: 1}", "then"),
        ("{parfile: run.nv, parameter: Ratio, atleast: 0.6, lessthan: 1}", "else"),
        # exists
        ("{parfile: run.nv, parameter: ValueX, exists: yes}", "then"),
        ("{parfile: run.nv, parameter: Nope, exists: yes}", "else"),
        ("{parfile: run.nv, parameter: Nope, exists: no}", "then"),
        ("{parfile: absent.nv, parameter: ValueX, exists: yes}", "else"),
        ("{parfile: absent.nv, parameter: ValueX, exists: no}", "then"),
        ("{file: status.txt, exists: yes}", "then"),
        ("{file: status.txt, exists: on}", "then"),
        ("{file: status.txt, exists: 1}", "then"),
        ("{file: status.txt, exists: no}", "else"),
        ("{file: absent.txt, exists: yes}", "else"),
        ("{file: absent.txt, exists: off}", "then"),
        ("{file: absent.txt, exists: 0}", "then"),
        ("{parfile: run.nv, parameter: ValueX, exists: yes, is: 1}", "then"),
        ("{parfile: run.nv, parameter: ValueX, exists: yes, is: 2}", "else"),
        # a date by name: 2022-12-15 was a Thursday in December
        ("{date: 2022-12-15, is: Thursday}", "then"),
        ("{date: 2022-12-15, is: thu}", "then"),
        ("{date: 2022-12-15, is: Friday}", "else"),
        ("{date: 2022-12-15, isnot: Friday}", "then"),
        ("{date: 2022-12-15, is: December}", "then"),
        ("{date: 2022-12-15, is: DEC}", "then"),
        ("{date: 2022-12-15, is: January}", "else"),
        ("{date: 2022-12-15, in: [Saturday, Sunday]}", "else"),
        ("{date: 2022-12-15, in: [Wednesday, Thursday]}", "then"),
        ("{date: 2022-12-15, in: [November, December]}", "then"),
        ("{date: 2022-12-15, is: Thursday, isnot: January}", "then"),
        # a date against a date: both sides are moments
        ("{date: 2022-12-15, greaterthan: 2022-12-14}", "then"),
        ("{date: 2022-12-15, greaterthan: 2022-12-15}", "else"),
        ("{date: 2022-12-15, atleast: 2022-12-15}", "then"),
        ("{date: 2022-12-15, lessthan: 2022-12-15 00:00:01}", "then"),
        ("{date: 2022-12-15 14:24:59, atmost: 2022-12-15}", "else"),
        ("{date: 2022-12-15, atleast: 2022-01-01, lessthan: 2023-01-01}", "then"),
        ("{date: 2022-12-15, lessthan: today}", "then"),
        ("{date: 2022-12-15, lessthan: now}", "then"),
        ("{date: now, greaterthan: 2022-12-15}", "then"),
        ("{date: 1671062400, lessthan: 1671062401}", "then"),
        ("{date: 1960-06-01, lessthan: 1961-01-01}", "then"),
        # today is the day from its first second, on either side
        ("{date: today, atleast: today, atmost: today}", "then"),
        ("{date: now, atleast: today}", "then"),
        ("{date: today, atmost: now}", "then"),
    ],
)
def test_a_test_takes_its_branch(tmp_path, test, branch):
    found, diagnostics = taken(tmp_path, test)

    assert not diagnostics, diagnostics.report()
    assert not diagnostics.warnings, diagnostics.warning_report()
    assert found == branch


def test_a_parameter_is_compared_as_the_file_wrote_it(tmp_path):
    """A fill writes ``Count:123456789`` as a date -- nine digits read as a
    timestamp. A test asks about the number the file holds, and its answer
    does not move with ``datetimeformat``."""
    found, diagnostics = taken(
        tmp_path, "{parfile: run.nv, parameter: Count, greaterthan: 100000000}"
    )

    assert not diagnostics.warnings, diagnostics.warning_report()
    assert found == "then"

    found, _ = taken(tmp_path, "{parfile: run.nv, parameter: Count, is: 123456789}")
    assert found == "then"


# ----------------------------------------------- missing is false, and said


@pytest.mark.parametrize(
    "test, said",
    [
        ("{parfile: run.nv, parameter: Nope, is: 1}", "'Nope' is not in 'run.nv'"),
        ("{parfile: run.nv, parameter: Nope, isnot: 1}", "'Nope' is not in 'run.nv'"),
        ("{parfile: run.nv, parameter: Nope, in: [1, 2]}", "'Nope' is not in 'run.nv'"),
        (
            "{parfile: run.nv, parameter: Nope, lessthan: 1}",
            "'Nope' is not in 'run.nv'",
        ),
        ("{parfile: absent.nv, parameter: ValueX, is: 1}", "'absent.nv' is not there"),
        (
            "{parfile: absent.nv, parameter: ValueX, isnot: 1}",
            "'absent.nv' is not there",
        ),
    ],
)
def test_a_missing_value_is_false_with_a_warning(tmp_path, test, said):
    found, diagnostics = taken(tmp_path, test)

    assert not diagnostics, diagnostics.report()
    assert found == "else"
    assert len(diagnostics.warnings) == 1
    report = diagnostics.warning_report()
    assert said in report and "the test is false" in report


def test_a_missing_value_under_exists_is_an_answer_not_a_warning(tmp_path):
    for test in (
        "{parfile: run.nv, parameter: Nope, exists: yes}",
        "{parfile: run.nv, parameter: Nope, exists: yes, is: 1}",
        "{file: absent.txt, exists: no}",
    ):
        _, diagnostics = taken(tmp_path, test)
        assert not diagnostics, diagnostics.report()
        assert not diagnostics.warnings, test


@pytest.mark.parametrize("operator", ["greaterthan", "lessthan", "atleast", "atmost"])
def test_a_value_that_is_no_number_cannot_be_ordered(tmp_path, operator):
    found, diagnostics = taken(
        tmp_path, f"{{parfile: run.nv, parameter: Status, {operator}: 3}}"
    )

    assert not diagnostics, diagnostics.report()
    assert found == "else"
    report = diagnostics.warning_report()
    assert "'COMPLETED' is not a number" in report and operator in report


def test_an_unclosed_quote_in_a_parameter_file_is_a_warning_of_the_test(tmp_path):
    write(tmp_path, "data/open.nv", "Status:'done\nNext:x\n")
    found, diagnostics = taken(
        tmp_path, "{parfile: open.nv, parameter: Status, isnot: done}"
    )

    assert not diagnostics, diagnostics.report()
    assert found == "then"  # compared as written, quote included
    assert len(diagnostics.warnings) == 1
    assert "no later line ends with one" in diagnostics.warnings[0].message


def test_a_warning_of_a_test_names_the_test(tmp_path):
    path = tmp_path / "doc.yaml"
    _, diagnostics = taken(tmp_path, "{parfile: run.nv, parameter: Nope, is: 1}")

    warning = diagnostics.warnings[0]
    assert warning.position.filename == str(path)
    assert warning.position.line == 9
    assert warning.path == ("_content_", "section:a", "_if_", "_test_")


# --------------------------------------- the branch not taken is checked


def test_a_mistake_in_the_branch_not_taken_is_reported(tmp_path):
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _if_:
                  _test_: {parfile: run.nv, parameter: ValueX, is: 1}
                  _then_:
                    - head: fine
                  _else_:
                    - image:generic: {width: 4}
                    - subsubsection:wrong:
    """,
    )

    report = diagnostics.report()
    assert "needs one source key" in report
    assert "namespace must be 'subsection'" in report
    assert "_if_ > _else_" in report


def test_the_branch_not_taken_follows_no_include_and_says_no_warning(tmp_path):
    """Whether the file is there is as likely as not what the condition is
    about -- so the include is checked for what it says, not what it finds;
    and what came to nothing in a branch that is not in the document is not
    said."""
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _if_:
                  _test_: {file: chapter.txt, exists: yes}
                  _then_:
                    - _include_: chapter.yaml
                    - _include_: 'chapter-*.yaml'
                    - _if_:
                        _test_: {parfile: run.nv, parameter: Nope, is: 1}
                        _then_:
                          - head: deeper
                  _else_:
                    - head: no chapter
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert not diagnostics.warnings, diagnostics.warning_report()
    assert [str(c.value) for c in tree[0].children] == ["no chapter"]


@pytest.mark.parametrize("exists, warned", [("no", 1), ("yes", 0)])
def test_a_key_repeated_in_another_case_warns_only_where_it_is_taken(
    tmp_path, exists, warned
):
    """A fill's warning follows the rule above, down into its modifiers."""
    _, diagnostics = read(
        tmp_path,
        f"""
        _content_:
          - section:a:
              - _if_:
                  _test_: {{file: nothere.txt, exists: {exists}}}
                  _then_:
                    - image:x: {{file: a.png, description: {{text: b, TEXT: c}}}}
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert len(diagnostics.warnings) == warned


def test_an_include_without_a_value_is_an_error_in_either_branch(tmp_path):
    _, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _if_:
                  _test_: {file: chapter.txt, exists: yes}
                  _then_:
                    - _include_:
    """,
    )

    assert "needs a path or glob" in diagnostics.report()


def test_a_wrong_test_still_has_both_branches_checked(tmp_path):
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _if_:
                  _test_: {parfile: run.nv, parameter: ValueX}
                  _then_:
                    - image:generic: {width: 4}
                  _else_:
                    - subsubsection:wrong:
    """,
    )

    report = diagnostics.report()
    assert "a test needs an operator" in report
    assert "needs one source key" in report
    assert "namespace must be 'subsection'" in report
    assert tree[0].children == []


# ------------------------------------------------- what is written wrongly


@pytest.mark.parametrize(
    "test, said",
    [
        ("done", "written as a mapping"),
        ("[a, b]", "written as a mapping"),
        ("{}", "needs a source and an operator"),
        ("{is: 1}", "a test needs one source key"),
        ("{date: today, file: b.txt, exists: yes}", "one source key, not 2"),
        ("{numbering: 1, format: '%s', is: 1}", "'numbering' was removed"),
        ("{from: row1, is: 1}", "'from' cannot be tested"),
        ("{parfile: run.nv, parameter: ValueX}", "a test needs an operator"),
        ("{parfile: run.nv, is: 1}", "'parfile' needs 'parameter'"),
        (
            "{parfile: run.nv, parameter: ValueX, equals: 1}",
            "'equals' is not an operator",
        ),
        (
            "{parfile: run.nv, parameter: ValueX, description: x, is: 1}",
            "'description' is not an operator",
        ),
        (
            "{parfile: run.nv, parameter: ValueX, format: '.3f', is: 1}",
            "a test compares what the file wrote",
        ),
        (
            "{file: status.txt, parameter: x, is: 1}",
            "'parameter' does not belong to 'file'",
        ),
        ("{parfile: run.nv, parameter: ValueX, is: true}", "true and false"),
        ("{parfile: run.nv, parameter: ValueX, is: [1, 2]}", "needs a single value"),
        ("{parfile: run.nv, parameter: ValueX, is: }", "needs a single value"),
        ("{parfile: run.nv, parameter: ValueX, in: 1}", "'in' takes a list"),
        ("{parfile: run.nv, parameter: ValueX, in: []}", "at least one value"),
        ("{parfile: run.nv, parameter: ValueX, in: [1, [2]]}", "needs a single value"),
        (
            "{parfile: run.nv, parameter: ValueX, greaterthan: many}",
            "compares numbers, and 'many' is not one",
        ),
        ("{parfile: run.nv, parameter: ValueX, exists: maybe}", "wants yes or no"),
        ("{parfile: run.nv, parameter: ValueX, exists: true}", "true and false"),
        # a text the document carries is known when it is written
        ("{text: Draft, is: draft}", "'text' cannot be tested"),
        ("{text: Draft, in: [final, released]}", "'text' cannot be tested"),
        ("{text: a, exists: yes}", "'text' cannot be tested"),
        # a file is asked whether it is there, and nothing else
        ("{file: status.txt, is: done}", "'is' cannot be asked of a file"),
        ("{file: status.txt, isnot: done}", "'isnot' cannot be asked of a file"),
        ("{file: status.txt, in: [done]}", "'in' cannot be asked of a file"),
        ("{file: status.txt, atleast: 1}", "'atleast' cannot be asked of a file"),
        ("{file: status.txt, exists: yes, is: done}", "'is' cannot be asked of a file"),
        ("{file: absent.txt, is: done}", "'is' cannot be asked of a file"),
        # a date is a moment: a name, or another date
        (
            "{date: today, format: '%A', is: Monday}",
            "a test asks about the date itself",
        ),
        ("{date: today, is: 2026-12-18}", "is not the name of a weekday or of a month"),
        ("{date: today, is: 12}", "is not the name of a weekday or of a month"),
        ("{date: today, isnot: someday}", "is not the name of a weekday or of a month"),
        (
            "{date: today, in: [Monday, Funday]}",
            "'Funday' is not the name of a weekday or of a month",
        ),
        (
            "{date: today, atleast: soon}",
            "compares a date with a date, and 'soon' is not one",
        ),
        (
            "{date: today, atleast: Monday}",
            "compares a date with a date, and 'Monday' is not one",
        ),
        ("{date: today, exists: yes}", "'date' is neither"),
        ("{date: nonsense, is: 1}", "nonsense"),
        ("{parfile: run.nv, parameter: ValueX, is: 1, IS: 2}", "is written twice"),
    ],
)
def test_a_test_written_wrongly_is_refused(tmp_path, test, said):
    found, diagnostics = taken(tmp_path, test)

    assert said in diagnostics.report(), diagnostics.report()
    assert found is None


@pytest.mark.parametrize(
    "body, said",
    [
        ("_if_: done", "_if_ takes a mapping"),
        ("_if_:", "_if_ takes a mapping"),
        ("_if_: [a]", "_if_ takes a mapping"),
        ("_if_: {_then_: [], _else_: []}", "_if_ needs a _test_"),
        ("_if_: {_test_: {file: status.txt, exists: yes}}", "_if_ needs a branch"),
        (
            "_if_: {_test_: {file: status.txt, exists: yes}, _then_: [], then: []}",
            "'then' is not a key of _if_",
        ),
        (
            "_if_: {_test_: {file: status.txt, exists: yes}, _then_: {head: x}}",
            "_then_ is a sequence of entries",
        ),
        (
            "_if_: {_test_: {file: status.txt, exists: yes}, _else_: words}",
            "_else_ is a sequence of entries",
        ),
        (
            "_if_: {_test_: {file: status.txt, exists: yes}, _then_: [], _THEN_: []}",
            "is written twice",
        ),
        ("_then_: []", "_then_ belongs inside _if_"),
        ("_else_: []", "_else_ belongs inside _if_"),
        ("_test_: {file: status.txt, exists: yes}", "_test_ belongs inside _if_"),
    ],
)
def test_an_if_written_wrongly_is_refused(tmp_path, body, said):
    _, diagnostics = read(
        tmp_path,
        f"""
        _content_:
          - section:a:
              - {body}
    """,
    )

    assert said in diagnostics.report(), diagnostics.report()


def test_an_empty_branch_is_allowed(tmp_path):
    """``_then_:`` with nothing under it is the empty body the format allows
    everywhere else."""
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _if_:
                  _test_: {file: status.txt, exists: yes}
                  _then_:
                  _else_:
                    - head: no
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert tree[0].children == []


# --------------------------------------------------------- not in _global_


def test_an_if_is_not_read_in_global(tmp_path):
    """Decided 2026-12-18: ``_global_`` is a mapping, so the key could stand
    there once and never twice, and its branches would have to be mappings
    where the ones in ``_content_`` are sequences. Refused in words of its
    own -- the address rule would only say that it begins with ``_``."""
    workspace(tmp_path)
    path = write(
        tmp_path,
        "doc.yaml",
        SETTINGS
        + textwrap.dedent("""
        _global_:
          report:status: Draft
          _if_:
            _test_: {file: status.txt, exists: yes}
            _then_:
              report:id: X
    """),
    )

    diagnostics = Diagnostics()
    source = YamlSource.from_path(path, diagnostics)
    header = read_root(source, diagnostics)
    fills = read_global(header.global_node, source, header.settings, diagnostics)

    report = diagnostics.report()
    assert len(diagnostics) == 1
    assert "_if_ is not read in _global_" in report
    assert "_content_" in report
    assert "Let the test choose the value" in report
    assert [f.address.puretag for f in fills] == ["report:status"]


# ------------------------------------------------- a value chosen by a test


def read_globals(tmp_path, body):
    """Read *body* as the ``_global_`` mapping; ``{puretag: value}``."""
    workspace(tmp_path)
    path = write(tmp_path, "doc.yaml", SETTINGS + "_global_:\n" + body)
    diagnostics = Diagnostics()
    source = YamlSource.from_path(path, diagnostics)
    header = read_root(source, diagnostics)
    fills = read_global(header.global_node, source, header.settings, diagnostics)
    return {f.address.puretag: f for f in fills}, diagnostics


STATUS = """\
  report:status:
    _if_:
      _test_: {{parfile: run.nv, parameter: Status, is: {wanted}}}
{branches}"""


def status(tmp_path, wanted, branches):
    return read_globals(
        tmp_path,
        STATUS.format(wanted=wanted, branches=textwrap.indent(branches, " " * 6)),
    )


def test_a_global_value_is_chosen_by_its_test(tmp_path):
    branches = "_then_: Final\n_else_: Draft\n"

    fills, diagnostics = status(tmp_path, "completed", branches)
    assert not diagnostics, diagnostics.report()
    assert not diagnostics.warnings
    assert str(fills["report:status"].value) == "Final"

    fills, diagnostics = status(tmp_path, "running", branches)
    assert not diagnostics, diagnostics.report()
    assert str(fills["report:status"].value) == "Draft"


def test_a_missing_else_fills_the_empty_string_and_says_so(tmp_path):
    fills, diagnostics = status(tmp_path, "running", "_then_: Final\n")

    assert not diagnostics, diagnostics.report()
    assert str(fills["report:status"].value) == ""
    warnings = diagnostics.warning_report()
    assert "the test is false and there is no _else_" in warnings
    assert "empty string" in warnings


def test_an_else_written_empty_fills_it_without_a_word(tmp_path):
    fills, diagnostics = status(tmp_path, "running", "_then_: Final\n_else_: ''\n")

    assert not diagnostics, diagnostics.report()
    assert not diagnostics.warnings
    assert str(fills["report:status"].value) == ""


def test_a_missing_then_works_the_same_way(tmp_path):
    fills, diagnostics = status(tmp_path, "completed", "_else_: Draft\n")

    assert not diagnostics, diagnostics.report()
    assert str(fills["report:status"].value) == ""
    assert "the test is true and there is no _then_" in diagnostics.warning_report()


def test_a_branch_takes_every_form_a_value_takes(tmp_path):
    fills, diagnostics = status(
        tmp_path,
        "completed",
        "_then_: {parfile: run.nv, parameter: ValueX}\n_else_: {file: status.txt}\n",
    )

    assert not diagnostics, diagnostics.report()
    assert fills["report:status"].value.type == "parfile"


def test_the_branch_not_taken_is_checked(tmp_path):
    _, diagnostics = status(
        tmp_path, "completed", "_then_: Final\n_else_: {parfile: run.nv}\n"
    )

    assert len(diagnostics) == 1
    assert "parameter" in diagnostics.report()


def test_the_branch_not_taken_says_no_warning(tmp_path):
    fills, diagnostics = status(
        tmp_path,
        "completed",
        "_then_: Final\n_else_: {parfile: run.nv, parameter: Nowhere}\n",
    )

    assert not diagnostics, diagnostics.report()
    assert not diagnostics.warnings
    assert str(fills["report:status"].value) == "Final"


def test_a_missing_parameter_makes_the_test_false_and_says_so(tmp_path):
    fills, diagnostics = read_globals(
        tmp_path,
        """\
  report:status:
    _if_:
      _test_: {parfile: run.nv, parameter: Nowhere, is: done}
      _then_: Final
      _else_: Draft
""",
    )

    assert not diagnostics, diagnostics.report()
    assert str(fills["report:status"].value) == "Draft"
    assert "Nowhere" in diagnostics.warning_report()


def test_a_wrong_test_drops_the_fill_and_is_refused(tmp_path):
    fills, diagnostics = status(
        tmp_path, "completed", "_then_: Final\n_else_: Draft\n_when_: x\n"
    )

    assert "'_when_' is not a key of _if_" in diagnostics.report()

    fills, diagnostics = read_globals(
        tmp_path,
        """\
  report:status:
    _if_:
      _test_: {parfile: run.nv, parameter: Status, equals: done}
      _then_: Final
""",
    )
    assert diagnostics
    assert "report:status" not in fills


def test_nothing_stands_beside_the_if(tmp_path):
    fills, diagnostics = read_globals(
        tmp_path,
        """\
  report:status:
    text: Draft
    _if_:
      _test_: {parfile: run.nv, parameter: Status, is: completed}
      _then_: Final
""",
    )

    assert "'text' stands beside _if_" in diagnostics.report()


PICTURE = """\
  image:logo:
    _if_:
      _test_: {{parfile: run.nv, parameter: Status, is: {wanted}}}
      _then_: {{file: status.txt}}
"""


def test_a_picture_with_a_missing_branch_leaves_the_template_alone(tmp_path):
    """Decided 2026-12-29: there is no empty picture, so nothing is filled,
    with a warning, and the template keeps its own."""
    fills, diagnostics = read_globals(tmp_path, PICTURE.format(wanted="running"))

    assert not diagnostics, diagnostics.report()
    assert "image:logo" not in fills
    warnings = diagnostics.warning_report()
    assert "the test is false and there is no _else_" in warnings
    assert "nothing is filled" in warnings


def test_a_picture_whose_branch_is_there_is_filled(tmp_path):
    fills, diagnostics = read_globals(tmp_path, PICTURE.format(wanted="completed"))

    assert not diagnostics, diagnostics.report()
    assert not diagnostics.warnings
    assert "image:logo" in fills


def test_a_value_chosen_by_a_test_works_in_content_too(tmp_path):
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - head:
                  _if_:
                    _test_: {parfile: run.nv, parameter: ValueX, is: 1}
                    _then_: one
                    _else_: other
    """,
    )

    assert not diagnostics, diagnostics.report()
    heads = [str(e.value) for e in walk(tree) if e.address.name == "head"]
    assert heads == ["one"]


def test_a_modifier_can_be_chosen_by_a_test(tmp_path):
    tree, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - text:block:
                  placeholder:state:
                    _if_:
                      _test_: {parfile: run.nv, parameter: ValueX, is: 2}
                      _then_: two
                      _else_: not two
    """,
    )

    assert not diagnostics, diagnostics.report()
    (block,) = [e for e in walk(tree) if e.address.name == "block"]
    assert str(block.actions["placeholder:state"]) == "not two"


def test_inside_a_branch_not_taken_the_test_says_nothing(tmp_path):
    _, diagnostics = read(
        tmp_path,
        """
        _content_:
          - section:a:
              - _if_:
                  _test_: {parfile: run.nv, parameter: ValueX, is: 1}
                  _else_:
                    - head:
                        _if_:
                          _test_: {parfile: run.nv, parameter: Nowhere, is: 1}
                          _then_: x
    """,
    )

    assert not diagnostics, diagnostics.report()
    assert not diagnostics.warnings


# ------------------------------------------------------- through load()


def test_the_tasks_are_those_of_the_branch_taken(tmp_path):
    workspace(tmp_path)
    document = write(
        tmp_path,
        "doc.yaml",
        SETTINGS
        + textwrap.dedent("""
        _content_:
          - section:a:
              - head: before
              - _if_:
                  _test_: {parfile: run.nv, parameter: Status, is: completed}
                  _then_:
                    - subsection:b:
                        - head: done
                  _else_:
                    - head: not done
              - head: after
    """),
    )

    loaded = load(document)

    assert [t.myAddress for t in loaded.tasks] == [
        ["section:a::1"],
        ["section:a::1", ":head::1"],
        ["section:a::1", "subsection:b::1"],
        ["section:a::1", "subsection:b::1", ":head::1"],
        ["section:a::1", ":head::2"],
    ]
    assert loaded.warnings == []


def test_a_document_with_a_wrong_test_is_refused_as_a_whole(tmp_path):
    workspace(tmp_path)
    document = write(
        tmp_path,
        "doc.yaml",
        SETTINGS
        + textwrap.dedent("""
        _content_:
          - section:a:
              - _if_:
                  _test_: {parfile: run.nv, parameter: ValueX, equals: 1}
                  _then_:
                    - head: x
    """),
    )

    with pytest.raises(DocumentError) as caught:
        load(document)

    assert "'equals' is not an operator" in str(caught.value)
