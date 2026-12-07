#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M 
#

from ..element import Element

class DocElement(Element):
    """all types of elements with some metadata for WORD documents
    unique ID - str
    highlevel element - python-docx
    lowlevel xml element - python-docx, lxml
    objecttype:
        paragraph, 
        table, 
        section (which is a paragraph itself),
        other - table of contents, figures etc, which will stay as they are
    unsupported are e.g. table of tables 
    """
    def __init__(self, elem):
        # init an element (generic)
        super().__init__()
        # DOCX elements have no known id, thus create one
        self.id = str(elem)
        # required later in paragraphs
        #self._elem = elem
        # it is yet not known, maybe later
        self.type = 'other'

    def deleteIfEmpty(self):
        """Stay. Only a paragraph is dropped for standing empty.

        Cleanup blanks every tag no fill burned and then asks the element
        that carried it to go away if that left it empty. For a paragraph
        that is right -- an unmentioned placeholder should leave no gap in
        the prose -- and ``DocParagraphElement`` overrides this with that
        test. For every other kind of element the answer is to stay, and a
        **table** is why this method has to exist: a tag written inside a
        cell makes the whole table the element holding it, as
        ``<Image:MainModel width=8cm/>`` in the title table of the simple
        case does. The table is the block's layout and its other cells carry
        content of their own, so dropping it would take the title page with
        it. ``DocTableElement.delete`` exists and works; being empty is
        simply not a reason to call it.

        Doing nothing is not the same as having no method. Until this one,
        `DocImageBlockElement.clean` caught the AttributeError and printed
        ``FAILED to delete element`` on every build of that case -- a line
        naming neither the element nor the tag, which is why it survived
        since `c86bae0` -- and the three other callers of this method (the
        text block, the table block, and the cleardust pass over
        ``markedForDeletion``) would have ended the run outright.
        """
                        
