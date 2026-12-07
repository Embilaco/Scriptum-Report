# tests the one place a number format spec is read and applied

from _setup_values import *

from Scriptum.rdf.values import (as_text, auto_spec, is_auto, # pyright: ignore[reportMissingImports]
                                 spec_problem)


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
    (4.0386641e-03, '7.4f', ' 0.0040'),      # the old default, on a small one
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


# ----------------------------------------------------------------- auto

@pytest.mark.parametrize('spec', ['auto', 'AUTO', 'Auto', ' auto '])
def test_auto_is_recognised_whatever_the_case(spec):
    assert is_auto(spec) is True


@pytest.mark.parametrize('spec', ['.3f', '', None, 'automatic', 7.4])
def test_anything_else_is_not_auto(spec):
    assert is_auto(spec) is False


@pytest.mark.parametrize('values, spec', [
    ([0.3, 1.2, 1.3], '.1f'),              # what the file wrote, no more
    ([87.5, 100.0], '.1f'),
    ([4.0386641e-03], '.6f'),              # ten places wanted, six allowed
    ([1.2345678], '.6f'),
    ([4.0386641e-03, 12474.0], '.6f'),     # the widest cell decides
    ([1.2e-07, 3.4e-07], '.3e'),           # six places would show nothing
    ([1.2e-06], '.3e'),                    # and six would show only 0.000001
    ([0.00025], '.5f'),                    # written within the cap, so kept
    ([0.0, 0.0], '.1f'),
    ([12474, 8], 'd'),                     # whole numbers stay whole
    ([], None),
    (['n/a', None], None),
    ([float('inf'), float('nan')], None),
])
def test_a_run_of_numbers_gets_the_spec_it_deserves(values, spec):
    assert auto_spec(values) == spec


def test_auto_never_rounds_a_number_past_recognition():
    """A value the cap cuts to fewer than two significant digits takes the
    whole run to e-notation: at six places 1.2e-07 is '0.000000' and 1.2e-06
    is '0.000001', which no longer says which millionth it was. A number
    written within the cap is kept however short it is -- '0.3' is one
    significant digit and also the whole truth about the cell."""
    spec = auto_spec([1.2e-07, 3.4e-07])

    assert [as_text(v, spec) for v in (1.2e-07, 3.4e-07)] == ['1.200e-07',
                                                              '3.400e-07']


def test_auto_on_one_value_is_a_run_of_one():
    """Which is what turns eleven digits of a parameter into four, and leaves
    a number that was written short exactly as it was."""
    assert as_text(4.0386641e-03, 'auto') == '0.004039'
    assert as_text(3.141, 'auto') == '3.141'
    assert as_text(12474, 'auto') == '12474'
    assert as_text('n/a', 'auto') == 'n/a'
