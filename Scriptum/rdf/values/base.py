"""The Value wrapper: one flat surface over the concrete value classes."""

from .date_value import DateValue
from .file_value import FileValue
from .number_value import FloatValue
from .number_value import IntegerValue
from .length_value import LengthValue
from .number_value import NumberValue
from .text_value import TextValue, StringValue
from .table_value import TableValue
from .color_value import ColorValue
from .image_value import ImageValue, AnimationValue
from .namevalues_value import NameValue


class Value:
    """A typed value, as a back end sees it.

    ``Value`` is a **wrapper, not a base class**: it holds a concrete value
    object (``DateValue``, ``TableValue``, ``StringValue``, ...) as
    ``self.object`` and exposes the flat surface every consumer relies on --
    ``type``, ``subtype``, ``tostring``, ``content`` and ``load()``. The
    concrete classes share no base class and agree by convention only; see
    *The Value wrapper and its duck-typed protocol* on the values board.

    It is built with its type **already decided**. The loader
    (``Scriptum/rdf/loader/fills.py``) reads a fill's shape and the target's
    namespace, picks the class, constructs the object and calls this with the
    result; nothing here inspects a string to find out what it is. The ``.rdf``
    text format needed such a guess -- a line offered nothing else to go on,
    so ``Value`` matched prefixes (``file:``, ``date:``, a unit suffix, ...) and
    fell through to a literal number -- and that parser went with the format.
    Every delimiter collision of the old value grammar went with it: nothing
    splits on ``+``, ``=`` or ``:``, so ``file: a+b.png`` is an ordinary path.

    ``type`` is the dispatch result a back end branches on: ``file``,
    ``parfile``, ``str``, ``datetime``, ``int``, ``float``, ``length``,
    ``color``, ``numbering``, ``readfrom``, ``newsection``. ``subtype`` is the
    file flavour -- ``image``, ``video``, ``text``, ``table``, ``parameterfile``,
    ``unclear`` -- and ``None`` for anything that is not a file. ``tostring``
    says whether ``str(value)`` may be used as the replacement text; when it is
    false ``str()`` returns ``''`` so a file value never leaks its filename into
    the document.
    """

    def __init__(self, type, object, tostring, subtype=None):
        self.type = type
        self.object = object
        self.subtype = subtype
        self.tostring = tostring
        self.content = None

    def applyActions(self, actions):
        if hasattr(self.object,'applyActions'):
            self.object.applyActions(actions)

    def load(self):
        """Load the content of this value from whatever source it comes from.

        Fills ``self.content`` and returns it too, so ``value.load()`` reads
        either way. (Two call sites in the back ends used the return value
        while there was none: a parfile fill in a Word paragraph rendered the
        word 'None', and a text-file fill on a slide would have raised.)
        """
        if hasattr(self.object,'content'):
            self.content = self.object.content
        else:
            self.content = str(self)
        return self.content

    def words(self) -> str:
        """What this value says where *words* are wanted.

        A modifier that names no value class of its own carries words -- the
        ``description`` of a picture or a table, a placeholder of a text
        block (docs/rdf.md, *What a modifier carries*) -- and ``str()``
        cannot be asked for them: it is ``''`` for every file-backed value,
        on purpose, so that a filename never leaks into a document. A caption
        read from a text file or from a parameter file therefore went blank
        wherever a consumer wrote ``str(modifier)``.

        A text file says its content and a parameter file its parameter --
        typed as the reader left it, so written through ``str()``; either
        one that is not there says so, as a fill does. A value that is
        placed rather than written -- a picture, a table, a colour -- has no
        words and says nothing.
        """
        if self.tostring:
            return str(self)
        if self.type == 'parfile' or (self.type == 'file'
                                      and self.subtype == 'text'):
            if not self.object.exists:
                return f'file {self.object.filename!r} not found'
            return str(self.load())
        return ''

    def __repr__(self) -> str:
        return f'{self.type} {self.object!r}'

    def __str__(self) -> str:
        if self.tostring:
            return str(self.object)
        return ''
