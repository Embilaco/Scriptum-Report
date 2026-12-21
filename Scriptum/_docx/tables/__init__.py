"""Table feature package."""

# from typing import TYPE_CHECKING

from .element import DocTableBlockElement, DocTableElement, delete_table

# from .template import DocTableTemplate, copy_table_before

__all__ = [
    "DocTableBlockElement",
    "DocTableElement",
    "delete_table",
    # "DocTableTemplate", "copy_table_before"
]
