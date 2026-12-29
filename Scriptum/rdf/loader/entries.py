#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

"""Walking ``_content_`` into a tree of entries.

Every item of a content sequence is a **mapping with exactly one key**, and
that key is an address. What the entry *is* comes from the kind of its value,
not from a keyword::

    - section:title:            # sequence -> a container, with a body
        - head: A pudding       # scalar   -> a fill
        - image:main:           # mapping  -> a fill with an explicit source
            file: pudding.jpg
    - BackCover:                # null     -> a container with an empty body

The two cases cannot collide, because a container never carries a value and a
fill never carries children. Marking the difference with a ``type:`` key would
be ceremony on every line of a format whose commonest entry is a two-word fill.

Nesting is the ladder
---------------------
Depth in ``_content_`` **is** depth in the document type's namespace ladder,
counted in containers -- a fill is a target inside its parent, not a level of
its own. Three rules of the text format retire rather than being reimplemented:

* **Gaps become impossible.** Nesting at depth 2 requires writing the depth-1
  parent, so "skipping a level" has no spelling.
* **Mixing roots has no spelling either**, there being no absolute form to
  disagree with the relative one.
* **Re-opening a root is not expressible, and is not needed.** Restating
  ``section:a`` was how the text format *returned* to a section it had left.
  Under nesting you never leave it, so a second ``- section:a:`` entry means
  what it says: a second instance. That is the sharpest edge when converting
  existing documents -- ``rdf_repeatSection.rdf`` opens ``section:a`` three
  times to add children in three passes, and translating it line by line would
  produce three sections.

Markers are transparent
-----------------------
A marker names a position in the template, not a level and not an instance. So
it takes no id -- two ``marker:content`` entries in one section refer to the
same tag -- and it does not scope numbering: adds inside it count against the
enclosing container, as the text parser's ``checkPath`` did, markers never
having been part of a path.

Includes splice
---------------
``_include_`` contributes its file's entries in its own position, read with
this walk's depth, path, counters and marker. A fragment therefore has no
absolute form to jump with: it lands where it was asked for, which is what
makes it reusable in more than one place.

Conditions splice too
---------------------
``_if_`` evaluates its ``_test_`` when the document is read and contributes
the entries of the branch that holds -- ``_then_`` or ``_else_`` -- in its own
position, exactly as an include does: this walk's depth, path, counters and
marker. So only what is taken is numbered, and the document reads as if the
other branch had not been written.

It is still **checked**. The branch not taken is walked dry -- with a copy of
the counters, no include followed, no warning said -- and thrown away, so
that a mistake in it is reported now and not on the day the condition flips.
A document with mistakes is refused as a whole, and a branch is part of the
document.
"""

import glob
import os
import re

from ..namespaces import SECTION_NAMESPACES
from . import addresses, conditions, fills
from .addresses import Address
from .document import (
    CONTENT_KEY,
    ELSE_KEY,
    GLOBAL_KEY,
    IF_KEY,
    INCLUDE_KEY,
    TEST_KEY,
    THEN_KEY,
    read_fragment,
)
from .nodes import (
    YamlSource,
    describe,
    is_mapping,
    is_null,
    is_scalar,
    is_sequence,
    items,
    sequence,
)


class Entry:
    """Base: where it is, and which marker it sits in."""

    __slots__ = ("address", "marker", "node", "path")

    def __init__(self, address, node, path, marker=None):
        self.address = address
        self.node = node
        #: Canonical addresses of the enclosing ladder containers, outermost
        #: first. Markers are not in it, matching the path a task carries.
        self.path = tuple(path)
        #: puretag of the enclosing marker, or None. An entry with one is an
        #: *add*: it materialises a new element at that marker rather than
        #: filling one the template already contains.
        self.marker = marker

    @property
    def canonical_path(self):
        return tuple(a.canonical for a in self.path)

    def __repr__(self):
        return f"{type(self).__name__}({self.address})"


class Container(Entry):
    """A section, subsection or slide: a level of the ladder, with a body."""

    __slots__ = ("children",)

    def __init__(self, address, node, path, children, marker=None):
        super().__init__(address, node, path, marker)
        self.children = children


class Marker(Entry):
    """A position in the template, and the things to add there."""

    __slots__ = ("children",)

    def __init__(self, address, node, path, children, marker=None):
        super().__init__(address, node, path, marker)
        self.children = children


class Fill(Entry):
    """A target and its value. An *add* when :attr:`marker` is set."""

    __slots__ = ("actions", "value", "value_node")

    def __init__(self, address, node, path, value_node, value, actions, marker=None):
        super().__init__(address, node, path, marker)
        self.value_node = value_node
        #: The built :class:`~Scriptum.rdf.values.Value`.
        self.value = value
        #: Modifier name -> Value, already applied to :attr:`value` for the
        #: types that read them.
        self.actions = actions


# --------------------------------------------------------------- the walk


class _Context:
    """What stays the same across one file's entries.

    Carried as one object rather than six parameters because an include adds
    two more -- the stack of files currently open, and how deep the nesting
    goes -- and threading those through every walk function by hand is how a
    parameter gets passed in the wrong order.
    """

    __slots__ = (
        "diagnostics",
        "dry",
        "include_depth",
        "ladder",
        "open_files",
        "settings",
        "source",
    )

    def __init__(
        self,
        source,
        ladder,
        settings,
        diagnostics,
        open_files=(),
        include_depth=0,
        dry=False,
    ):
        self.source = source
        self.ladder = ladder
        self.settings = settings
        self.diagnostics = diagnostics
        #: Absolute paths of the files whose entries enclose this one.
        self.open_files = tuple(open_files)
        self.include_depth = include_depth
        #: True inside the branch of an ``_if_`` that is not taken: entries
        #: are checked and thrown away. Errors are still errors there;
        #: warnings are not said, and no include is followed.
        self.dry = dry

    def within(self, source, filename):
        """A context for a file included from this one."""
        return _Context(
            source,
            self.ladder,
            self.settings,
            self.diagnostics,
            self.open_files + (filename,),
            self.include_depth + 1,
            self.dry,
        )

    def checking(self):
        """This context, for a branch that is checked and not taken."""
        if self.dry:
            return self
        return _Context(
            self.source,
            self.ladder,
            self.settings,
            self.diagnostics,
            self.open_files,
            self.include_depth,
            dry=True,
        )

    def error(self, message, node, path):
        self.diagnostics.error(
            message, node=node, filename=self.source.filename, path=path
        )

    def warning(self, message, node, path):
        # A warning says something in the document came to nothing, and a
        # branch that is not taken is not in the document.
        if self.dry:
            return
        self.diagnostics.warning(
            message, node=node, filename=self.source.filename, path=path
        )


def read_content(content_node, source, settings, diagnostics):
    """Walk a ``_content_`` sequence into a list of entries.

    Returns ``[]`` when the document type is unknown -- that is already
    reported by the settings schema, and guessing a ladder would bury it under
    a page of consequences.
    """
    if content_node is None:
        return []

    ladder = SECTION_NAMESPACES.get(settings.documenttype)
    if ladder is None:
        return []

    context = _Context(
        source, ladder, settings, diagnostics, open_files=(_absolute(source.filename),)
    )
    return _read_sequence(
        content_node,
        context,
        depth=0,
        path=(),
        display=(CONTENT_KEY,),
        counters={},
        marker=None,
    )


def _read_sequence(node, context, depth, path, display, counters, marker):
    entries = []
    for item in sequence(node):
        result = _read_entry(item, context, depth, path, display, counters, marker)
        if result is None:
            continue
        # An include splices: it contributes its file's entries here, in its
        # own position, rather than a node of its own. So does an `_if_`,
        # with the entries of the branch it takes.
        if isinstance(result, list):
            entries.extend(result)
        else:
            entries.append(result)
    return entries


def _read_entry(node, context, depth, path, display, counters, marker):

    def report(message, at=node, where=display):
        context.error(message, at, where)

    if not is_mapping(node):
        report(
            f"an entry is a mapping of one address to its value, not {describe(node)}"
        )
        return None

    pairs = items(node, context.source, context.diagnostics, display)
    if not pairs:
        # items() has already said why (duplicate key, or a key that is not
        # text). An empty mapping reaches here with nothing said.
        if not node.value:
            report("an entry needs an address")
        return None
    if len(pairs) > 1:
        written = ", ".join(repr(key) for key, _, _ in pairs)
        report(
            f"an entry has exactly one key, the address. Found {written}. "
            'Each one needs its own "-".',
            at=pairs[1][1],
        )
        return None

    key, key_node, value_node = pairs[0]
    here = display + (key,)

    if key.lower() == INCLUDE_KEY:
        return _read_include(
            value_node, key_node, context, depth, path, here, counters, marker
        )

    if key.lower() == IF_KEY:
        return _read_if(
            value_node, key_node, context, depth, path, here, counters, marker
        )

    if key.lower() in (TEST_KEY, THEN_KEY, ELSE_KEY):
        # Said here rather than left to the address rule, whose "cannot
        # begin with _" is true and tells the author nothing about where
        # the key they wrote does belong.
        report(
            f"{key} belongs inside {IF_KEY}, beside its other two keys: "
            f"{TEST_KEY}, {THEN_KEY}, {ELSE_KEY}. It is not an entry of "
            "its own.",
            at=key_node,
        )
        return None

    address = addresses.parse(
        key, key_node, context.source, context.diagnostics, display
    )
    if address is None:
        return None

    is_container = is_sequence(value_node) or is_null(value_node)

    if address.is_marker:
        return _read_marker(
            address,
            value_node,
            key_node,
            context,
            depth,
            path,
            here,
            counters,
            marker,
            is_container,
        )

    if is_container:
        return _read_container(
            address, value_node, key_node, context, depth, path, here, counters, marker
        )

    return _read_fill(
        address, value_node, key_node, context, path, display, here, counters, marker
    )


def _read_marker(
    address,
    value_node,
    key_node,
    context,
    depth,
    path,
    display,
    counters,
    marker,
    is_container,
):

    def report(message, at=key_node):
        context.error(message, at, display)

    if not is_container:
        report(
            f"{address.puretag} is a marker: its value is the sequence of "
            "things to add there, not a value of its own"
        )
        return None
    if not path:
        report(
            f"{address.puretag} needs a container around it. A marker is a "
            "position inside an element of the template, so there has to be "
            "an element for it to be inside."
        )
        return None
    if marker is not None:
        report(
            f"{address.puretag} is inside {marker}. A marker names one "
            "position; nesting a second inside it names no place at all."
        )
        return None

    # A marker addresses **instance 1** of its tag: the template holds one,
    # and two entries naming it mean the same place. It is numbered so it can
    # be looked up like anything else -- what it does not do is *count*, so a
    # second marker entry is still instance 1.
    numbered = address.numbered(1)

    children = (
        []
        if is_null(value_node)
        else _read_sequence(
            value_node,
            context,
            depth,
            path,
            display,
            counters,
            marker=numbered.canonical,
        )
    )

    return Marker(numbered, key_node, path, children, marker)


def _read_container(
    address, value_node, key_node, context, depth, path, display, counters, marker
):

    def report(message, at=key_node):
        context.error(message, at, display)

    if marker is not None:
        report(
            f"{address.puretag} is a container, and a marker adds elements "
            f"rather than levels. Move it out of {marker}."
        )
        return None

    if not _check_ladder(address, depth, context.ladder, value_node, report):
        return None

    if address.namespace and not context.ladder["mandatory"] and not address.child:
        # `slide:TitleSlide` is `TitleSlide`: one layout, one name, and one
        # count of its slides however each of them was written.
        context.warning(
            f"{address.namespace!r} is not needed in front of the layout name, "
            f"write {address.name!r} alone",
            key_node,
            display,
        )
        address = addresses.Address("", address.name)

    numbered = _next_id(address, counters)
    children = (
        []
        if is_null(value_node)
        else _read_sequence(
            value_node,
            context,
            depth + 1,
            path + (numbered,),
            display,
            # A fresh counter map: numbering is scoped to the parent path, so
            # section:a and section:c each count their own subsection:b.
            counters={},
            marker=None,
        )
    )

    return Container(numbered, key_node, path, children, marker)


def _read_fill(
    address,
    value_node,
    key_node,
    context,
    path,
    parent_display,
    display,
    counters,
    marker,
):
    if not path:
        context.error(
            f"{address.puretag} is a fill and needs a container around it. "
            f"{CONTENT_KEY} holds the elements of the document; a value goes "
            "inside one of them.",
            key_node,
            parent_display,
        )
        return None

    selector = fills.selector_for(address)
    errors = len(context.diagnostics)
    value, actions = fills.read(
        value_node,
        selector,
        context.source,
        context.settings,
        context.diagnostics,
        display,
        dry=context.dry,
    )
    if selector == "color" and len(context.diagnostics) == errors:
        # asked of the entry, not of the value: a colour whose parameter is
        # not there has none, and would paint nothing with one either
        context.warning(_bare_colour(address, value_node), key_node, display)

    if value is None:
        # Whatever was wrong is already reported. Dropping the entry keeps the
        # rest of the walk reporting on the document rather than on the hole.
        return None

    return Fill(
        _next_id(address, counters), key_node, path, value_node, value, actions, marker
    )


def _bare_colour(address, value_node):
    """What to say about a colour that stands as an entry of its own.

    A colour is a modifier of a text: both back ends paint the run a fill has
    just written, and a colour on its own has written none. So it does
    nothing, and is said rather than refused (decided 2026-12-22) -- the
    entry harms no document, but whoever wrote it expected to see it.
    """
    if is_mapping(value_node):
        # what names the colour, without the modifiers beside it
        written = ", ".join(
            f"{key.value}: {_flow(value.value)}"
            for key, value in value_node.value
            if key.value.lower() in (*fills.COLOUR_SOURCES, "parameter")
        )
        written = f"{{{written}}}"
    else:
        written = f"'{value_node.value.strip()}'"
    return (
        f"{address.puretag} paints nothing: a colour is a modifier of the "
        "text it paints, not an entry of its own. Write it beside that text: "
        f"{{text: ..., color: {written}}}"
    )


def _flow(text):
    """*text* as a value inside ``{...}``, quoted where it is not plain words."""
    text = text.strip()
    if re.fullmatch(r"[\w./\\-][\w ./\\-]*", text):
        return text
    return "'" + text.replace("'", "''") + "'"


# ------------------------------------------------------------- includes

#: How deep an include may nest. A cap catches a fan-out that is not a cycle
#: but is still a mistake; the number is the one the text format used.
MAX_INCLUDE_DEPTH = 10


def _read_include(
    value_node, key_node, context, depth, path, display, counters, marker
):
    """Splice a fragment's entries here. Returns a list, possibly empty.

    **Position places the content.** The fragment is read where the entry sits,
    with this walk's depth, path, counters and marker -- which is the whole of
    "a fragment is relative to its inclusion point". It has no absolute form to
    jump with, so it lands where it was asked for and nowhere else.

    That is the largest behavioural change from ``&include``. Today a fragment
    can restate any absolute path: ``rdf_big_tool01.rdf`` opens
    ``section:tool.subsection:tool`` and ``rdf_big_preparation01sub.rdf`` opens
    a ``subsubsection:`` three levels below the file that included it. Under
    nesting they carry only their own level and the caller decides where it
    attaches -- which is what makes a fragment reusable in more than one place,
    the stated purpose of includes.

    Sharing ``counters`` is what makes including one fragment twice work: the
    second copy continues the numbering, so its elements are distinct
    instances rather than duplicates of the first.

    **Nothing to include is a warning; a wrong include is an error.** A glob
    asks for whatever is there, and a fragment that exists is the right file
    whatever it holds -- so a glob matching no file and a fragment that is
    empty both splice nothing, say so once, and the document loads. An
    include with no value, and a path written out in full that is not there,
    are mistakes in the document and refuse it like any other.
    """
    if is_sequence(value_node) or is_mapping(value_node):
        context.error(
            f"{INCLUDE_KEY} takes one path or glob, not {describe(value_node)}",
            value_node,
            display,
        )
        return None

    pattern = context.source.value(value_node)
    if not isinstance(pattern, str) or not pattern.strip():
        context.error(
            f"{INCLUDE_KEY} needs a path or glob to include", value_node, display
        )
        return None
    pattern = pattern.strip()

    if context.dry:
        # In a branch that is not taken the include is checked for what it
        # says and not for what it would find: whether the file is there is
        # as likely as not the very thing the condition is about.
        return []

    if context.include_depth >= MAX_INCLUDE_DEPTH:
        context.error(
            f"includes nest more than {MAX_INCLUDE_DEPTH} deep, which is a "
            "mistake rather than a structure",
            value_node,
            display,
        )
        return None

    filenames = _resolve(pattern, context, value_node, display)
    if not filenames:
        return None

    spliced = []
    for filename in filenames:
        spliced.extend(
            _read_one_include(
                filename,
                pattern,
                context,
                value_node,
                depth,
                path,
                display,
                counters,
                marker,
            )
        )
    return spliced


def _resolve(pattern, context, node, display):
    """Filenames for *pattern*, sorted. ``[]`` when there is nothing to read.

    A literal path that does not exist is reported as an error; a glob that
    matches nothing is a warning.

    Relative to **the directory of the file doing the including**, so a set of
    fragments moves as a unit and a document does not depend on where the
    process happens to be running. ``&include`` resolved against the working
    directory, which made a report's meaning depend on how it was launched.
    """
    # abspath, not _absolute: this path becomes the fragment's filename and
    # is what its diagnostics print, so it keeps the case it was written in.
    base = os.path.dirname(os.path.abspath(context.source.filename))
    joined = pattern if os.path.isabs(pattern) else os.path.join(base, pattern)

    if any(character in pattern for character in "*?["):
        # Sorted, because glob returns filesystem order, which Python does not
        # guarantee -- and because order defines instance identity, the same
        # inputs could otherwise produce different addresses on different
        # machines, with nothing reporting it.
        matches = sorted(glob.glob(joined))
        if not matches:
            context.warning(
                f"{pattern!r} matched no files - nothing is included here",
                node,
                display,
            )
            return []
        return matches

    if not os.path.exists(joined):
        context.error(f"cannot find {pattern!r}", node, display)
        return []
    return [joined]


def _read_one_include(
    filename, pattern, context, node, depth, path, display, counters, marker
):
    absolute = _absolute(filename)

    if absolute in context.open_files:
        # A *stack*, not a set of everything seen: a file is a cycle only while
        # it is still open. Including one fragment twice as siblings is the
        # reuse the format exists for, and the text format's shared visited set
        # refused it -- the second include reported a cycle that was not one.
        context.error(
            f"{pattern!r} includes itself: {os.path.abspath(filename)}", node, display
        )
        return []

    source = YamlSource.from_path(filename, context.diagnostics, allow_empty=True)
    if source is None:
        return []

    if source.is_empty:
        # Positioned at the include, in the file doing the including: an
        # empty fragment has no line to point at, and the entry that asked
        # for it is where the author will look.
        name = os.path.basename(filename)
        matched = (
            "" if name == os.path.basename(pattern) else f" (matched by {pattern!r})"
        )
        context.warning(
            f"{name!r}{matched} is empty - nothing is included from it", node, display
        )
        return []

    fragment = read_fragment(source, context.diagnostics)
    if fragment is None:
        return []

    inner = context.within(source, absolute)
    return _read_sequence(fragment, inner, depth, path, display, counters, marker)


# ----------------------------------------------------------- conditions


def _read_if(value_node, key_node, context, depth, path, display, counters, marker):
    """Splice the branch of an ``_if_`` that holds. Returns a list.

    ::

        - _if_:
            _test_: {parfile: run.nv, parameter: Status, is: done}
            _then_: [...]
            _else_: [...]

    The value is a mapping of exactly those keys: ``_test_`` is required, and
    at least one branch -- an ``_if_`` with only ``_else_`` reads as *unless*.
    A branch is a sequence of entries, or nothing.

    The branch that holds is read like a fragment: where the entry sits, with
    this walk's depth, path, counters and marker. The other is read dry and
    dropped (module docstring, *Conditions splice too*). When the test itself
    is written wrongly neither holds, so both are only checked: the document
    is refused anyway, and its author gets every mistake in one pass.
    """

    def report(message, at=key_node):
        context.error(message, at, display)

    known = (TEST_KEY, THEN_KEY, ELSE_KEY)

    if not is_mapping(value_node):
        report(
            f"{IF_KEY} takes a mapping of {', '.join(known)}, not "
            f"{describe(value_node)}",
            at=value_node,
        )
        return None

    parts = {}
    for key, part_key, part_node in items(
        value_node, context.source, context.diagnostics, display
    ):
        name = key.lower()
        if name not in known:
            report(
                f"{key!r} is not a key of {IF_KEY}. Known: {', '.join(known)}",
                at=part_key,
            )
            continue
        if name in parts:
            report(
                f"{key!r} is written twice: keys are read without regard to case",
                at=part_key,
            )
            continue
        parts[name] = (part_key, part_node)

    result = None
    if TEST_KEY not in parts:
        report(
            f"{IF_KEY} needs a {TEST_KEY}: the value to ask about and what "
            "is asked of it, such as "
            "{parfile: run.nv, parameter: Status, is: done}"
        )
    else:
        result = conditions.evaluate(
            parts[TEST_KEY][1],
            context.source,
            context.settings,
            context.diagnostics,
            display + (TEST_KEY,),
            lambda message, node: context.warning(message, node, display + (TEST_KEY,)),
        )

    if THEN_KEY not in parts and ELSE_KEY not in parts:
        report(f"{IF_KEY} needs a branch: {THEN_KEY}, {ELSE_KEY} or both")

    spliced = []
    for name, taken in ((THEN_KEY, result is True), (ELSE_KEY, result is False)):
        if name not in parts:
            continue
        part_key, part_node = parts[name]
        if is_null(part_node):
            continue
        if not is_sequence(part_node):
            report(
                f"{name} is a sequence of entries, each starting with "
                f'"-", not {describe(part_node)}',
                at=part_node,
            )
            continue
        if taken:
            spliced = _read_sequence(
                part_node, context, depth, path, display + (name,), counters, marker
            )
        else:
            # a copy: what is checked here must not number what is kept
            _read_sequence(
                part_node,
                context.checking(),
                depth,
                path,
                display + (name,),
                dict(counters),
                marker,
            )
    return spliced


def _absolute(filename):
    """A path in the one spelling two names of the same file share.

    For the cycle check and nothing else (decided 2026-12-18). ``normcase``
    lowercases on Windows, which is what makes ``Part.yaml`` including
    ``part.yaml`` the cycle it is -- and what made every diagnostic inside a
    fragment print its path all in lower case while the root document printed
    its own as given, when this spelling was also used to *open* the fragment. A
    path that is shown to the author is built with ``abspath`` alone.
    """
    return os.path.normcase(os.path.abspath(filename))


# -------------------------------------------------------------- the rules


def _check_ladder(address, depth, ladder, value_node, report):
    order = ladder["order"]
    expected = ladder["names"].get(depth)

    if expected is None:
        report(f"nothing nests this deep. The ladder is: {' > '.join(order)}")
        return False

    if address.namespace == expected:
        return True

    # PowerPoint addresses a slide by its layout name, so a bare name is a
    # legal container there. Word's ladder is mandatory at every level.
    if not ladder["mandatory"] and not address.namespace:
        return True

    written = f"{address.namespace!r}" if address.namespace else "no namespace"
    hint = ""
    if is_null(value_node):
        # Overwhelmingly this is a fill whose value went missing rather than a
        # container someone meant to leave empty -- and a value opening with
        # '#' is the commonest way for it to go missing, YAML reading the rest
        # of the line as a comment.
        hint = (
            " An entry with no value is an empty container. To fill "
            "something with an empty string, write '' instead -- and note "
            'that a value starting with "#" is a YAML comment unless it '
            "is quoted."
        )
    elif is_sequence(value_node):
        hint = (
            " A sequence value is a body, so this reads as a container. "
            "A fill's value is a scalar or a mapping"
        )
        if all(is_scalar(item) for item in value_node.value):
            # A body of bare items is never right; a value that starts with
            # '- ' on its own line is the common way to get one by accident.
            hint += (
                " -- and a value that starts with '- ' reads as a list "
                "item, so quote it if it is text"
            )
        hint += "."
    report(
        f"{address.puretag} is at depth {depth}, where the namespace must "
        f"be {expected!r}, but it has {written}. "
        f"The ladder is: {' > '.join(order)}.{hint}"
    )
    return False


def _next_id(address, counters):
    """Number this instance within its parent path.

    Keyed on the *template* address, so instances of one blueprint are what
    get counted: two ``subsection:instruction`` under one section become
    ``::1`` and ``::2`` while a ``subsection:bc`` beside them starts at 1.
    """
    key = address.template
    counters[key] = counters.get(key, 0) + 1
    return address.numbered(counters[key])


def read_global(global_node, source, settings, diagnostics):
    """Read the ``_global_`` mapping into fills applied last, everywhere.

    **No ids.** A global fill is not an instance, it is a rule applied to every
    instance: ``global`` matches on ``puretag`` alone -- deliberately, since
    that is what lets it reach clones -- so numbering one would name something
    the match ignores. Markers are refused here for the mirror-image reason: a
    marker names a position inside one element, and there is no one element.
    """
    if global_node is None:
        return []

    result = []
    for key, key_node, value_node in items(
        global_node, source, diagnostics, (GLOBAL_KEY,)
    ):
        if key.lower() == IF_KEY:
            # Decided 2026-12-18. `_global_` is a mapping, so the key could
            # stand here once and never twice; its branches would have to be
            # mappings where the ones in `_content_` are sequences; and a
            # global fill has no position, where a condition is read where
            # it stands. Refused in words of its own, the address rule
            # having nothing useful to say about it. What stands here
            # instead is a value chosen by a test (decided 2026-12-29,
            # fills._from_condition), and the message points at it.
            diagnostics.error(
                f"{IF_KEY} is not read in {GLOBAL_KEY} as an entry: a global "
                "fill is applied everywhere. Let the test choose the value "
                f"instead -- report:status: {{{IF_KEY}: {{{TEST_KEY}: ..., "
                f"{THEN_KEY}: Final, {ELSE_KEY}: Draft}}}} -- or write the "
                f"condition in {CONTENT_KEY}, around the entries it decides.",
                node=key_node,
                filename=source.filename,
                path=(GLOBAL_KEY,),
            )
            continue

        address = addresses.parse(key, key_node, source, diagnostics, (GLOBAL_KEY,))
        if address is None:
            continue

        if address.is_marker:
            diagnostics.error(
                f"{address.puretag} names a position inside one element, and "
                f"{GLOBAL_KEY} applies to every element. Put the marker in "
                f"{CONTENT_KEY}, where there is an element for it to be in.",
                node=key_node,
                filename=source.filename,
                path=(GLOBAL_KEY,),
            )
            continue

        selector = fills.selector_for(address)
        errors = len(diagnostics)
        value, actions = fills.read(
            value_node, selector, source, settings, diagnostics, (GLOBAL_KEY, key)
        )
        if selector == "color" and len(diagnostics) == errors:
            diagnostics.warning(
                _bare_colour(address, value_node),
                node=key_node,
                filename=source.filename,
                path=(GLOBAL_KEY, key),
            )
        if value is None:
            continue

        result.append(Fill(address, key_node, (), value_node, value, actions))

    return result


# ------------------------------------------------------------- traversal


def walk(entries):
    """Yield every entry in document order, depth first.

    Order is significant: both back ends iterate the task list in order, and
    PPTX carries a current-slide position through it.
    """
    for entry in entries:
        yield entry
        if isinstance(entry, (Container, Marker)):
            yield from walk(entry.children)


__all__ = [
    "MAX_INCLUDE_DEPTH",
    "Address",
    "Container",
    "Entry",
    "Fill",
    "Marker",
    "read_content",
    "read_global",
    "walk",
]
