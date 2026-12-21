"""Image feature package."""

from .element import PptImageElement, delete_shape, getSizeFrom
from .template import AnimationTemplate, ImageTemplate

__all__ = [
    "PptImageElement",
    "ImageTemplate",
    "AnimationTemplate",
    "delete_shape",
    "getSizeFrom",
]
