"""Value subpackage exposing common value classes.

Values are the singletons to get info from rdf (config) and put it to elements (result =
pptx/docx...)
"""

from .base import Value
from .color_value import ColorValue
from .date_value import DateValue
from .file_value import FileValue
from .image_value import AnimationValue, ImageValue
from .length_value import LengthValue
from .namevalues_value import NameValue
from .number_format import AUTO, as_text, auto_spec, is_auto, spec_problem
from .number_value import FloatValue, IntegerValue, NumberValue
from .table_value import Table, TableValue
from .text_value import StringValue, TextValue

__all__ = [
    "AUTO",
    "AnimationValue",
    "ColorValue",
    "DateValue",
    "FileValue",
    "FloatValue",
    "ImageValue",
    "IntegerValue",
    "LengthValue",
    "NameValue",
    "NumberValue",
    "StringValue",
    "Table",
    "TableValue",
    "TextValue",
    "Value",
    "as_text",
    "auto_spec",
    "is_auto",
    "spec_problem",
]
