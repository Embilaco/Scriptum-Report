from typing import Any

from docx.shared import Cm, Inches, Mm, Pt

units = {"cm": Cm, "mm": Mm, "pt": Pt, "in": Inches, "inch": Inches}


def InCm(value: int | float) -> float:
    return float(value) / Cm(1)


def convertFromLength(
    length,  # length value
) -> Any | None:
    """convert into pptx/docx units"""
    if length is None:
        return None
    myunit = length.object.unit
    myval = length.object.value
    return units[myunit](myval)
