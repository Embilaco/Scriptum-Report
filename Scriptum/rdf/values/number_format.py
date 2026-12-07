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
"""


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
    if not isinstance(spec, str) or not spec.strip():
        return str(value)
    try:
        return format(value, spec)
    except (ValueError, TypeError):
        return str(value)
