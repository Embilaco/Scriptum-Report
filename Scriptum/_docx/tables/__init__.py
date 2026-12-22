"""Table feature package."""

from .element import DocTableBlockElement, DocTableElement, delete_table

__all__ = [
    "DocTableBlockElement",
    "DocTableElement",
    "delete_table",
    # "DocTableTemplate", "copy_table_before"
]
