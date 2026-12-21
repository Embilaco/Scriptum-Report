"""``scripts/check_rdf.py`` says what a document's warnings are, and can refuse them.

A document can load and still have something to say -- an ``_include_``
whose glob matched no file, a fragment that is empty. The checker prints
those with their positions under a document it calls valid, and exits 0;
``--strict`` is for a pipeline that wants every include to bring something,
and exits 1.
"""

from __future__ import annotations

import importlib.util
import textwrap
from pathlib import Path

TESTS_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = TESTS_ROOT.parent / "scripts" / "check_rdf.py"

_spec = importlib.util.spec_from_file_location("check_rdf", SCRIPT)
check_rdf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_rdf)

CLEAN = """
_scriptum_:
  version: 4
  documenttype: docx
_content_:
  - section:a:
      - head: Title
"""

WARNS = CLEAN + "      - _include_: 'chapter-*.yaml'\n"

REFUSED = WARNS + "      - _include_: absent.yaml\n"


def write(tmp_path, text, name="report.yaml"):
    path = tmp_path / name
    path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return path


def test_a_clean_document_is_valid_with_or_without_strict(tmp_path, capsys):
    document = write(tmp_path, CLEAN)

    assert check_rdf.main([str(document)]) == 0
    assert check_rdf.main(["--strict", str(document)]) == 0
    assert "WARNING" not in capsys.readouterr().out


def test_a_warning_is_printed_and_the_document_is_still_valid(tmp_path, capsys):
    document = write(tmp_path, WARNS)

    code = check_rdf.main([str(document)])

    printed = capsys.readouterr().out
    assert code == 0
    assert "valid Scriptum report document" in printed
    assert printed.count("WARNING: ") == 1
    assert "'chapter-*.yaml' matched no files" in printed


def test_strict_counts_a_warning_as_a_failure(tmp_path, capsys):
    document = write(tmp_path, WARNS)

    code = check_rdf.main(["--strict", str(document)])

    printed = capsys.readouterr().out
    assert code == 1
    assert printed.count("WARNING: ") == 1
    assert "--strict" in printed


def test_debug_does_not_say_a_warning_twice(tmp_path, capsys):
    document = write(tmp_path, WARNS)

    check_rdf.main(["--debug", str(document)])

    assert capsys.readouterr().out.count("WARNING: ") == 1


def test_a_refused_document_lists_its_warnings_after_its_errors(tmp_path, capsys):
    document = write(tmp_path, REFUSED)

    code = check_rdf.main([str(document)])

    printed = capsys.readouterr().out
    assert code == 1
    assert "invalid Scriptum report document" in printed
    assert printed.index("cannot find") < printed.index("WARNING: ")


def test_strict_does_not_outrank_a_missing_path(tmp_path, capsys):
    document = write(tmp_path, WARNS)

    code = check_rdf.main(["--strict", str(document),
                           str(tmp_path / "absent.yaml")])

    assert code == 2
