#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

"""The test of an ``_if_``: a value, and what is asked of it.

::

    - _if_:
        _test_: {parfile: SomeParameters.nv, parameter: ValueX, is: 1}
        _then_:
          - subsection:run2:
              - table:results: {file: run2.csv}
        _else_:
          - text:note: 'ValueX is not 1.'

``_test_`` is a value mapping as a fill writes it -- one source key and its
companions -- with one or more **operators** beside it where a fill has its
modifiers. :func:`evaluate` answers ``True``, ``False``, or ``None`` when the
test itself is written wrongly (which is reported, and refuses the document).
What ``_if_`` does with the answer is in ``entries``.

The source
----------
``parfile`` with ``parameter`` -- a parameter out of a file, the case the
construct exists for; ``file`` -- whether a file is there, and nothing
else; and ``date``. ``from`` and ``rows`` name nothing a
test could ask about and are refused, and so is ``text``: a text the
document itself carries is known when the document is written, so a test
of it decides nothing (decided 2026-12-18, 19:57).

What may be asked depends on the source (decided 2026-12-18, 18:48):

* a **file** is asked ``exists`` only. What a file *says* is not a test:
  one asks for a parameter in a file, or whether the file is there.
* a **date** is a moment, not a text. ``is``, ``isnot`` and ``in`` take the
  name of a weekday or of a month -- ``is: Monday``, ``in: [Saturday,
  Sunday]``, ``is: December`` -- and the four ordering operators take a
  date, both sides being compared as moments. ``today`` is the day from its
  first second, on either side, so a day is asked for as a range:
  ``{date: today, atleast: 2026-12-18, atmost: 2026-12-18}``. A ``format``
  changes neither kind of answer and is refused.

The operators
-------------
===============  =============================================  =========
operator         true when                                      operand
===============  =============================================  =========
``exists``       the file -- and the parameter -- is there,     yes / no
                 or with ``no`` is not
``is``           the value equals the operand                   a scalar
``isnot``        it does not                                    a scalar
``in``           it equals one of the operands                  a list
``greaterthan``  it is greater                                  a number
``lessthan``     it is less                                     a number
``atleast``      it is greater or equal                         a number
``atmost``       it is less or equal                            a number
===============  =============================================  =========

(For a ``date`` the scalar is a weekday or month name and the number a
date; see *The source* above.)

Several operators in one test must **all** hold, which is what gives a range
without an operator of its own: ``{atleast: 1, lessthan: 10}``.

Three rules, each decided on 2026-12-18
---------------------------------------
**Numbers compare as numbers, words without regard to case.** Where both
sides read as a number they are compared as numbers, so ``is: 1``,
``is: '1'`` and ``is: 1.0`` all match a parameter written ``1``; otherwise
both are text, stripped and case-folded, so ``is: completed`` matches
``COMPLETED``.

**A parameter is compared as the file wrote it**, not as a fill would write
it (``NameValue.lookup``): a fill turns a run of 9, 10 or 13 digits into a
date, and a comparison against that would move with ``datetimeformat``.

**Missing is false, and said.** A file or a parameter that is not there
makes the test false with a WARNING, whatever the operator -- ``isnot``
included, which would otherwise be true of a value nobody read. The one
operator that asks about exactly this is ``exists``, and a test carrying it
is not warned about: there, missing is the answer. The same goes for a value
that is no number under an ordering operator: false, with a warning. A
non-number written *in the document* as the operand of one is a mistake in
the document, and an error.

Like everything in ``rdf`` this is a leaf: its siblings and the value
classes, nothing of a back end.
"""

import re

from ..values import DateValue
from . import fills
from .nodes import describe, is_mapping, is_null, is_scalar, is_sequence, items

#: In the order they are listed to an author.
OPERATORS = (
    "exists",
    "is",
    "isnot",
    "in",
    "greaterthan",
    "lessthan",
    "atleast",
    "atmost",
)

#: The sources a test can ask about.
SOURCES = ("parfile", "file", "date")

#: source key -> the keys that belong to it in a test. Narrower than a
#: fill's: ``format`` says how a value is *written*, and a test compares
#: what the file wrote, or a date as the moment it is.
COMPANIONS = {
    "parfile": ("parameter",),
}

#: What a date is asked by name. English, whatever the locale: a document
#: must not mean something else on another machine.
WEEKDAYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)
MONTHS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)

_ORDERING = {
    "greaterthan": lambda value, operand: value > operand,
    "lessthan": lambda value, operand: value < operand,
    "atleast": lambda value, operand: value >= operand,
    "atmost": lambda value, operand: value <= operand,
}

#: A decimal number, with or without exponent. Narrower than ``float()``,
#: which also takes ``1_000``, ``nan`` and ``infinity`` -- none of which an
#: author comparing a parameter means.
_NUMBER = re.compile(r"^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$")

_YES = frozenset({"yes", "on", "1"})
_NO = frozenset({"no", "off", "0"})


def number(value):
    """*value* as a float where it reads as a number, else ``None``."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and _NUMBER.match(value.strip()):
        return float(value.strip())
    return None


def same(value, operand):
    """Equal as numbers where both are numbers, else as case-folded text."""
    left, right = number(value), number(operand)
    if left is not None and right is not None:
        return left == right
    return str(value).strip().casefold() == str(operand).strip().casefold()


def evaluate(node, source, settings, diagnostics, path, warn):
    """Evaluate a ``_test_`` mapping: ``True``, ``False``, or ``None``.

    ``None`` means the test is written wrongly; every reason is recorded as
    an error before returning. *warn* is ``warn(message, node)`` and is how a
    test that is written rightly and cannot be decided says so.
    """

    def report(message, at=node):
        diagnostics.error(message, node=at, filename=source.filename, path=path)

    if not is_mapping(node):
        report(
            "a test is a value and what is asked of it, written as a "
            f"mapping, not {describe(node)}: "
            "{parfile: run.nv, parameter: Status, is: done}"
        )
        return None

    pairs = items(node, source, diagnostics, path)
    if not pairs:
        if not node.value:
            report(
                "a test needs a source and an operator: "
                "{parfile: run.nv, parameter: Status, is: done}"
            )
        return None

    ok = True
    entries = {}
    for written, key_node, value_node in pairs:
        name = written.lower()
        if name in entries:
            # `items` reports a key repeated letter for letter; keys are
            # read without regard to case, so `is` and `IS` are a repeat as
            # well, and letting the second win would decide a condition by
            # an operand the author may not know is in play.
            report(
                f"{written!r} is written twice: keys are read without "
                f"regard to case, and {entries[name][0]!r} is the same "
                "key",
                at=key_node,
            )
            ok = False
            continue
        entries[name] = (written, key_node, value_node)

    # ---------------------------------------------------------- the source
    found = [key for key in entries if key in fills.SOURCE_KEYS]
    key = None
    if "numbering" in entries:
        report(fills.NUMBERING_REMOVED, at=entries["numbering"][1])
        ok = False
    elif not found:
        report(
            f"a test needs one source key: {', '.join(SOURCES)}. "
            f"Found {', '.join(sorted(entries))}."
        )
        ok = False
    elif len(found) > 1:
        report(
            f"a test has one source key, not {len(found)}: {', '.join(sorted(found))}",
            at=entries[sorted(found)[1]][1],
        )
        ok = False
    elif found[0] not in SOURCES:
        why = (
            "A text the document carries is known when it is written, "
            "so a test of it decides nothing. "
            if found[0] == "text"
            else ""
        )
        report(
            f"{found[0]!r} cannot be tested. {why}A test asks about one "
            f"of: {', '.join(SOURCES)}",
            at=entries[found[0]][1],
        )
        ok = False
    else:
        key = found[0]

    companions = COMPANIONS.get(key, ()) if key is not None else ()

    # ------------------------------------------------- what else is written
    operators = [name for name in entries if name in OPERATORS]
    for name, (written, key_node, _) in entries.items():
        if name in fills.SOURCE_KEYS or name in OPERATORS or name in companions:
            continue
        if "numbering" in entries:
            continue  # said above; what stood beside it is not looked at
        if name == "format" and key in ("file", "parfile"):
            report(
                "'format' says how a number is written, and a test "
                "compares what the file wrote. Leave it out.",
                at=key_node,
            )
        elif name == "format" and key == "date":
            report(
                "'format' says how a date is written, and a test asks "
                "about the date itself: its weekday or month by name "
                "(is: Monday), or whether it is before or after another "
                "(atleast: 2027-01-01). Leave it out.",
                at=key_node,
            )
        elif key is not None and any(name in names for names in COMPANIONS.values()):
            report(f"{written!r} does not belong to {key!r}", at=key_node)
        else:
            report(
                f"{written!r} is not an operator. Known: {', '.join(OPERATORS)}",
                at=key_node,
            )
        ok = False

    if not operators:
        report(
            "a test needs an operator - what is asked of the value. "
            f"Known: {', '.join(OPERATORS)}"
        )
        ok = False

    # -------------------------------------------------------- the operands
    operands = {}
    for name in operators:
        if key == "file" and name != "exists":
            report(
                f"{entries[name][0]!r} cannot be asked of a file. A test "
                "asks whether a file is there - 'exists' - or about a "
                "parameter in one: 'parfile' with 'parameter'.",
                at=entries[name][1],
            )
            ok = False
            continue
        operand = _operand(name, entries[name][2], key, source, settings, report)
        if operand is _WRONG:
            ok = False
        else:
            operands[name] = operand

    # ----------------------------------------------------------- the value
    value = None
    if key is not None:
        wanted = {name: entries[name] for name in (key, *companions) if name in entries}
        value = fills._build(
            key, wanted, "text", source, settings, diagnostics, path, report
        )
        if value is None:
            ok = False

    if not ok:
        return None
    assert value is not None  # every path to a None value set ok = False

    present, text, absent = _subject(key, value, entries)
    if key == "parfile" and (problem := value.object.unclosed()):
        warn(problem, entries[key][2])

    results = []
    if "exists" in operands:
        results.append(present == operands["exists"])

    others = [name for name in operators if name != "exists"]
    if others and not present:
        # `exists` is the one operator that asks about this. A test carrying
        # it has its answer; any other is false, and says why.
        if "exists" not in operands:
            warn(f"{absent}, so the test is false", entries[key][2])
        return False

    for name in others:
        operand = operands[name]
        if key == "date":
            moment = _moment(value.object, written_spec=entries[key][2].value)
            if name == "is":
                results.append(_named(moment, operand))
            elif name == "isnot":
                results.append(not _named(moment, operand))
            elif name == "in":
                results.append(any(_named(moment, item) for item in operand))
            else:
                results.append(_ORDERING[name](moment, operand))
        elif name == "is":
            results.append(same(text, operand))
        elif name == "isnot":
            results.append(not same(text, operand))
        elif name == "in":
            results.append(any(same(text, item) for item in operand))
        else:
            read = number(text)
            if read is None:
                warn(
                    f"{_shown(text)} is not a number, so {name!r} cannot be "
                    "decided and the test is false",
                    entries[name][2],
                )
                return False
            results.append(_ORDERING[name](read, operand))

    return all(results)


# ------------------------------------------------------------- the parts

#: An operand that was reported and cannot be used. ``None`` is not free for
#: this: nothing here returns it as an operand, but a sentinel says so.
_WRONG = object()


def _moment(date, written_spec):
    """The datetime a :class:`DateValue` stands for, as a test compares it.

    ``today`` is the day, so it starts at midnight: ``DateValue`` keeps the
    clock time for it and only *writes* the date, which would make
    ``{date: today, atmost: 2026-12-18}`` false all through the 18th.
    Datetimes are compared, not their timestamps -- the same order, and no
    trouble with a date before 1970, which Windows will not turn into one.
    """
    moment = date.dt
    if isinstance(written_spec, str) and written_spec.strip().lower() == "today":
        moment = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    return moment


def _named(moment, name):
    """Is *moment* on the weekday, or in the month, that *name* is."""
    kind, index = name
    return (moment.weekday() if kind == "weekday" else moment.month - 1) == index


def _name(value):
    """``('weekday', n)`` or ``('month', n)`` for a name, else ``None``.

    The full name or its first three letters, in any case.
    """
    if not isinstance(value, str):
        return None
    word = value.strip().lower()
    for kind, names in (("weekday", WEEKDAYS), ("month", MONTHS)):
        for index, full in enumerate(names):
            if word == full or (len(word) == 3 and word == full[:3]):
                return kind, index
    return None


def _operand(name, node, key, source, settings, report):
    """The operand of one operator, typed, or ``_WRONG`` after reporting."""

    def scalar(item, what):
        if not is_scalar(item) or is_null(item):
            report(f"{what} needs a single value, not {describe(item)}", at=item)
            return _WRONG
        value = source.value(item)
        if isinstance(value, bool):
            report(
                "true and false are not values this format uses. Quote "
                "it if you meant the word.",
                at=item,
            )
            return _WRONG
        return value

    if name == "exists":
        if key not in (None, "file", "parfile"):
            report(
                f"'exists' asks whether a file or a parameter is there, "
                f"and {key!r} is neither",
                at=node,
            )
            return _WRONG
        value = scalar(node, "'exists'")
        if value is _WRONG:
            return _WRONG
        word = str(value).strip().lower()
        if word in _YES:
            return True
        if word in _NO:
            return False
        report(f"'exists' wants yes or no, not {value!r}", at=node)
        return _WRONG

    if name == "in":
        if not is_sequence(node):
            report(
                "'in' takes a list of values: in: [done, finished], not "
                f"{describe(node)}",
                at=node,
            )
            return _WRONG
        if not node.value:
            report("'in' needs at least one value to compare with", at=node)
            return _WRONG
        values = [scalar(item, "an item of 'in'") for item in node.value]
        if any(v is _WRONG for v in values):
            return _WRONG
        if key == "date":
            values = [
                _date_name(v, item, report)
                for v, item in zip(values, node.value, strict=True)
            ]
            if any(v is _WRONG for v in values):
                return _WRONG
        return values

    value = scalar(node, f"{name!r}")
    if value is _WRONG:
        return _WRONG

    if key == "date":
        if name in ("is", "isnot"):
            return _date_name(value, node, report)
        # A bare weekday or month name is refused before it is parsed:
        # python-dateutil reads 'Monday' as a date of its own choosing, and
        # the answer would then depend on whether it is installed.
        other = None if _name(value) else DateValue(value, settings)
        if other is None or not other.valid:
            report(
                f"{name!r} compares a date with a date, and {value!r} is "
                "not one. Write it as 2027-01-01, as today or now, or as "
                "a Unix timestamp.",
                at=node,
            )
            return _WRONG
        return _moment(other, written_spec=value)

    if name in ("is", "isnot"):
        return value

    read = number(value)
    if read is None:
        report(f"{name!r} compares numbers, and {value!r} is not one", at=node)
        return _WRONG
    return read


def _date_name(value, node, report):
    found = _name(value)
    if found is None:
        report(
            f"{value!r} is not the name of a weekday or of a month, which "
            "is what a date is asked with is, isnot and in: is: Monday, "
            "is: December. To compare it with another date, use "
            "greaterthan, lessthan, atleast or atmost.",
            at=node,
        )
        return _WRONG
    return found


def _subject(key, value, entries):
    """``(present, text, absent)`` -- what the test is asked about.

    *absent* is the sentence for the warning when it is not there, in the
    words the document used: the file as written, not the path it resolved
    to, which belongs to the machine.
    """
    written = entries[key][2].value

    if key == "parfile":
        state, text = value.object.lookup()
        if state == "found":
            return True, text, ""
        if state == "nofile":
            return False, None, f"{written!r} is not there"
        return False, None, (f"{value.object.parameter!r} is not in {written!r}")

    if key == "file":
        # asked `exists` and nothing else, so there is no text to hand back
        return value.object.exists, None, f"{written!r} is not there"

    # a `date` is always there: the document carries it
    return True, str(value), ""


def _shown(text):
    """A value for a message: quoted, and cut where it runs long."""
    text = str(text).strip()
    return repr(text if len(text) <= 40 else text[:37] + "...")


__all__ = ["MONTHS", "OPERATORS", "SOURCES", "WEEKDAYS", "evaluate", "number", "same"]
