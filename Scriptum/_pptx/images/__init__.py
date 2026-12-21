"""Image feature package."""

from .element import PptImageElement, delete_shape, getSizeFrom
from .template import AnimationTemplate, ImageTemplate

__all__ = [
    "AnimationTemplate",
    "ImageTemplate",
    "PptImageElement",
    "delete_shape",
    "getSizeFrom",
]
