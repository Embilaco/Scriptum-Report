#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""Source code as a listing: what is shown, numbered, highlighted, coloured.

``Scriptum.element.code`` is the back-end free half: it cuts the text down
(``lines``, ``function``), dedents it, numbers it and splits every line into
coloured pieces. The back ends only paint those pieces. Pygments is optional;
without it a listing is plain text, and cutting and numbering still work.
"""

import subprocess
import sys
from types import SimpleNamespace

import pytest

from Scriptum.element import code
from Scriptum.element.code import isCode, listing
from Scriptum.tag.tag import getTag

SHAPES = '''import math


class Circle:
    """A circle."""

    def __init__(self, r):
        self.r = r

    @property
    def area(self):
        return math.pi * self.r ** 2


def unit():
\treturn Circle(1)
'''


def said(**modifiers):
    """Modifiers as the reader hands them over: values that say words."""
    return {
        name: SimpleNamespace(words=lambda v=value: str(v))
        for name, value in modifiers.items()
    }


def tag(text="<text:code/>"):
    return getTag(text)[0]


def text_of(result):
    return ["".join(p.text for p in line) for line in result.lines]


# ------------------------------------------------------------------ when


def test_text_code_is_a_listing_and_text_other_is_not():
    assert isCode(tag(), {})
    assert not isCode(tag("<text:other/>"), {})
    assert not isCode(tag("<p:code/>"), {})


@pytest.mark.parametrize(
    "name", ["language", "lines", "function", "linenumbers", "highlight"]
)
def test_a_code_modifier_makes_any_text_a_listing(name):
    assert isCode(tag("<text:other/>"), said(**{name: "x"}))


def test_fontsize_alone_does_not():
    assert not isCode(tag("<text:other/>"), said(fontsize="12pt"))


# ------------------------------------------------------------------ what


def test_lines_cut_out_a_range_and_dedent_it():
    result = listing(SHAPES, tag(), said(lines="7-8"), "shapes.py")
    assert text_of(result) == ["def __init__(self, r):", "    self.r = r"]


def test_an_open_range_runs_to_the_end():
    result = listing("a\nb\nc\n", tag(), said(lines="2-"), "x.txt")
    assert result.text == "b\nc"


@pytest.mark.parametrize("wanted", ["7-3", "two", "1-2, 5-6"])
def test_lines_that_cannot_be_used_show_the_whole_text(wanted, capsys):
    result = listing("a\nb\nc", tag(), said(lines=wanted), "x.txt")
    assert result.text == "a\nb\nc"
    assert "WARNING" in capsys.readouterr().out


def test_a_method_by_name_comes_with_its_decorator():
    result = listing(SHAPES, tag(), said(function="Circle.area"), "shapes.py")
    assert text_of(result) == [
        "@property",
        "def area(self):",
        "    return math.pi * self.r ** 2",
    ]


def test_a_tab_is_four_spaces():
    result = listing(SHAPES, tag(), said(function="unit"), "shapes.py")
    assert result.text == "def unit():\n    return Circle(1)"


def test_a_function_that_is_not_there_shows_the_whole_text(capsys):
    result = listing(SHAPES, tag(), said(function="square"), "shapes.py")
    assert result.text == SHAPES.rstrip("\n").expandtabs(4)
    assert "'square' not found" in capsys.readouterr().out


def test_a_function_is_looked_for_in_python_only(capsys):
    result = listing("a\nb", tag(), said(function="f", language="c"), "x.c")
    assert result.text == "a\nb"
    assert "only be looked for in Python" in capsys.readouterr().out


def test_function_wins_over_lines(capsys):
    result = listing(SHAPES, tag(), said(function="unit", lines="1-2"), "shapes.py")
    assert result.text.startswith("def unit():")
    assert "function is used" in capsys.readouterr().out


# ------------------------------------------------------------- numbering


def test_numbers_are_the_file_s_own_and_right_aligned():
    result = listing(SHAPES, tag(), said(lines="8-10", linenumbers="yes"), "s.py")
    assert result.text.split("\n") == [" 8      self.r = r", " 9  ", "10  @property"]


def test_numbers_are_their_own_piece():
    result = listing("a = 1", tag(), said(linenumbers="yes", language="python"))
    assert result.lines[0][0].text == "1  "
    assert "".join(p.text for p in result.lines[0][1:]) == "a = 1"


@pytest.mark.parametrize("wanted, rows", [("9", {1}), ("8, 10-", {0, 2}), ("1-8", {0})])
def test_highlight_names_lines_of_the_file(wanted, rows):
    result = listing(SHAPES, tag(), said(lines="8-10", highlight=wanted), "s.py")
    assert result.highlighted == rows


def test_a_highlight_outside_the_excerpt_says_so(capsys):
    result = listing(SHAPES, tag(), said(lines="8-10", highlight="2"), "s.py")
    assert result.highlighted == set()
    assert "names no line shown" in capsys.readouterr().out


@pytest.mark.parametrize("written, size", [("12pt", 12.0), ("9.5", 9.5), ("big", None)])
def test_fontsize(written, size):
    assert listing("x", tag(), said(fontsize=written)).fontsize == size


# ------------------------------------------------------------- colouring


def test_the_colours_come_from_pygments():
    pytest.importorskip("pygments")
    result = listing("def f():\n    return 1\n", tag(), {}, "f.py")
    assert result.text == "def f():\n    return 1"
    keyword = result.lines[0][0]
    assert (keyword.text, keyword.color, keyword.bold) == ("def", "008000", True)


@pytest.mark.parametrize(
    "language, source",
    [
        ("yaml", "a: 1   # one\n\nb:\n  - [2, 3]\n"),
        ("c", "/* a\n   comment */\nint main() {\n\treturn 0;\n}\n"),
        ("python", '\n\nx = """two\nlines"""\n'),
        ("fortran", "      PROGRAM P\n      END\n"),
    ],
)
def test_the_text_is_kept_whatever_the_language(language, source):
    pytest.importorskip("pygments")
    result = listing(source, tag(), said(language=language))
    assert text_of(result) == source.rstrip("\n").expandtabs(4).split("\n")
    assert result.text == "\n".join(text_of(result))


def test_the_style_is_the_tag_s():
    pytest.importorskip("pygments")
    light = listing("def f(): pass", tag(), said(language="python"))
    dark = listing(
        "def f(): pass", tag("<text:code style=monokai/>"), said(language="python")
    )
    assert light.lines[0][0].color != dark.lines[0][0].color
    assert dark.highlight == "49483E"


def test_an_unknown_language_is_plain_text(capsys):
    pytest.importorskip("pygments")
    result = listing("x = 1", tag(), said(language="klingon"))
    assert [p.color for p in result.lines[0]] == [None]
    assert "no language 'klingon'" in capsys.readouterr().out


def test_a_file_pygments_does_not_know_needs_a_language(capsys):
    pytest.importorskip("pygments")
    result = listing("x = 1", tag(), {}, "job.inp")
    assert result.lines[0][0].color is None
    assert "name one with 'language'" in capsys.readouterr().out


def test_without_pygments_cutting_and_numbering_still_work(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "pygments", None)
    monkeypatch.setitem(sys.modules, "pygments.lexers", None)
    monkeypatch.setattr(code, "_said", set())
    result = listing(SHAPES, tag(), said(lines="8", linenumbers="yes"), "s.py")
    assert result.text == "8  self.r = r"
    assert result.lines[0][1].color is None
    assert "Pygments is not installed" in capsys.readouterr().out


def test_scriptum_does_not_import_pygments_on_its_own():
    probe = (
        "import sys, Scriptum\n"
        "import Scriptum._docx.reportDocx, Scriptum._pptx.reportPptx\n"
        "print('pygments' in sys.modules)\n"
    )
    out = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "False"


def test_code_python_cannot_read_shows_the_whole_text(capsys):
    result = listing("def f(:\n  x", tag(), said(function="f", language="python"))
    assert result.text == "def f(:\n  x"
    assert "not looked for" in capsys.readouterr().out
