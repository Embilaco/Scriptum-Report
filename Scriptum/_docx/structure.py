#!/usr/bin/env python3
# coding: utf-8
#
# part of:
#   S C R I P T U M
#
# by  temmel007@gmail.com
# 2020
#
###################
# MODULE _docx.structure
# PROVIDES
#   a view on the document as is and filters for sections, paragraphs, tables, images
#   extracts templates
#   provides functions to find elements
#   even if it creates a high level structures view it delivers mostly
#   lists of [(path, tag, lowlevel elements), ...]
#   where path is a list like ['section:load_bc', 'subsection:load', 'head']
#         tag is a tag element
#         lowlevel element is a docx Paragraph or Table

from copy import deepcopy
from typing import TYPE_CHECKING, Any, List, Tuple

from docx.oxml.table import CT_Tbl

from ..rdf.namespaces import docx_sections
from ..tag.tag import Tag, getTag, puretagOf
from .template import add_page_break_before, copy_paragraph_before, copy_table_before

if TYPE_CHECKING:
    pass


class StructuredElement:
    HEADER = "STRUCTURE"

    def __init__(
        self,
        tag: Tag,  # the very first tag found that opens the structure
        path: List,  # kind of address
        parent: Any,  # until we unterstand a Union here: Union[StructuredElement,],
        content: List[Tuple[Tag, Any]],  # actually Any is an element for python-docx
        anchor=None,  # Union[DocParagraphElement,None]
    ):
        """
        BASE CLASS - not used directly

        everything is a structure
        - a section, a subsection, and so on
        - a table (addressable), otherwise it is a part of a structure
        - an image as structure or paragraph
        - a simple paragraph or a recoursive paragrapgh

        a structure has
        - an opening paragraph
        - content
        - a closing paragraph

        the opening paragraph will be kept, while the tag is later deleted
        the closing paragraph (self.anchor.thing) will be kept during generation as you
        can always add new content before
        that paragraph, at the end it will be deleted (self.markForDeletion) -
        self.parent is required for this

        """

        # may contain errors or warnings
        self.error = []
        self.warning = []

        self.name = tag.name
        self.structure = []
        self.type = tag.ns
        # The canonical four-slot address, so the addressbook is keyed on
        # the same thing a task carries. A tag with no id argument is
        # instance 1, which is what lets a pristine template be read
        # without editing it: every block in one is the first of its kind.
        self.path = path + [tag.canonical]

        # tags and active elements
        # main
        self.tag = tag
        # collect all tags in that structure
        self.tags = []
        self.active = []
        for _tag, elem in content:
            if type(_tag) is Tag:
                self.tags += [_tag]
                self.active += [elem]
            elif tag == "struct":
                self.active += [elem]

        self.parent = parent
        self.anchor = anchor
        # for sections and subsections etc, we require more anchors
        self.subAnchors = []
        # where a *further* instance of a child block goes, by puretag --
        # see followInstance() below
        self.followOn = {}
        # print('build', parent, self.type, self.type in docx_sections['order'])
        if parent and self.type in docx_sections["order"]:  # not None
            self.parent.subAnchors += [content[0][1]]
            # print(len(self.parent.subAnchors))
        self.raw_content = content

        if path and anchor:  # keep last paragraph in sections!
            anchor.anchor = True  # mark that paragraph
            self.markForDeletion(anchor)

        # inside the structure we may have usable templates
        # is it marked as a template?
        self.isTemplate = "template" in tag.args

        # Compared as a template name: the path carries instance numbers
        # now, so path[0] reads 'section:template::1'.
        if len(path) > 0 and puretagOf(path[0]) == "section:template":
            # all is a template from here on
            self.isTemplate = True
        # print(tag.args,path,self.isTemplate)

    def followInstance(self, puretag, anchor):
        """Remember where a **further** instance of *puretag* goes.

        A repeated block belongs immediately behind the instance before it.
        ``subAnchors[0]`` -- the next unclaimed sibling -- is not that place:
        it walks past every ordinary paragraph the template holds between the
        two blocks, and that prose is fixed text belonging *after* all the
        instances. ``template.docx`` shows both halves of the damage: with
        ``subsection:secondsuba`` used twice, *Between the subsections* landed
        between instance 1 and instance 2, and a repeat of the **last**
        blueprint of a section landed past the section's own closing prose
        altogether.

        The anchor kept here is the blueprint's own opening paragraph.
        Instance 1 is a clone inserted directly before it and the blueprint is
        pruned at the end, so that paragraph *is* the gap just behind instance
        1 -- and every further instance inserted there in turn stacks up in
        task order behind the ones already placed.

        Only a blueprint is recorded, and only a blueprint can be repeated at
        all: an unflagged block is filled where it stands and a second
        instance of one is refused (``ManagedDocx._namesakeInPlace``). So the
        gap behind an unflagged instance 1 -- which is no element of this
        tree, being the sibling after its *closing* paragraph -- never has to
        be found.
        """
        self.followOn[puretag] = anchor

    def followOnAnchor(self, puretag):
        """Where a further instance of *puretag* goes, or ``None``.

        ``None`` while no instance of that block has been placed in this
        parent yet, which leaves the caller on the plain ladder rule.
        """
        return self.followOn.get(puretag)

    def claimSubAnchor(self, firstElement):
        """Mark a child structure as taken, and everything ahead of it too.

        ``subAnchors`` holds the opening paragraph of each ladder-type child in
        document order. It is the **fallback** insertion rule now -- a clone
        goes before the first entry still in the list -- reached only where
        :meth:`followInstance` recorded nothing, since a repeat belongs behind
        the instance it repeats and not on the far side of the template's own
        prose. Keeping the list right still matters: removing **only** the
        claimed child left any *earlier* blueprint the document never used
        sitting at the front, so the next clone went in before it, upstream of
        the very block it was meant to follow. The unused blueprint is pruned
        later, by which time the clone is already in the wrong place.

        Reproduced on two of the shipped templates; see *A clone can land above
        the instance it follows* on the DOCX board.

        Anything at or before the claimed child cannot be a valid insertion
        point for content that comes after it, so all of it goes. A child that
        is no longer listed is not an error: a document may use blocks in an
        order the template does not hold them in, and the first such use
        already dropped the ones ahead of it.
        """
        if firstElement not in self.subAnchors:
            return
        self.subAnchors = self.subAnchors[self.subAnchors.index(firstElement) + 1 :]

    def explore(self):

        substructure = []
        subtag = None
        for etag, elem in self.raw_content:
            # print('explore a',etag,elem)
            # if etag:
            #    print(etag.puretag, etag.tagtype, tag.puretag,elem)
            if not etag:
                # simple element no tags or anything to change
                if not substructure:
                    # that element belongs to this structure
                    self.structure += [(etag, elem)]
                else:
                    # that element belongs to the next level substructure
                    substructure += [(etag, elem)]
            elif etag.tagtype == "simple":
                if not substructure:
                    # that element belongs to this structure
                    # differ only for images, tables are always structures, see below
                    if etag.ns == "image":
                        from .images.element import DocImageBlockElement

                        _newStructure = DocImageBlockElement(
                            etag, self.path, self, [(etag, elem)], None
                        )
                        # _newStructure.explore()
                        _newStructure.structure = [(etag, elem)]
                        self.structure += [("image", _newStructure)]
                    elif self.type == "section" and self.name == "template":
                        elem.path = self.path + [etag.canonical]
                        elem.isTemplate = True
                        self.structure += [(etag, elem)]
                    else:
                        # we just add this element anyhow
                        elem.path = self.path
                        self.structure += [(etag, elem)]
                        # in case this is marked as anchor we can reset the structure
                        # self.anchor
                        # this can help while adding substructures before that point
                        # just to have
                        # content correctly placed at the end of that structure
                        if "anchor" in etag.args:
                            self.anchor = elem
                else:
                    # that element belongs to the next level substructure
                    substructure += [(etag, elem)]
            elif etag.puretag == self.tag.puretag:
                # keep this element as main entry and exit elements from and to that
                # structure
                self.structure += [(etag, elem)]
                if etag.ns in ["table"]:
                    self.markForDeletion(elem)
                # if etag.ns not in ['table']:
                #     # the opening or closing of that structure is part of the
                #         structure
                #     self.structure += [(etag,elem)]
                # else:
                #     print(etag.puretag,tag.puretag,etag.ns,tag.ns,elem)
                #     self.error += [
                #       'you cannot open or close that structure in a table: %s: %s, %s'
                #       %(self.path, etag.rawtag, tag.rawtag)]
            elif etag.tagtype == "open":
                # a new open tag
                # why does this belong to the structure itself?
                # self.structure += [(etag,elem)]
                # self.markForDeletion(DocParagraphElement(elem))
                self.markForDeletion(elem)
                if not substructure:
                    # store the last opened tag to avoid mixtures
                    subtag = etag

                # if etag.ns in ['table']:
                #     #self.markForDeletion(DocParagraphElement(elem))
                #     self.markForDeletion(elem)
                # collect a new substructure
                substructure += [(etag, elem)]
            elif etag.tagtype == "close":
                if not subtag:
                    self.error += [
                        "There is a closed tag, not opened or a wrong simple tag: %s: "
                        "%s" % (self.path, etag.rawtag)
                    ]
                    continue
                if etag.puretag == subtag.puretag:
                    substructure += [(etag, elem)]

                    if etag.ns == "table":
                        self.markForDeletion(elem)
                        from .tables.element import DocTableBlockElement

                        _newStructure = DocTableBlockElement(
                            subtag, self.path, self, substructure, anchor=None
                        )
                        _newStructure.explore()
                        self.structure += [("table", _newStructure)]
                    elif etag.ns == "image":
                        self.markForDeletion(elem)
                        from .images.element import DocImageBlockElement

                        _newStructure = DocImageBlockElement(
                            subtag, self.path, self, substructure, anchor=None
                        )
                        _newStructure.explore()
                        self.structure += [("image", _newStructure)]
                    elif self.type == "section" and self.name == "template":
                        from .paragraphs.element import DocTextBlockElement

                        _newStructure = DocTextBlockElement(
                            subtag, self.path, self, substructure, anchor=None
                        )
                        _newStructure.explore()
                        self.structure += [("text", _newStructure)]
                    else:
                        _newStructure = StructuredElement(
                            subtag, self.path, self, substructure, anchor=elem
                        )
                        _newStructure.explore()
                        self.structure += [("struct", _newStructure)]

                    # self.structure += [(etag,elem)]
                    substructure = []
                    subtag = None
                elif subtag:
                    substructure += [(etag, elem)]
                else:
                    self.structure += [(etag, elem)]
                    if etag.ns == "marker":
                        # self.markForDeletion(DocParagraphElement(elem))
                        self.markForDeletion(elem)
        if subtag:
            # there is some unclosed tag...
            self.error += [
                f"There is an open, but never closed tag, probably a typo: {self.path} "
                f"- {subtag.rawtag}"
            ]
        # print('explore z', self.structure)
        # self.generateTemplates()

    def iterOnStructures(self):
        newiter = []
        for t, e in self.structure:
            if t in ["struct", "image", "table"]:
                newiter += [e] + e.iterOnStructures()
        # yield from newiter
        return newiter

    def findExact(self, path, warn=True, skipBlueprints=False):
        """expect a list with entries, that start with path
        we will found either one or nothing

        warn=False keeps a miss quiet -- for callers that probe where a
        path WOULD land rather than expect it to exist

        skipBlueprints=True passes over block entries whose tag says
        ``template``: a blueprint is never content, and the fill that asks
        this way must reach the real instance -- an add's clone is appended
        *behind* the blueprint in structure order, so the scan continues
        instead of stopping at the flagged block"""

        pathlen = len(path)
        result = []

        # this is any sub level
        # in order to avoid search inside all, we first look for the parent
        # print('search exact...:', pathlen, self.path, path)
        for t, e in self.structure:
            # print('exact what?',self.path,t,e.path,path)
            # cycle over all elements in that structure
            if t in ["text", "struct", "table", "image"] and e.path == path:
                # the thing I am looking for is a table or a image in that structure
                # print('exact t or i',t,e.path,path)
                if skipBlueprints and e.isTemplate:
                    continue
                result += [(t, e)]
                break
            elif type(t) is Tag and (e.path + [t.canonical])[:pathlen] == path:
                # the thing I am looking for is ????
                # print('exact tag',
                #     (e.path+[t.puretag])[:pathlen],'<->',path,e.path,t.puretag)
                result += [(t, e)]
                break
            elif e.path[:pathlen] == path:
                # at least the thing and the element e have the same root?
                # print('exact subpath',e.path[:pathlen],'<->',path)
                result += [(t, e)]
                break
            # elif e.path == path:
            #     # maybe we find and mean that very structure itself?
            #     result += [(t,e)]
            #     break
            else:
                # nothing matched
                if 0:
                    if type(t) is Tag:
                        print(f"exact nothing {t.puretag} {e.path} <?> {path}")
                    else:
                        print(f"exact nothing {t} {e.path} <?> {path}")
                pass

        if not result and warn:
            print(f"WARNING: No exact match: {path}")

        return result

    def __iter__(self):
        """iterate content to all levels, but keep table and image structures as is
        this is required for findGlobal only"""
        newiter = []
        for t, e in self.structure:
            # print('create iterator',t,e, e.path)
            if t in ["struct"]:  # , 'image', 'table']:
                for sub in e:
                    # print(sub)
                    newiter += [sub]
            else:
                newiter += [(t, e)]
        yield from newiter

    def findGlobal(self, path) -> list:
        found = []
        for t, e in self:  # requires __iter__ above
            if not t or e.anchor:
                continue  # never change anchors or simple paragraphs
            if t == "text":
                continue  # for now we ignore textblock inner tags
            elif t == "table":
                for st, se in e.structure:
                    if not st or st.burned:
                        continue
                    if st.puretag == path:
                        found += [(st, se)]
            elif t == "image":
                # By the tag as the document spells it, like every other
                # branch here. The element's path is the canonical address
                # (`image:allover::1`) since the tree went four-slot, and a
                # global target is a puretag; comparing the two matched nothing,
                # so a global image fill silently placed no picture.
                if e.tag.puretag == path:
                    found += [(t, e)]
            elif t.puretag == path:
                found += [(t, e)]
        return found

    def getTemplates(self):
        templates = []
        for t, e in self.structure:
            if t in ["struct", "image", "table"]:
                if e.isTemplate:
                    e.createTemplate()
                    templates += [(t, e)]
                # always look into the rest as well
                templates += e.getTemplates()
            elif e.isTemplate:
                e.createTemplate()
                templates += [(t, e)]
        return templates

    def markForDeletion(self, elem):
        # store that on the highest level
        self.parent.markForDeletion(elem)

    def createTemplate(self):
        self.deepcopy = []
        # print('createTemplate',self.structure)
        done = []
        for tag, elem in self.structure:
            if elem in done:
                continue
            done.append(elem)
            # print(tag,elem)
            if type(tag) is str:  # -> struct?
                self.deepcopy += elem.createTemplate()
            elif hasattr(elem.thing, "_tbl"):
                self.deepcopy += [deepcopy(elem.thing._tbl)]
            else:
                self.deepcopy += [deepcopy(elem.thing._p)]
        return self.deepcopy

    def copy(self, anchor, parent, newpath=[], newname="", section=None):
        """redfined in the subclasses, however here used to copy the structure allowever

        copy all elements just before the anchor,
        in case of self.type == 'struct', rename the first and last element if newname
        is set"""

        from .paragraphs import DocParagraphElement
        from .tables import DocTableElement
        from .template import numberTag

        newElements = []

        # print('anchor:',anchor.thing.text)

        # `breakbefore` on the block's first element puts a page break in
        # front of this instance -- except in front of instance 1, which
        # starts wherever the blueprint stood and needs no break to get
        # there. Firing on ::1 as well was the rule until 2026-08-31 and it
        # cost a template one break it never asked for: the essay's first
        # content section came out behind three of them, the two its own
        # template carries and this one. "Each of these starts on a new page"
        # is about the ones that follow; the first starts where it is.
        instance = newname.rsplit(":", 1)[-1] if newname else "1"
        try:
            if instance != "1" and (text := self.deepcopy[0].text):
                tag = getTag(text)[0]
                if "breakbefore" in tag.args:
                    # print('add a page break...')
                    add_page_break_before(anchor.thing)
        except Exception as e:
            print(f"INFO: No page break due to {e}")

        for dc in self.deepcopy:
            if type(dc) is CT_Tbl:
                newElements += [
                    DocTableElement(
                        copy_table_before(
                            anchor.thing, deepcopy(dc)
                        )  # copy once again to keep template clean
                    )
                ]

            else:
                newElements += [
                    DocParagraphElement(
                        copy_paragraph_before(
                            anchor.thing, deepcopy(dc)
                        )  # copy once again to keep template clean
                    )
                ]

        if newname:
            numberTag(newElements[0], newElements[0].tags[0], newname)

        # and finally unfold it again
        newUnfoldedElements = []
        for e in newElements:
            if e.tags:
                for subt in e.tags:
                    newUnfoldedElements += [(subt, e)]
            else:
                newUnfoldedElements += [(None, e)]

        # the last one is again the new anchor...
        # but skip subAnchor creations
        _subs = [s for s in parent.subAnchors]
        mycopy = StructuredElement(
            newElements[0].tags[0],
            newpath,
            parent,
            newUnfoldedElements,
            newElements[-1],
        )
        parent.subAnchors = _subs
        # a clone starts with no instances of its own placed yet: the copies
        # of the blueprints it carries are new blocks in a new parent
        mycopy.followOn = {}
        mycopy.explore()
        # A parent's explore() marks each child's opening paragraph for
        # deletion when it meets the open tag; a clone is appended without
        # that pass, so it is marked here -- else an opening paragraph that
        # held nothing but the tag outlives its tag as an empty line.
        parent.markForDeletion(newElements[0])
        # print('mycopy', mycopy.path, 'into', parent.path, 'at', anchor.path)
        # add this one into the parents structure
        parent.structure.append(("struct", mycopy))
        # print(parent.path)
        # print(parent.structure)
        # and to the addressbook:
        # in this case we may have a series of new entries structures of structures with
        # images and tables
        assert section is not None  # every caller passes section=root
        section.buildAddressbook()
        # print('MMMM',mycopy.path)
        # print(section.addressbook.keys())
        # section.addressbook['.'.join(mycopy.path)] = mycopy
        return mycopy

    def clean(self):
        print("clean() TO BE IMPLEMENTED IN SUBCLASSES")
        pass

    def delete(self, verbose=True):
        """Remove the whole structure from the document.

        ``structure`` holds wrapped elements -- ``DocParagraphElement`` and
        ``DocTableElement`` -- never the python-docx objects themselves, so
        the leaves are deleted through the wrapper. (This used to test for
        the raw ``Paragraph``/``Table`` types, which never matched, and so
        recursed through every level and removed nothing.) One element can
        sit under several tags, so a leaf may be asked twice; the wrappers'
        ``delete`` is a no-op on a detached element, which is what makes
        that safe.
        """
        if verbose:
            print(f"Deleting structure {('.'.join(self.path))}")
        for t, e in self.structure:
            if t in ["struct", "image", "table", "text"]:
                e.delete(verbose=verbose)
            else:
                e.delete()
        if verbose:
            print("... deleted")

    def inspect(self, level=None, indent=0):
        """visualize the content of that element"""
        _indent = " " * indent
        print(f"{_indent}{self.HEADER} (start): {self.type}:{self.name}")
        print(f"{_indent}  path: {self.path}")
        print(f"{_indent}  parent: {self.parent}")
        print(f"{_indent}  me: {self}")

        if self.error:
            print(f"{_indent}  has errors:\n    " + "\n    ".join(self.error))
        print(f"{_indent}  will iterate as:")
        for t, e in self.structure:
            if t in ["struct", "image", "table"]:
                if level is None:
                    e.inspect(indent=indent + 3)
                elif level == 0:
                    print(f"{_indent}  skip next structure: {e.HEADER} {e.name}")
                else:
                    e.inspect(level=level - 1, indent=indent + 3)
            else:
                if type(t) is Tag:
                    print(f"{_indent}  tagged element: {t.rawtag} {e}")
                else:
                    if hasattr(e, "text"):
                        print(f"{_indent}  simple element: {t} {e} {e.text}")
                    else:
                        print(f"{_indent}  simple element: {t} {e}")
        if self.anchor:
            print(f"{_indent}  anchor: {self.anchor} {self.anchor.thing}")
        print(f"{_indent}{self.HEADER} (end): {self.name}")
