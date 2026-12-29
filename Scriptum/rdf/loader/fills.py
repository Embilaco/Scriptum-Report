#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

"""A fill's value, and its modifiers.

A value is either a **scalar**, typed by YAML::

    - head: Serving             # the string
    - report:version: 1.0       # the float
    - rf2: ''                   # the empty string

or a **mapping** with exactly one source key, plus modifiers::

    - image:generic:
        file: instruction1.png
        description: instruction one
        width: 4cm

Quoting stops carrying type information, which retires the format's easiest
mistake: ``.head=Serving`` fell through to the literal-number branch and came
out ``invalid``, surfacing in the finished document rather than at parse time,
while ``.head='Serving'`` worked.

What still chooses the value *class* is the **target namespace** -- ``image:``,
``text:``, ``table:``, ``video:`` and the target ``color``. That is semantic
and deliberate, not a leftover of the line syntax: the mapping says where the
bytes come from, the namespace says what they are. For a bare name the name
itself is the selector, which is what ``target.split(':')[0]`` amounted to in
the text format.

Source keys and their companions
--------------------------------
============  ============================  =========================
source key    replaces                      companions
============  ============================  =========================
``file``      ``file:path``                 --
``parfile``   ``parfile:path:name``         ``parameter`` (required)
``date``      ``date:spec[:format]``        ``format``
``from``      ``@row1``                     --
``text``      an explicit string            --
``rows``      *reserved, not implemented*   --
============  ============================  =========================

A colour takes ``parfile`` and ``text`` only, and is resolved while loading.

More than one source key in an entry is an error. Everything that is not the
source key or one of its companions is a modifier.

``numbering``, a counter, was a source key until version 5 of the format. It
is refused by name wherever a value is read, rather than taken for a modifier.

``file``, ``parfile``, ``text`` and ``from`` take text. ``date`` also takes a
number, a timestamp, because that is how an author naturally writes one and
the value class takes the parts as they are; the parts are never composed back
into the text format's ``date:spec:'fmt'`` and re-split.

Lengths are recognised by modifier name
---------------------------------------
The text format decided a value was a length by looking at its last two
characters, anywhere it appeared, which cannot tell the measurement ``4cm``
from the string ``"4cm"``. The modifiers that take a length are a known set,
so **those names parse their value as a length and nothing else does**, and a
unit is mandatory: ``width: 4`` is an error rather than four of something
implied. Naming them is what makes that check possible at all -- the loader
knows a length was meant, so it can say the unit is missing.

``inch`` is accepted alongside ``cm``/``mm``/``in``/``pt``, closing a split
where the same spelling worked in one place and not the other: ``LengthValue``
has always understood it and ``Tag.getLength`` tests for it, so ``width=4inch``
worked in a template tag, while a value line tested only the last *two*
characters, so ``4inch`` ended in ``ch``, missed the length branch and fell
through to ``invalid``.
"""

import re

from ..common import getCorrectFile
from ..values import (
    AUTO,
    AnimationValue,
    ColorValue,
    DateValue,
    FileValue,
    FloatValue,
    ImageValue,
    IntegerValue,
    LengthValue,
    NameValue,
    StringValue,
    TableValue,
    TextValue,
    Value,
    is_auto,
    spec_problem,
)
from .document import ELSE_KEY, IF_KEY, TEST_KEY, THEN_KEY
from .nodes import describe, is_mapping, is_null, is_scalar, is_sequence, items

#: In the order they are listed to an author who used none of them.
SOURCE_KEYS = ("file", "parfile", "text", "date", "from", "rows")

#: What is said about ``numbering``, here and in the test of an ``_if_``.
NUMBERING_REMOVED = (
    "'numbering' was removed from the format with version 5. Let the Word "
    "template number its own paragraphs and captions; for a list of chapters "
    "in PowerPoint see docs/rdf.md, Section slides"
)

#: The source keys that can hold a colour, which is a word or two of text.
COLOUR_SOURCES = ("parfile", "text")

#: What a colour may look like, for the messages that refuse one.
_COLOUR_FORMS = (
    "Write a name (red, steelblue), "
    'six hex digits with or without "#" (ff0000), or rgb(255,0,0).'
)

#: source key -> keys that belong to it rather than being modifiers.
#:
#: ``format`` belongs to three of them and means the same thing every time:
#: how *this one value* is written. A strftime pattern beside a ``date``, a
#: number format beside a ``parfile`` or beside the ``file`` of a table -- and
#: for those two it is the only thing that formats at all: a number read out of
#: a file is written as the file wrote it unless this says otherwise.
#: ``floatformat`` says how a float the document itself carries is written, one
#: spec being unable to suit a mass and a count at once.
COMPANIONS = {
    "file": ("format",),
    "parfile": ("parameter", "format"),
    "date": ("format",),
}

#: Modifier names whose value is a length. A closed set, which is the whole
#: reason a missing unit can be diagnosed instead of silently becoming a number.
LENGTH_MODIFIERS = frozenset({"width", "height", "top", "left", "bottom", "right"})

UNITS = ("cm", "mm", "in", "pt", "inch")

LENGTH = re.compile(r"^[-+]?(?:\d+\.?\d*|\.\d+)\s*(?:cm|mm|in|pt|inch)$", re.I)

#: Target namespace -> the class that carries a file of that kind.
_FILE_CLASSES = {
    "image": ImageValue,
    "text": TextValue,
    "video": AnimationValue,
}

#: Namespaces that choose a value class of their own. A modifier named
#: anything else -- `description` on an image, `placeholder:one` in a text
#: block -- carries **words**, and is read as text. It used to be read with
#: its own name as the selector, which named no class, so `{file: notes.txt}`
#: on such a modifier came out as "unclear what to do" instead of the file's
#: content.
_SELECTORS = frozenset(_FILE_CLASSES) | {"color", "table"}

#: Selectors with no empty value. A text can be the empty string; there is no
#: empty picture, video, table or colour, so a value of one of these chosen by
#: a test whose branch is missing fills nothing and leaves the template's own.
_NO_EMPTY = frozenset({"image", "video", "table", "color"})


def selector_for(address):
    """The namespace that chooses the value class.

    A bare name has no namespace, so the name itself selects -- ``color`` is
    a colour, and that is what the text format's ``target.split(':')[0]``
    came to for a single-segment target.
    """
    return address.namespace or address.name


def read(
    node, selector, source, settings, diagnostics, path, modifiers=True, dry=False
):
    """Read one value. Returns ``(Value, actions)``, or ``(None, {})``.

    ``actions`` are the modifier values, already applied to the value object
    for the types that take them (tables read their caption from one).

    ``dry`` is for the branch of an ``_if_`` that is not taken: errors are
    reported there, warnings are not.
    """
    if is_sequence(node):
        diagnostics.error(
            "a value cannot be a sequence: a sequence is a body, and a fill "
            "has none. Inline tabular data would take the mapping form.",
            node=node,
            filename=source.filename,
            path=path,
        )
        return None, {}

    if is_mapping(node) and _is_conditional(node):
        return _from_condition(
            node, selector, source, settings, diagnostics, path, modifiers, dry
        )

    if is_mapping(node):
        return _from_mapping(
            node, selector, source, settings, diagnostics, path, modifiers, dry
        )

    value = _from_scalar(node, selector, source, settings, diagnostics, path)
    return value, {}


# ------------------------------------------------------ conditional values


def _is_conditional(node):
    """Whether a value mapping is an ``_if_``: one of its keys is that key."""
    return any(
        isinstance(key_node.value, str) and key_node.value.lower() == IF_KEY
        for key_node, _ in node.value
    )


def _from_condition(
    node, selector, source, settings, diagnostics, path, modifiers, dry
):
    """A value chosen by a test, when the document is read. ::

        report:status:
          _if_:
            _test_: {parfile: run.nv, parameter: Status, is: done}
            _then_: Final
            _else_: Draft

    The same keys as the ``_if_`` entry of ``_content_``, with a **value** in
    each branch where the entry has a sequence of entries -- which is what
    lets it stand in ``_global_``, a mapping, where the entry is refused. A
    branch is read as the fill would read it, so it takes every form a value
    takes, an ``_if_`` included. The branch not taken is read dry: checked
    for errors, silent about warnings.

    A taken branch that is missing, or written with no value, fills the empty
    string and says so (decided 2026-12-29); ``''`` written out is the way to
    ask for that without a word. A picture, video, table or colour has no
    empty value, so for those a missing branch fills nothing, with a warning,
    and the template keeps what it has (decided 2026-12-29).
    """
    # conditions reads its operands with this module, so it is imported here
    from . import conditions

    def report(message, at):
        diagnostics.error(message, node=at, filename=source.filename, path=path)

    def warn(message, at, where=path):
        if not dry:
            diagnostics.warning(message, node=at, filename=source.filename, path=where)

    known = (TEST_KEY, THEN_KEY, ELSE_KEY)

    if_key = if_node = None
    for key, key_node, value_node in items(node, source, diagnostics, path):
        if key.lower() == IF_KEY and if_node is None:
            if_key, if_node = key_node, value_node
            continue
        report(
            f"{key!r} stands beside {IF_KEY}. A value chosen by a test is the "
            f"{IF_KEY} alone: what each branch fills goes into "
            f"{THEN_KEY} and {ELSE_KEY}.",
            key_node,
        )
    if if_node is None:
        return None, {}

    if not is_mapping(if_node):
        report(
            f"{IF_KEY} takes a mapping of {', '.join(known)}, not {describe(if_node)}",
            if_node,
        )
        return None, {}

    inner = path + (IF_KEY,)
    parts = {}
    for key, part_key, part_node in items(if_node, source, diagnostics, inner):
        name = key.lower()
        if name not in known:
            report(
                f"{key!r} is not a key of {IF_KEY}. Known: {', '.join(known)}", part_key
            )
        elif name in parts:
            report(
                f"{key!r} is written twice: keys are read without regard to case",
                part_key,
            )
        else:
            parts[name] = (part_key, part_node)

    result = None
    if TEST_KEY not in parts:
        report(
            f"{IF_KEY} needs a {TEST_KEY}: the value to ask about and what is "
            "asked of it, such as {parfile: run.nv, parameter: Status, is: done}",
            if_key,
        )
    else:
        where = inner + (TEST_KEY,)
        result = conditions.evaluate(
            parts[TEST_KEY][1],
            source,
            settings,
            diagnostics,
            where,
            lambda message, at: warn(message, at, where),
        )

    def given(name):
        return name in parts and not is_null(parts[name][1])

    if THEN_KEY not in parts and ELSE_KEY not in parts:
        report(f"{IF_KEY} needs a branch: {THEN_KEY}, {ELSE_KEY} or both", if_key)

    chosen = None, {}
    for name, taken in ((THEN_KEY, result is True), (ELSE_KEY, result is False)):
        if not given(name):
            continue
        value, actions = read(
            parts[name][1],
            selector,
            source,
            settings,
            diagnostics,
            inner + (name,),
            modifiers,
            dry or not taken,
        )
        if taken:
            chosen = value, actions

    if result is None:
        return None, {}

    name = THEN_KEY if result else ELSE_KEY
    if given(name):
        return chosen
    state = "true" if result else "false"
    if selector in _NO_EMPTY:
        warn(
            f"the test is {state} and there is no {name}, so nothing is filled "
            f"here: there is no empty {selector}, and the template's own stays "
            "as it is.",
            if_key,
        )
        return None, {}
    warn(
        f"the test is {state} and there is no {name}, "
        "so this is filled with the empty string. Write "
        f"{name}: '' to ask for that without this warning.",
        if_key,
    )
    return Value("str", StringValue(""), tostring=True), {}


# ---------------------------------------------------------------- scalars


def _from_scalar(node, selector, source, settings, diagnostics, path):

    def report(message):
        diagnostics.error(message, node=node, filename=source.filename, path=path)

    if selector == "color":
        return _colour(node, report)

    raw = source.value(node)

    if raw is None:
        report(
            'this needs a value. Note that a value starting with "#" is a '
            "YAML comment unless it is quoted."
        )
        return None

    if isinstance(raw, bool):
        report(
            "true and false are not values this format uses. Quote it if "
            "you meant the word."
        )
        return None

    if isinstance(raw, str):
        return Value("str", StringValue(raw), tostring=True)
    if isinstance(raw, int):
        return Value("int", IntegerValue(raw), tostring=True)
    if isinstance(raw, float):
        return Value("float", FloatValue(raw, settings), tostring=True)

    report(f"{raw!r} is not a value this format knows")
    return None


def _colour(node, report):
    """A colour is read from the node's **raw text**, not its typed value.

    Under the 1.2 core schema an all-digit hex is an integer: ``123456``
    arrives as ``123456`` and -- worse -- ``012345`` as ``12345``, the leading
    zero gone and the colour silently wrong. The node still holds exactly what
    was written, so reading that makes YAML's typing irrelevant here.

    Which is what lets the ``#`` be dropped. ``ColorValue`` has always treated
    it as optional, but without this a bare hex would sometimes be a string and
    sometimes a mangled number, so ``ff0000`` is now simply the way to write
    one -- and it needs no quoting, where ``#ff0000`` does: unquoted, the
    ``#`` makes the rest of the line a YAML comment.

    An unrecognised colour is **reported**. ColorValue still degrades to black,
    because a colour has nowhere to put an explanatory sentence, but the
    fallback was previously the whole story: a typo produced a black element
    and nothing anywhere said why. The loader has a diagnostic channel, so it
    uses it.
    """
    written = node.value.strip() if isinstance(node.value, str) else ""

    if not written:
        report(
            'a colour needs a value. Note that "#ff0000" unquoted is a '
            "YAML comment -- write ff0000, which needs no quoting."
        )
        return None

    colour = ColorValue(written)
    if not colour.valid:
        hint = ""
        if written.lower().startswith("rgb(") and not written.endswith(")"):
            hint = (
                " Inside a flow mapping {...} the commas in rgb(...) split "
                "it into separate entries, so it must be quoted there."
            )
        report(f"{written!r} is not a colour. {_COLOUR_FORMS}{hint}")
        return None

    return Value("color", colour, tostring=False)


# ---------------------------------------------------------------- mappings


def _from_mapping(node, selector, source, settings, diagnostics, path, modifiers, dry):

    def report(message, at=node):
        diagnostics.error(message, node=at, filename=source.filename, path=path)

    pairs = items(node, source, diagnostics, path)
    if not pairs:
        if not node.value:
            report("this needs a value")
        return None, {}

    entries = {}
    for key, key_node, value_node in pairs:
        name = key.lower()
        if name in entries:
            # `items` refuses a key repeated letter for letter; `width` and
            # `Width` are the same key too, and the second used to win without
            # a word. The first is kept and the run says so -- a warning and
            # not an error (decided 2026-12-22), where a test, whose operands
            # decide what is in the document, refuses it.
            if not dry:
                diagnostics.warning(
                    f"{key!r} is ignored: keys are read without regard to case, "
                    f"and {entries[name][0]!r} at line "
                    f"{entries[name][1].start_mark.line + 1} is the same key. "
                    "The first one is used.",
                    node=key_node,
                    filename=source.filename,
                    path=path,
                )
            continue
        entries[name] = (key, key_node, value_node)

    if "numbering" in entries:
        report(NUMBERING_REMOVED, at=entries["numbering"][1])
        return None, {}

    found = [key for key in entries if key in SOURCE_KEYS]
    if not found:
        if len(pairs) == 1 and is_null(pairs[0][2]):
            # One key, no value: overwhelmingly an unquoted value that ends in
            # ':' (YAML reads it as a nested key) or was written {word}. The
            # key is the text the author meant, so it is quoted back whole.
            written = pairs[0][0]
            report(
                "this reads as a mapping with one key and no value. An "
                "unquoted value ending in ':' does that, and so does "
                f"{{word}}. If {written!r} is the text you meant, quote it: "
                f"'{written}:'"
            )
            return None, {}
        if selector == "text" and modifiers:
            # A text block carries its own text -- the paragraphs are in the
            # template -- so there is nothing for a source key to name. What
            # the document supplies is the placeholders standing inside it,
            # and those are modifiers. The exception is namespace-shaped on
            # purpose: for an image or a table the missing source really is
            # the mistake this message exists to catch, and it keeps saying so.
            actions = _read_modifiers(
                entries, set(), source, settings, diagnostics, path, report, dry
            )
            if not actions:
                return None, {}
            return Value("str", StringValue(""), tostring=True), actions

        known = COLOUR_SOURCES if selector == "color" else SOURCE_KEYS
        report(
            "a value needs one source key: "
            f"{', '.join(known)}. Found {', '.join(sorted(entries))}."
            + (
                " A text block takes its placeholders here instead, and no "
                "source: the block already carries its text."
                if selector == "text"
                else ""
            )
        )
        return None, {}
    if len(found) > 1:
        written = ", ".join(sorted(found))
        report(
            f"a value has one source key, not {len(found)}: {written}. "
            "Which of them the bytes come from is not decidable.",
            at=entries[sorted(found)[1]][1],
        )
        return None, {}

    key = found[0]
    companions = COMPANIONS.get(key, ())

    # A companion of a source that is not the one used says so plainly,
    # rather than being silently treated as a modifier and ignored. Once per
    # key the author wrote, naming every source it could have belonged to:
    # `format` belongs to three of them, and one report per owner said the
    # same thing three times over.
    for name in dict.fromkeys(n for names in COMPANIONS.values() for n in names):
        if name not in entries or name in companions:
            continue
        owners = [repr(other) for other, names in COMPANIONS.items() if name in names]
        belongs = (
            owners[0]
            if len(owners) == 1
            else ", ".join(owners[:-1]) + f" or {owners[-1]}"
        )
        report(
            f"{name!r} belongs to {belongs}, which this value does not use",
            at=entries[name][1],
        )

    if selector == "color":

        def warn(message, at):
            if not dry:
                diagnostics.warning(
                    message, node=at, filename=source.filename, path=path
                )

        # None here is not always a mistake -- a parameter that is not there
        # is a warning -- so what else the author wrote is still checked.
        value = _colour_from_source(key, entries, source, settings, report, warn, dry)
    else:
        value = _build(
            key, entries, selector, source, settings, diagnostics, path, report
        )
        if value is None:
            return None, {}

    consumed = {key, *companions}

    if not modifiers:
        # A modifier's own value takes a source and nothing else. Saying so is
        # the point: silently ignoring the extra keys would drop what the
        # author wrote, which is the failure mode this format exists to end.
        for name in entries:
            if name in consumed:
                continue
            report(
                f"{name!r} is a modifier of a modifier. A modifier takes a "
                "source and no modifiers of its own -- one attached here "
                "would hang where nothing reads it.",
                at=entries[name][1],
            )
        return value, {}

    actions = _read_modifiers(
        entries, consumed, source, settings, diagnostics, path, report, dry
    )
    if actions and value is not None:
        value.applyActions(actions)
    return value, actions


def _colour_from_source(key, entries, source, settings, report, warn, dry):
    """A colour that is read from somewhere: ``{parfile: c.nv, parameter: Brand}``.

    Resolved **here**, to the same :class:`ColorValue` a colour written
    directly becomes, because the back ends paint nothing else. A found value
    that is no colour is therefore refused like a directly written one, at its
    line. A file or a parameter that is not there is missing input, which never
    ends a run: it is a warning, and ``None``, so the text keeps the colour the
    template gives it. Black would be a colour nobody asked for.

    The value is what **the file wrote** (:meth:`NameValue.lookup`), for the
    reason :func:`_colour` reads the node: the reader types a parameter, which
    makes ``012345`` a number and ``00e100`` a float.

    A branch of an ``_if_`` that is not taken (*dry*) is checked for what it
    says and not for what it would find, as an include is there: the file is
    not opened.
    """
    _, key_node, value_node = entries[key]

    if key not in COLOUR_SOURCES:
        report(
            f"a colour cannot come from {key!r}. Write it directly, or take it "
            "from a parameter file: {parfile: ..., parameter: ...}",
            at=key_node,
        )
        return None

    for name in (key, "parameter") if key == "parfile" else (key,):
        if name not in entries:
            report(f"{key!r} needs {name!r}")
            return None
        node = entries[name][2]
        if not is_scalar(node) or is_null(node):
            report(f"{name!r} takes a single value, not {describe(node)}", at=node)
            return None

    if key == "text":
        return _colour(value_node, lambda message: report(message, at=value_node))

    if "format" in entries:
        report(
            "'format' says how a number is written, and a colour is read as "
            "the file wrote it. Leave it out.",
            at=entries["format"][1],
        )
        return None

    written = value_node.value.strip()
    if not written:
        report(f"{key!r} needs text", at=value_node)
        return None
    if dry:
        return None

    parameter_node = entries["parameter"][2]
    filename, exists = getCorrectFile(written, False, settings.datadir)
    parameter = NameValue(filename, exists, settings, str(source.value(parameter_node)))
    unpainted = "so it paints nothing and the text keeps the template's colour"
    try:
        state, text = parameter.lookup()
    except (OSError, UnicodeDecodeError) as error:
        # a folder, no permission, not UTF-8: as good as not there
        warn(f"{written!r} cannot be read ({error}), {unpainted}", value_node)
        return None
    if state == "nofile":
        warn(f"{written!r} is not there, {unpainted}", value_node)
        return None
    if state == "noparameter" or text is None:
        warn(
            f"{parameter.parameter!r} is not in {written!r}, {unpainted}",
            parameter_node,
        )
        return None

    text = text.strip()
    colour = ColorValue(text)
    if not colour.valid:
        shown = text if len(text) <= 40 else text[:37] + "..."
        unclosed = parameter.unclosed()
        report(
            f"{parameter.parameter!r} in {written!r} is {shown!r}, which is not "
            f"a colour. {_COLOUR_FORMS}"
            + (" Its opening quote is not closed." if unclosed else ""),
            at=parameter_node,
        )
        return None
    return Value("color", colour, tostring=False)


def _build(key, entries, selector, source, settings, diagnostics, path, report):
    _, _, value_node = entries[key]

    def scalar(name, required=True):
        """A companion's text, or None."""
        if name not in entries:
            if required:
                report(f"{key!r} needs {name!r}")
            return None
        node = entries[name][2]
        if not is_scalar(node) or is_null(node):
            report(f"{name!r} must be a single value, not {describe(node)}", at=node)
            return None
        return source.value(node)

    if key == "rows":
        # Checked before the shape, so inline table data -- which is naturally
        # written as a sequence -- gets told it is reserved rather than told
        # its sequence is the wrong shape.
        report(
            "inline table data is reserved but not implemented; load the "
            'table from a file with "file:" for now',
            at=value_node,
        )
        return None

    if not is_scalar(value_node) or is_null(value_node):
        report(
            f"{key!r} takes a single value, not {describe(value_node)}", at=value_node
        )
        return None

    written = source.value(value_node)
    if isinstance(written, str):
        written = written.strip()
    # A timestamp is a number to an author and to the value class alike;
    # everything else takes text.
    takes_numbers = key == "date" and not isinstance(written, bool)
    if not (isinstance(written, str) and written) and not (
        takes_numbers and isinstance(written, (int, float))
    ):
        report(f"{key!r} needs text", at=value_node)
        return None

    if key == "file":
        ok, spec = _number_spec(entries, scalar, report)
        if not ok:
            return None
        if spec is not None and selector != "table":
            report(
                "'format' says how a number is written, and a table is "
                "the only file here that holds numbers. A length modifier "
                "takes its own unit, and words are written as they stand.",
                at=entries["format"][1],
            )
            return None
        value = _file(written, selector, settings)
        if spec is not None:
            # TableValue carries the spec CSVTable reads; the slot is None
            # until this, a table's cells standing as its file wrote them
            # unless the document says how they are written.
            value.object.floatformat = spec
        return value

    if key == "parfile":
        parameter = scalar("parameter")
        if parameter is None:
            return None
        assert isinstance(written, str)  # only date takes numbers
        ok, spec = _number_spec(entries, scalar, report)
        if not ok:
            return None
        filename, exists = getCorrectFile(written, False, settings.datadir)
        loaded = NameValue(filename, exists, settings, str(parameter), format=spec)
        return Value("parfile", loaded, tostring=False, subtype=loaded.subtype)

    if key == "text":
        return Value("str", StringValue(written), tostring=True)

    if key == "from":
        # Meaningful as a table modifier: the caption is read out of the table
        # itself. The name is lowercased, as it was when written '@row1'.
        assert isinstance(written, str)  # only date takes numbers
        return Value("readfrom", written.lower(), tostring=False)

    return _date(written, entries, scalar, settings, report, value_node)


def _file(written, selector, settings):
    filename, exists = getCorrectFile(written, False, settings.datadir)
    if selector == "table":
        loaded = TableValue(filename, exists, settings)
    else:
        loaded = _FILE_CLASSES.get(selector, FileValue)(filename, exists)
    return Value("file", loaded, tostring=False, subtype=loaded.subtype)


def _number_spec(entries, scalar, report):
    """``(ok, spec)`` -- the ``format`` companion read as a number format.

    ``ok`` is false only when the author wrote a ``format`` that cannot be
    used, which is reported here and ends the fill rather than being carried
    into the document: a spec is checked once, where it was written, the way
    a strftime pattern beside a ``date`` is. ``spec`` is ``None`` when none
    was written, and the setting then decides as before.
    """
    if "format" not in entries:
        return True, None

    spec = scalar("format", required=False)
    if spec is None:  # not a single value; already said
        return False, None

    if is_auto(spec):
        return True, AUTO

    problem = spec_problem(spec)
    if problem:
        # An unquoted 7.4f is text to YAML and an unquoted 7.4 is a number,
        # which is the one mistake here worth a hint of its own.
        hint = (
            ""
            if isinstance(spec, str)
            else " Quote it: YAML reads an unquoted 7.4 as a number."
        )
        report(
            f"'format' {spec!r} is not a number format: {problem}. It is "
            "a Python format spec such as '7.4f', '.3e' or '.4g', or "
            "'auto' to have one chosen from the numbers." + hint,
            at=entries["format"][2],
        )
        return False, None
    return True, spec


def _date(written, entries, scalar, settings, report, value_node):
    """A :class:`DateValue` from its parts: the spec, and the pattern beside it.

    Nothing is composed. The text format packed the two into ``date:spec:'fmt'``
    and DateValue split it again on ``:`` -- which, once YAML had consumed the
    quotes around a date string, split the time inside it too
    (``'12/15/22 14:24:59'`` read as 14:00 with the pattern ``24:59``). The
    parts go to the class as parts.

    **What does not read as a date is refused here, not degraded.** DateValue
    keeps the house rule of never raising -- an unreadable spec becomes the
    epoch, a pattern strftime rejects falls back to ``dateformat`` -- but it
    flags both (``valid``, ``problem``), and a document is the one place where
    silently printing ``01. Jan 1970`` is worse than stopping: three translated
    fixtures did exactly that for a pattern written in the ``date`` slot before
    anyone noticed. So the common fingerprints are named, with the form that
    was meant, and the rest is reported as DateValue words it.
    """
    pattern = None
    if "format" in entries:
        pattern = scalar("format", required=False)
        if pattern is None:
            return None
        if not isinstance(pattern, str) or not pattern.strip():
            report(
                "'format' needs text: a strftime pattern such as "
                "'%d. %b %Y -- %H:%M:%S'",
                at=entries["format"][2],
            )
            return None

    if isinstance(written, str) and "%" in written:
        report(
            f"{written!r} looks like a strftime pattern written in the "
            "'date' slot. 'date' takes what to evaluate -- now, today, a "
            "timestamp or a date -- and the pattern goes beside it: "
            f"{{date: today, format: {written!r}}}",
            at=value_node,
        )
        return None

    date = DateValue(written, settings, format=pattern)
    if not date.valid:
        report(date.problem, at=value_node)
        return None
    return Value("datetime", date, tostring=True)


# --------------------------------------------------------------- modifiers


def _read_modifiers(
    entries, consumed, source, settings, diagnostics, path, report, dry
):
    actions = {}
    for name, (written, _key_node, value_node) in entries.items():
        if name in consumed:
            continue

        if name in LENGTH_MODIFIERS:
            value = _length(name, value_node, source, settings, diagnostics, path)
        else:
            # A modifier's own selector is its namespace, so 'image:poster'
            # carries an image -- but only where that namespace names a class;
            # anything else is words. Nested modifiers are refused: a modifier
            # of a modifier would be attached where nothing reads it.
            namespace = name.split(":")[0]
            value, _ = read(
                value_node,
                namespace if namespace in _SELECTORS else "text",
                source,
                settings,
                diagnostics,
                path + (written,),
                modifiers=False,
                dry=dry,
            )

        if value is not None:
            actions[name] = value
    return actions


def _length(name, node, source, settings, diagnostics, path):

    def report(message):
        diagnostics.error(message, node=node, filename=source.filename, path=path)

    if not is_scalar(node) or is_null(node):
        report(f"{name} is a length, not {describe(node)}")
        return None

    written = source.value(node)
    if not isinstance(written, str) or not LENGTH.match(written.strip()):
        report(
            f"{name} needs a length with a unit: {', '.join(UNITS)}. Got {written!r}."
        )
        return None

    length = LengthValue(written.strip())
    # a length writes its own number and unit: `floatformat` was copied
    # here and never read, and it now says only how a float the document
    # itself carries is written
    return Value("length", length, tostring=True)


__all__ = [
    "COLOUR_SOURCES",
    "COMPANIONS",
    "LENGTH_MODIFIERS",
    "NUMBERING_REMOVED",
    "SOURCE_KEYS",
    "UNITS",
    "read",
    "selector_for",
]
