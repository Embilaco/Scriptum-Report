"""The role model: which sample row and column plays which part.

``Scriptum.element.table_roles`` is the half of role-cell cloning that is
back-end free -- it says, for a table of a given size filled from data of
another size, which place of the template each place comes from. The copying
itself is ``w:tc`` or ``a:tc`` work and lives in the back ends.

What a sample row *is* comes from the six Table Style Options the author
ticked in *Table Design*, not from how many rows the sample has: four rows
with no Total Row ticked are four body rows, and a 2xN sample -- the most
ordinary template there is -- says header plus body without any guessing.

Two rules carry the decisions of 2026-12-05 and 2026-12-06 through this
module. A place the template itself drew keeps what it was given
(``keepOwn``), because a template is as often a fixed layout as a format
sample and its rows are part of its design; and an axis whose end is special
-- Total Row, Last Column -- is rebuilt and shrinks to the data instead,
because a total cannot land anywhere but last.
"""

import pytest

from Scriptum.element.table_roles import (
    StyleOptions,
    colRoles,
    roles,
    roleTable,
    rowRoles,
    tableSize,
    widthRoles,
    wordsFor,
)

#: what a new table carries in Word and PowerPoint alike
DEFAULT = StyleOptions()

#: the full sample of the probe deck: header, odd, even, total
FULL = StyleOptions(
    header=True,
    total=True,
    bandedRows=True,
    firstCol=True,
    lastCol=True,
    bandedCols=True,
)


def test_a_header_and_one_body_row_serve_every_row():
    """The 2xN template: row 0 is the header, row 1 is every other row."""
    assert rowRoles(2, 6, DEFAULT) == [0, 1, 1, 1, 1, 1]


def test_banding_alternates_between_the_two_body_samples():
    """Three rows, nothing but Header Row and Banded Rows ticked."""
    assert rowRoles(3, 7, DEFAULT) == [0, 1, 2, 1, 2, 1, 2]


def test_without_banded_rows_every_body_row_looks_like_the_first():
    quiet = StyleOptions(bandedRows=False)

    assert rowRoles(3, 6, quiet, keepOwn=False) == [0, 1, 1, 1, 1, 1]


def test_four_rows_without_a_total_row_are_four_body_rows():
    """The author drew four rows and ticked no Total Row.

    So the fourth row is not a total, and with ``keepOwn`` the rows the
    template drew keep themselves -- which is what makes a fixed layout
    (a form, a table whose look is its own) survive being filled.
    """
    assert rowRoles(4, 4, DEFAULT) == [0, 1, 2, 3]
    assert rowRoles(4, 6, DEFAULT) == [0, 1, 2, 3, 2, 1]


def test_a_ticked_total_row_lands_last_and_rebuilds_the_rest():
    """Total Row says the template is a sample, so nothing keeps itself."""
    sample = StyleOptions(total=True)

    assert rowRoles(4, 7, sample, keepOwn=False) == [0, 1, 2, 1, 2, 1, 3]
    assert rowRoles(4, 4, sample, keepOwn=False) == [0, 1, 2, 3]


def test_a_total_row_needs_a_row_of_its_own():
    """Two rows are a header and a body row; the body is not a total."""
    sample = StyleOptions(total=True)

    assert rowRoles(2, 5, sample, keepOwn=False) == [0, 1, 1, 1, 1]


def test_one_row_has_no_roles_at_all():
    """A single sample row cannot be a header, whatever is ticked."""
    assert rowRoles(1, 4, FULL, keepOwn=False) == [0, 0, 0, 0]


def test_the_columns_read_their_own_three_options():
    """First Column, Last Column and Banded Columns, and nothing else."""
    assert colRoles(4, 6, FULL, keepOwn=False) == [0, 1, 2, 1, 2, 3]
    assert colRoles(4, 6, DEFAULT, keepOwn=False) == [0, 0, 0, 0, 0, 0], (
        "nothing ticked for columns: every column is the sample body"
    )


def test_rows_and_columns_do_not_read_each_others_options():
    """A ticked Total Row says nothing about the last column."""
    sample = StyleOptions(total=True, firstCol=True)

    assert rowRoles(4, 5, sample, keepOwn=False) == [0, 1, 2, 1, 3]
    assert colRoles(4, 5, sample, keepOwn=False) == [0, 1, 1, 1, 1]


@pytest.mark.parametrize(
    "first, last, banded, want",
    [
        (True, True, True, [0, 1, 2, 1, 2, 3]),
        (True, True, False, [0, 1, 1, 1, 1, 3]),
        (True, False, True, [0, 1, 2, 1, 2, 1]),
        (False, True, True, [0, 1, 0, 1, 0, 3]),
        (False, False, False, [0, 0, 0, 0, 0, 0]),
    ],
)
def test_one_axis_of_the_role_table(first, last, banded, want):
    """``roles`` is the axis both rows and columns are built from."""
    assert roles(4, 6, first, last, banded, keepOwn=False) == want


def test_a_table_grows_to_the_data_and_keeps_the_template_otherwise():
    """Neither Total Row nor Last Column: the 2026-12-05 surplus rule."""
    assert tableSize((4, 3), (7, 5), DEFAULT) == (7, 5), "grows to the data"
    assert tableSize((4, 3), (2, 2), DEFAULT) == (4, 3), "and never shrinks"


def test_a_total_row_shrinks_the_table_to_the_data():
    assert tableSize((4, 3), (2, 2), StyleOptions(total=True)) == (2, 3)
    assert tableSize((4, 3), (2, 2), StyleOptions(lastCol=True)) == (4, 2)
    assert tableSize((4, 3), (2, 2), FULL) == (2, 2)


def test_a_table_with_no_surplus_to_keep_is_the_size_of_the_data():
    """PowerPoint's template route, which builds beside the template."""
    assert tableSize((4, 3), (2, 2), DEFAULT, keepSurplus=False) == (2, 2)
    assert tableSize((4, 3), (7, 5), DEFAULT, keepSurplus=False) == (7, 5)


def test_the_role_table_rebuilds_the_axis_that_has_to():
    """One call for both axes, each reading the option that is its own.

    Two data rows against a header-and-total sample come out as the header
    and the total: a CSV written for a template that promises a total row
    ends with it, and the last row is where it lands. The columns keep their
    places, and the new one takes the body's look.
    """
    rows, cols = roleTable((4, 3), (2, 4), StyleOptions(total=True))

    assert rows == [0, 3], "rebuilt, and the total still lands last"
    assert cols == [0, 1, 2, 0], "kept, then the body for the new column"


def test_the_role_table_leaves_the_places_the_sample_holds():
    """Whether such a place is *copied* is the back end's business.

    A table built beside its template copies the sample even where the role
    is the place itself -- there is nothing of its own there to keep -- and
    the list says the same thing either way.
    """
    rows, cols = roleTable((4, 3), (6, 3), DEFAULT)

    assert rows == [0, 1, 2, 3, 2, 1]
    assert cols == [0, 1, 2]


@pytest.mark.parametrize(
    "sample, colRoles, cols, want",
    [
        (3, [0, 1, 2], 3, [0, 1, 2]),
        (3, [0, 1, 2, 1, 1], 5, [0, 1, 2, 1, 1]),
        (3, [0, 0, 0], 3, [0, 1, 2]),
        (4, [0, 3], 2, [0, 3]),
        (1, [0, 0, 0], 3, [0, 0, 0]),
    ],
)
def test_a_width_follows_the_place_before_the_role(sample, colRoles, cols, want):
    """A template whose first column is twice the others means it.

    Only a column the sample does not hold takes the width of the role it
    plays, and a last column that plays the part brings its own width.
    """
    assert widthRoles(sample, colRoles, cols) == want


def test_the_data_decides_where_the_words_end():
    data = [["A", "B"], ["1"]]

    assert wordsFor(data, 0, 0) == "A"
    assert wordsFor(data, 1, 0) == "1"
    assert wordsFor(data, 1, 1) is None, "a short row ends here"
    assert wordsFor(data, 2, 0) is None, "and so does the data"


def test_numbers_arrive_as_the_reader_wrote_them():
    """The CSV reader has written every cell already.

    A number arrives here as text -- with its column's spec applied, or
    exactly as its file wrote it where the document asked for none.
    """
    assert wordsFor([[7.885]], 0, 0) == "7.885"
