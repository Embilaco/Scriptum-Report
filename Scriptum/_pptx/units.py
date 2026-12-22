from pptx.util import Cm, Inches, Mm, Pt

units = {
    "cm": Cm,
    "mm": Mm,
    "pt": Pt,
    "in": Inches,
    "inch": Inches,
}


def InCm(value: int | float) -> float:
    return float(value) / Cm(1)
