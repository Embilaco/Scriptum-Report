#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""The fit rules, back-end free: what size a text from a file is written at,
where code breaks, and when it does not fit at all (``Scriptum.element.fit``).

How a back end measures and applies them is tested in the case tests
beside this file, the setting that feeds them in ``test_fit_settings.py``;
this is the arithmetic.
"""

import pytest

from Scriptum.element.code import Listing, Piece, wrapped
from Scriptum.element.fit import (
    LINE,
    Fit,
    Overflow,
    current,
    estimate,
    fitCode,
    fitOf,
    fitProse,
    overflowing,
    sizes,
    use,
    wrappedLines,
)

MONO = estimate("Consolas", True)  # 0.55 em a character


def test_the_defaults_differ_by_document_type():
    assert fitOf(None, "pptx").minsize == 10.0
    assert fitOf(None, "docx").minsize == 8.0
    assert fitOf({"minsize": 9.0, "wrap": False}, "pptx") == Fit(9.0, False)


def test_a_back_end_fits_with_the_document_s_fit_until_the_next():
    use(Fit(minsize=7.0), "docx")
    assert current("docx").minsize == 7.0
    use(fitOf(None, "docx"), "docx")
    assert current("docx").minsize == 8.0


def test_sizes_go_down_in_half_points_to_the_minimum():
    assert sizes(12, Fit(10.0), False) == [12, 11.5, 11.0, 10.5, 10.0]
    assert sizes(12, Fit(10.0), True) == [12]  # a fontsize is taken as written
    assert sizes(9, Fit(10.0), False) == [9]  # a fit never enlarges


def test_code_that_fits_keeps_its_size():
    fitted = fitCode(["x = 1"], 14, 300, 100, Fit(), MONO)
    assert (fitted.size, fitted.breakat, fitted.lines, fitted.fits) == (
        14,
        None,
        1,
        True,
    )


def test_code_too_wide_shrinks_until_its_longest_line_fits():
    line = "x" * 50  # 50 * 0.55 * s <= 300  ->  s <= 10.9
    fitted = fitCode([line], 14, 300, None, Fit(), MONO)
    assert (fitted.size, fitted.breakat, fitted.fits) == (10.5, None, True)


def test_below_the_minimum_code_breaks_at_the_width():
    line = "x" * 120  # at 10 pt a line holds floor(300 / 5.5) = 54
    fitted = fitCode([line, "y"], 14, 300, None, Fit(), MONO)
    assert (fitted.size, fitted.breakat, fitted.lines) == (10.0, 54, 4)


def test_without_wrap_too_wide_code_does_not_fit():
    fitted = fitCode(["x" * 120], 14, 300, None, Fit(wrap=False), MONO)
    assert (fitted.size, fitted.breakat, fitted.fits) == (10.0, None, False)


def test_code_too_high_shrinks_then_does_not_fit():
    lines = ["x"] * 10
    fits = fitCode(lines, 14, 300, 10 * 12 * LINE, Fit(), MONO)
    assert (fits.size, fits.fits) == (12.0, True)
    over = fitCode(lines, 14, 300, 10 * 9 * LINE, Fit(), MONO)
    assert (over.size, over.fits) == (10.0, False)


def test_a_fixed_size_is_kept_and_breaks_there():
    fitted = fitCode(["x" * 60], 12, 300, None, Fit(), MONO, fixed=True)
    assert (fitted.size, fitted.breakat) == (12, 45)


def test_prose_is_broken_between_words():
    count = wrappedLines(["aaaa bbbb cccc"], 10, 1, lambda text, size: len(text))
    assert count == 2  # "aaaa bbbb" is 9, "cccc" goes on


def test_a_word_wider_than_the_line_takes_a_line_of_its_own():
    count = wrappedLines(["a " + "b" * 30 + " c"], 10, 1, lambda t, s: len(t))
    assert count == 3


def test_prose_shrinks_only_for_height():
    measure = estimate(None, False)
    words = ["word " * 40]
    fitted = fitProse(words, 14, 300, None, Fit(), measure)
    assert fitted.size == 14 and fitted.lines > 1
    lower = fitProse(words, 14, 300, fitted.lines * 14 * LINE - 1, Fit(), measure)
    assert lower.size < 14 and lower.fits


def test_overflow_warns_or_fails(capsys):
    fitted = fitCode(["x"] * 99, 14, 300, 50, Fit(), MONO)
    overflowing("text:code", fitted, Fit())
    assert "does not fit its box even at 10 pt (99 lines)" in capsys.readouterr().out
    with pytest.raises(Overflow, match="text:code"):
        overflowing("text:code", fitted, Fit(overflow="error"))


# ------------------------------------------------------- breaking a listing


def code(*lines, gutter=0, mark="", highlighted=()):
    return Listing(
        text="\n".join(lines),
        lines=[[Piece(line, "008000")] for line in lines],
        highlighted=set(highlighted),
        gutter=gutter,
        continuation=mark,
    )


def test_a_long_line_continues_under_its_indent_plus_a_step():
    broken = wrapped(code("    abcdefghijklmnopqrstuvwxyz"), 20)
    assert broken.text.split("\n") == ["    abcdefghijklmnop", "        qrstuvwxyz"]


def test_deep_code_continues_at_one_step_so_a_line_stays_a_line():
    broken = wrapped(code("    abcdefghijklmnop"), 12)
    assert broken.text.split("\n") == ["    abcdefgh", "    ijklmnop"]


def test_the_mark_ends_the_step_and_is_grey():
    broken = wrapped(code("abcdefghij", mark="->"), 8)
    assert broken.text.split("\n") == ["abcdefgh", "  ->ij"]
    assert broken.lines[1][0].color == "888888"
    assert broken.lines[1][1].color == "008000"  # the code keeps its colour


def test_the_number_column_stays_empty_and_the_highlight_follows():
    broken = wrapped(code("1  abcdefghij", "2  x", gutter=3, highlighted=[0]), 10)
    assert broken.text.split("\n") == ["1  abcdefg", "       hij", "2  x"]
    assert broken.highlighted == {0, 1}


def test_lines_that_fit_are_left_alone():
    listing = code("short", "also")
    assert wrapped(listing, 10).text == listing.text
