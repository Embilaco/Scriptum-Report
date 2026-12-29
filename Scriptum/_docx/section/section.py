#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

from itertools import chain

from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from ..paragraphs import (
    DocParagraphElement,
    delete_paragraph,
)
from ..structure import StructuredElement
from ..tables import DocTableElement, delete_table


class Section(StructuredElement):
    def __init__(self, section):
        """take a section object from python-pptx
        iterate and check it

        a section starts and ends with a paragraph and a tag.ns == section
        for the very first and the very last of the contained paragraphs

        Thus, it might be a limitation, that no table can start or end a section (not
        tested)

        This means on the other side, that there can't be an "alinea" or "pilcrow"
        between
        </section:name> and the section break itself - which sometimes happens

        Maybe future option: ignore empty paragraphs from the last filled...
        But that allows for some misaligned documents ... probably...
        """

        self.section = section  # native section...
        # start empty init later
        self.parent = ""  # sections don't have a parent other than the document itself
        self.name = ""
        self.markedForDeletion = []
        self.structure = []  # will be reinitialized later

        _error = []
        _warning = []

        # FIRST OF ALL
        # find the very first paragraph and the last and check if that is a valid
        # section
        # set its main tag and name
        # <section:foo>
        # </section:foo> -> anchor
        iterator = section.iter_inner_content()
        first = last = next(iterator, None)
        if not first:
            _error += ["Empty section found - check your document"]
        else:
            # first one has to start as a paragraph!
            if type(first) is not Paragraph:
                _error += [
                    "Section is not starting with a Paragraph - check your document"
                ]
            else:
                obj = DocParagraphElement(first)
                if not obj.tags or obj.tags[0].ns != "section":
                    _error += [
                        "Section doesn't start with a 'section'-tag - check your "
                        "document",
                        "Paragraph is:",
                        f"  {obj.thing.text!r}",
                        "  if empty: search for empty paragraphs between section tags",
                    ]
                else:
                    self.tag = obj.tags[0]
                    self.name = self.tag.name
                    # now we don't need that tag anymore
                    self.markForDeletion(obj)

                # go to the last
                for last in iterator:  # noqa: B007 - `last` is read after the loop
                    pass

                obj = DocParagraphElement(last)
                if not obj.tags or obj.tags[-1].ns != "section":
                    _error += [
                        "Section doesn't end with a 'section'-tag - check your document"
                    ]
                else:
                    if self.tag and self.tag.name != obj.tags[-1].name:
                        _error += [
                            f"Section {self.tag.name!r} doesn't end with the same name "
                            "- check your document"
                        ]

        if _error:
            self.error = _error
            self.warning = _warning
            return

        # NEXT STEP, rewind and
        # unfold it all -> make a long list of elements
        # for each tag get its element/paragraph or table it is connected to
        # keep elements without any tag in the order they do belong to
        # finally feed this long list to a StructuredElement as the main container
        # at this level we can "see" only pure paragraphs or tables

        # for a section we take the footers/headers as well and inject them into the
        # section elements

        _elements = list(section.iter_inner_content())
        _lastelement = _elements[-1]
        if self.name != "template":  # ignore footer/header in template section
            _elements = (
                _elements[:-1]
                + list(
                    chain(
                        section.header.iter_inner_content(),
                        section.footer.iter_inner_content(),
                    )
                )
                + [_lastelement]
            )

        unfolded = []
        anchor = None
        for elem in _elements:
            if type(elem) is Paragraph:
                obj = DocParagraphElement(elem)
                anchor = obj  # keep last
            elif type(elem) is Table:
                obj = DocTableElement(elem)
            else:
                # note: image elements are part of a paragraph (even in table)
                # floating images are yet not supported (not implemented in python-docx
                # v1.2)
                # thus, this error message will point to something unknown!
                _warning += [f"Unknown element type found {type(elem)!r}. Ignored!"]
                continue
            if not obj.tags:
                # simple and untagged element
                unfolded += [(None, obj)]
            else:
                ignore_rest = False
                for tag in obj.tags:
                    # do ignore if <ignore all below/>: usually used only for the
                    # documentation section to avoid false warnings and errors;
                    # however, we may use that in any section - what was never
                    # tested!
                    if tag.ns == "ignore" and "all" in tag.args and "below" in tag.args:
                        ignore_rest = True
                        break
                    if (
                        "template" in tag.args
                        and tag.tagtype == "simple"
                        and self.name != "template"
                    ):
                        _warning += [
                            f"Simple tag argument 'template' ({tag.puretag}) found "
                            "outside the template section. Ignored!"
                        ]
                        continue
                    unfolded += [(tag, obj)]
                if ignore_rest:
                    break

        # on each section there is only one structure!
        super().__init__(self.tag, [], None, unfolded, anchor)
        # keep errors and warning in the right order
        self.error = _error + self.error
        self.warning = _warning + self.warning

        # extract the whole structure
        self.explore()

        # extract all strcutures such taht we are able to find them fast
        self.addressbook = {}
        self.buildAddressbook()

    def delete(self, verbose=True):
        """Remove the whole section: its content, its break and its own
        header/footer parts, leaving every other section as it was.

        ``verbose`` as in ``StructuredElement.delete``; a section has no
        wrapped children to pass it on to and nothing to report, and an
        element it cannot delete is reported either way.

        Why the last section is different (docs/Intro.md, 2.1, *Removing a
        section*, has the long form): Word keeps a section's settings --
        headers, footers, page setup -- in a ``w:sectPr`` at its *end*,
        inside the paragraph that carries the section break, and the last
        section's at the end of the body. A section that is not the last
        takes its ``w:sectPr`` along with its own last paragraph, and the
        rest is untouched. The body's
        ``w:sectPr`` cannot go, though: emptying the last section leaves the
        previous break in place, followed by an empty last section with the
        deleted settings -- and removing that break as well (what Word itself
        does, and what this method did until 2026-12-29) puts the previous
        section's text under the *deleted* section's settings, so it shows
        the deleted header and footer -- and the paragraph that carried the
        break went too, the closing ``</section:...>`` with any text beside
        it. So the previous section's ``w:sectPr``
        is moved down to the body's end, in place of the deleted one: it is
        the same settings block, so its text keeps all of its headers,
        footers (first page, even pages) and page setup. The paragraph that
        carried it (``</section:...>``) stays as an ordinary paragraph if
        anything is left in it, and goes if the clean-up left it empty.

        Setting "link to previous" on the deleted section, tried before, is
        no fix: it hands the previous section the header of the section
        before *that* one. Copying the previous header into the doomed
        section is no fix either: it misses the first-page and even headers
        and the page setup, and copied header XML loses its pictures, whose
        relationship ids belong to the part it came from.
        """
        own = self.section._sectPr
        parent = own.getparent()
        body = parent if parent is not None and parent.tag == qn("w:body") else None
        is_last = body is not None
        previous = None
        if body is not None:
            # the last paragraph-level sectPr of the body ends the section before
            breaks = body.xpath("./w:p/w:pPr/w:sectPr")
            previous = breaks[-1] if breaks else None

        for e in self.section.iter_inner_content():
            if type(e) is Paragraph:
                delete_paragraph(e)
            elif type(e) is Table:
                delete_table(e)
            else:
                print(f"how to delete this? {e}")

        if body is not None and previous is not None:
            carrier = previous.getparent().getparent()  # w:pPr -> w:p
            previous.getparent().remove(previous)
            body.replace(own, previous)
            # no longer a break: a section's last paragraph is never cleared
            # as dust because it carries the break, so one left with nothing
            # in it (`</section:...>` alone, blanked by the clean-up) would
            # end the document as an empty line, or a blank page
            # (delete_paragraph_if_empty's test, on the bare element)
            said = "".join(carrier.xpath(".//w:t/text()"))
            shown = carrier.xpath(".//w:drawing | .//*[local-name()='oMath']")
            if not said and not shown:
                body.remove(carrier)
        # a first and only section keeps the body's sectPr: a document has one

        if previous is not None or not is_last:
            drop_unused_parts(self.section._document_part, own)

    def markForDeletion(self, elem):
        # overwrite the base class
        self.markedForDeletion += [elem]

    def buildAddressbook(self):
        """in order to store all structures in an addressable way, we setup a dictionary
        since the have to be unique..."""

        # the full organization of all structures:
        # base entry is this section
        # self.name = tag.name + self.type = tag.ns

        self.addressbook = {".".join(self.path): self}

        for e in self.iterOnStructures():
            self.addressbook[".".join(e.path)] = e


def drop_unused_parts(part, sectPr):
    """Drop the header/footer parts a removed ``sectPr`` referred to and
    nothing else refers to any more -- otherwise they ride along in the saved
    package, unseen, with whatever text the template gave them."""
    refs = sectPr.xpath("./w:headerReference/@r:id | ./w:footerReference/@r:id")
    used = part.element.xpath("//@r:id")
    for rId in refs:
        if rId not in used and rId in part.rels:
            part.drop_rel(rId)
