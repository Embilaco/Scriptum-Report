# tests the one place a number format spec is read and applied

from _setup_values import *

from Scriptum.rdf.values import as_text, spec_problem # pyright: ignore[reportMissingImports]


@pytest.mark.parametrize('spec', ['7.4f', '.3e', '.4g', '.1%', '>10.2f', ' .4f'])
def test_a_spec_a_float_accepts_has_no_problem(spec):
    assert spec_problem(spec) is None


def test_a_spec_only_an_int_accepts_is_accepted_too():
    """``d`` is a good format for a count and no format at all for a mass.
    Judging a spec on the float alone would refuse what an author means."""
    assert spec_problem('d') is None
    assert as_text(12, 'd') == '12'
    assert as_text(1.5, 'd') == '1.5'      # unusable there, so the plain number


@pytest.mark.parametrize('spec, says', [
    ('q', "Unknown format code 'q'"),
    ('', 'it is empty'),
    ('   ', 'it is empty'),
    (7.4, 'it must be text'),
    (None, 'it must be text'),
])
def test_a_spec_that_cannot_be_used_says_why(spec, says):
    assert says in spec_problem(spec)


def test_the_floats_complaint_is_the_one_reported():
    """A float and an int are both tried, and the float's objection is kept:
    'for object of type int' reads as a riddle under a document whose spec
    was written for a mass."""
    assert "type 'float'" in spec_problem('q')


def test_a_spec_is_never_stripped():
    """A leading space is the format flag that holds a column for a minus
    sign, so stripping one would quietly change what the document asked."""
    assert as_text(1.5, ' .4f') == ' 1.5000'
    assert as_text(-1.5, ' .4f') == '-1.5000'


@pytest.mark.parametrize('value, spec, written', [
    (4.0386641e-03, '.3e', '4.039e-03'),
    (4.0386641e-03, '7.4f', ' 0.0040'),      # the default, on a small number
    (4.0386641e-03, '.4g', '0.004039'),
    (12474.0, '.4g', '1.247e+04'),
    (0.8713, '.1%', '87.1%'),
])
def test_a_number_is_written_as_the_spec_says(value, spec, written):
    assert as_text(value, spec) == written


@pytest.mark.parametrize('value, spec', [
    (1.5, 'q'),             # a spec that cannot be used
    (1.5, None),            # none at all
    (1.5, ''),              # an empty one
    ('n/a', '5.2f'),        # a value that is no number
])
def test_what_cannot_be_formatted_is_written_plainly(value, spec):
    """Never raises. A value class answers for what it cannot do, and a
    document carrying the number unformatted beats a run that ends."""
    assert as_text(value, spec) == str(value)
