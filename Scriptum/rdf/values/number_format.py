#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

"""How a number is written: one spec, understood in one place.

A spec is Python's own -- ``'7.4f'``, ``'.3e'``, ``'.4g'``, ``'.1%'`` -- which
is what the ``floatformat`` setting has always held. Two functions, so that
every route a number takes into a document agrees both on what a spec means
and on what an unusable one does:

:func:`spec_problem` is the loader's. A spec is checked once, where the author
wrote it, and a bad one is reported with the document's own line -- the same
treatment ``datetimeformat`` and a ``format`` beside a date already get. It
was the missing half: ``floatformat: 'q'`` was read as plain text and surfaced
as ``ValueError: Unknown format code 'q'`` from the middle of a render, while
the very same spec in a table cell was swallowed by a bare ``except`` and left
the cell its raw text. Two routes, two behaviours, neither of them a message.

:func:`as_text` is the value classes'. By then a spec has been checked and a
number still has to come out, so it writes the number plainly rather than
raising -- the house rule for every value class.

A document may also write ``auto`` where a spec goes, and :func:`auto_spec`
answers it from the numbers themselves -- see there for the rule.
"""

from decimal import Decimal, InvalidOperation
from math import isfinite

#: The word a document writes in place of a spec to have one chosen for it.
AUTO = 'auto'

#: The most decimals ``auto`` writes. A report is read, not measured: past
#: six places the digits are noise in a document and the column is wide
#: enough to break the page. An author who wants more writes the spec.
DECIMALS_CAP = 6

#: Significant digits of the e-notation ``auto`` falls back on.
SIGNIFICANT = 4

#: How many significant digits of the smallest number must survive the cap
#: before ``auto`` stays with decimal places. Two, because one is a number
#: rounded past recognition: 1.2e-06 at six places is 0.000001, which says
#: the mass is a millionth and no longer says what millionth.
MIN_SIGNIFICANT = 2


def is_auto(spec):
    """Whether *spec* asks for one to be chosen from the numbers."""
    return isinstance(spec, str) and spec.strip().lower() == AUTO


def _decimals_needed(value):
    """How many decimals *value* needs to come out as it went in.

    Read off Python's shortest round-trip form rather than counted: ``0.3``
    needs one place and ``4.0386641E-03`` ten, and ``repr`` is what knows
    the difference between a number that was written short and one that
    happens to be close to a round figure.
    """
    try:
        exponent = Decimal(repr(float(value))).as_tuple().exponent
    except (InvalidOperation, ValueError, OverflowError):
        return 0
    return max(0, -int(exponent)) if isinstance(exponent, int) else 0


def auto_spec(values):
    """The spec a run of numbers is best written with: their own precision.

    ``auto`` keeps what the data says and no more. The decimals are the most
    any one value needs to come out as it was written, capped at
    :data:`DECIMALS_CAP`, and the whole run gets that one spec -- so a column
    still aligns, and nothing invents precision the file never carried. A
    column of ``0.3`` and ``1.2`` stays ``0.3`` and ``1.2``, where the
    ``7.4f`` default makes it `` 0.3000`` and `` 1.2000``; a mass written
    ``4.0386641E-03`` comes out ``0.004039`` instead of eleven digits.

    Two answers are not a count of decimals. A run of whole numbers is
    written as whole numbers (``d``), a float being the only thing with a
    fractional part to show. And where the cap would round the smallest
    number past recognition -- fewer than :data:`MIN_SIGNIFICANT` digits of
    it left, so ``1.2e-07`` is ``0.000000`` and ``1.2e-06`` is ``0.000001``
    -- the whole run goes to e-notation instead, since a column of zeros is
    not a shorter table but a wrong one.

    ``None`` for nothing to format: no numbers, or none that are finite.
    """
    numbers = [v for v in values
               if isinstance(v, (int, float)) and not isinstance(v, bool)
               and isfinite(v)]
    if not numbers:
        return None

    if all(isinstance(v, int) for v in numbers):
        return 'd'

    decimals = min(max(_decimals_needed(v) for v in numbers), DECIMALS_CAP)
    if any(_too_small_for(v, decimals) for v in numbers):
        return f'.{SIGNIFICANT - 1}e'
    return f'.{decimals}f'


def _too_small_for(value, decimals):
    """Whether *decimals* places leave too little of *value* to read.

    Only a value the cap cut short can be too small: one written within the
    cap comes out exactly as it went in, however few digits that is -- `0.3`
    at one place is one significant digit and is also the whole truth about
    the cell. For the ones that were cut, the test is on what survives rather
    than on rounding to zero: at six places 1.2e-06 does not vanish, it
    becomes 0.000001, which has dropped the one digit that said *which*
    millionth it was.
    """
    if not value or _decimals_needed(value) <= decimals:
        return False
    try:
        adjusted = Decimal(repr(float(value))).adjusted()
    except (InvalidOperation, ValueError, OverflowError):
        return False
    return decimals + adjusted + 1 < MIN_SIGNIFICANT


def spec_problem(spec):
    """What is wrong with *spec* as a number format, or ``None``.

    A float **and** an int are tried, and the spec passes if either accepts
    it: ``'d'`` is a good format for a count and no format at all for a mass,
    and judging it on the float alone would refuse what the author means.

    The spec is kept exactly as written. A leading space is the format flag
    that holds a column for a minus sign, so stripping one would quietly
    change what a document asked for.
    """
    if not isinstance(spec, str):
        return 'it must be text'
    if not spec.strip():
        return 'it is empty'

    problem = None
    for probe in (1.5, 12):
        try:
            format(probe, spec)
            return None
        except (ValueError, TypeError) as error:
            # the float's complaint is the one to keep: it is the kind of
            # number the spec is usually for, and 'for object of type int'
            # reads as a riddle under a document that formats a mass
            problem = problem or str(error)
    return problem


def as_text(value, spec):
    """*value* written with *spec* -- or as Python writes it, if it cannot be.

    Never raises. A spec the loader has passed cannot fail here; the fallback
    is for the ways a spec arrives unchecked -- read out of a text file, or a
    value class built by hand in a notebook -- where a document carrying the
    number unformatted beats a run that ends. A value that is not a number
    gets the same treatment, so a parameter that reads as text is handed back
    as the text it is.
    """
    if is_auto(spec):
        # one value is a run of one: the cap still applies, which is what
        # turns eleven digits of a parameter into four
        spec = auto_spec([value])
    if not isinstance(spec, str) or not spec.strip():
        return str(value)
    try:
        return format(value, spec)
    except (ValueError, TypeError):
        return str(value)
