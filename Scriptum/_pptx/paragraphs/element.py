#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""Paragraph-related element implementations for PowerPoint rendering."""

from typing import Any

from ...element import ParagraphElement
from ...tag import Tag, getTag
from ..base import PptElement


class PptTextElement(PptElement):
    """Text elements are the generic shape to hold paragraphs."""

    def __init__(self, elem, tags):
        super().__init__(elem)
        self.tags = tags
        self.paragraphs: list[PptParagraphElement] = []
        self.type = "text"

        if elem.text_frame.paragraphs:
            for paragraph in elem.text_frame.paragraphs:
                paragraph_tags = getTag(paragraph.text)
                self.paragraphs.append(PptParagraphElement(paragraph, paragraph_tags))

    def replaceTag(self, tag: Tag, replace: str):
        """The run that received the text comes back (truthy, so every
        boolean consumer keeps working): it is what lets a ``color``
        modifier paint exactly the text its fill wrote and nothing else."""
        if self.isplaceholder:
            level = promptLevel(self.thing, tag)
            self.thing.text = replace
            paragraphs = self.thing.text_frame.paragraphs
            if level:
                for paragraph in paragraphs:
                    paragraph.level = level
            if paragraphs and paragraphs[0].runs:
                return paragraphs[0].runs[0]
            return True  # an empty replace leaves no run to hand back

        for paragraph in self.paragraphs:
            if run := paragraph.replaceTag(tag, replace):
                placeholder_tag = self.hastag(tag.puretag)
                if placeholder_tag:
                    placeholder_tag.burn()
                return run
        return False


def promptLevel(shape: Any, tag: Tag) -> int:
    """The outline level of the layout paragraph that held *tag*.

    The text of a slide placeholder starts at the level of the layout's
    prompt, as it does when it is typed in PowerPoint: a prompt at level 2
    takes the look of the layout's ``lvl2pPr``. Written plainly, the text
    would fall back to level 1 and show the look meant for another line.
    """
    return levelOf(getattr(shape, "_base_placeholder", None), tag)


def levelOf(box: Any, tag: Tag) -> int:
    """The outline level of the paragraph of *box*, a layout placeholder,
    that holds *tag*; 0 where it holds none."""
    if box is None or not box.has_text_frame:
        return 0
    for paragraph in box.text_frame.paragraphs:
        if any(t.puretag == tag.puretag for t in getTag(paragraph.text)):
            return paragraph.level
    return 0


class PptParagraphElement(ParagraphElement):
    """Paragraphs inside a text element."""

    def __init__(self, elem, tags):
        super().__init__()
        self.tags = tags
        self.thing = elem
        self.isplaceholder = False
        self.type = "paragraph"
