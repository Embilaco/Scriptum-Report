"""Values for the numbers a document writes itself."""

import types

from .number_format import as_text


class IntegerValue:
    def __init__(self, value: int):
        self.value = value

    @property
    def content(self):
        return str(self)

    def __repr__(self) -> str:
        return f"{self.value!r}"

    def __str__(self) -> str:
        return str(self.value)


class FloatValue:
    def __init__(self, value: float, settings=None):
        if settings is None:
            settings = {}
        self.value = value
        self.floatformat = getattr(settings, "floatformat", ".6g")

    @property
    def content(self):
        return str(self)

    def __repr__(self) -> str:
        return f"'{self.value}' - use format '{self.floatformat}'"

    def __str__(self) -> str:
        # through the one place that reads a spec, so a float literal
        # understands `auto` like every other number and an unusable spec
        # writes the number plainly instead of ending the run here
        return as_text(self.value, self.floatformat)


# a ModuleType used as an attribute bag
ZeroValue = types.ModuleType("ZeroFloat")
ZeroValue.object = FloatValue(0.0)  # pyright: ignore[reportAttributeAccessIssue]
ZeroValue.type = "float"  # pyright: ignore[reportAttributeAccessIssue]
