#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

from pptx.enum.shapes import PP_PLACEHOLDER_TYPE

from ..tag.tag import getTag
from . import PPTXTypes
from .images import PptImageElement
from .paragraphs import PptTextElement
from .shapes import extract_placeholder_type
from .tables import PptTableElement

#: What a slide number placeholder shows on a layout: PowerPoint's own field,
#: a hash between single angle quotation marks, or the same typed with plain
#: angle brackets.
SLIDE_NUMBER_TEXTS = frozenset({"‹#›", "<#>"})


def isSlideNumber(placeholder) -> bool:
    """A layout's slide number placeholder holding nothing but the number.

    PowerPoint numbers the slide itself, so Scriptum neither fills it nor
    names it among the placeholders it cannot use. One carrying a tag is
    still reported: that tag would be lost.
    """
    return (
        placeholder.placeholder_format.type == PP_PLACEHOLDER_TYPE.SLIDE_NUMBER
        and placeholder.text.strip() in SLIDE_NUMBER_TEXTS
    )


class Slide:
    def __init__(self, prs: PPTXTypes.Presentation, layout: PPTXTypes.CT_SlideLayout):
        """add and manage a slide from a given layout

        up to now new slides will be only appended
        once python-pptx can handle insertion this will be enhanced

        now connect placeholders within layout to those in slide itself
        both are NOT ALWAYS in same order but tags (what you replace)
        are not 'visible' in slide-placeholders
        since idx (see docs of python-pptx) just now didn't work
        there is a workaround to create an unique id
        by position and size of the placeholders... if not two are above each other...

        further information:
        a placeholder cannot be placed inside a group - thus groupshapes are impossible
        at this level

         * IDEA: test .shape_id and/or .name of shape - still not working

        """
        # setup
        self.layout = layout

        # add a new slide based on the layout
        self.slide = prs.slides.add_slide(layout)

        # be careful: these are the tags, but the placeholders from the layout not the
        # final slide shapes
        self.tag_in_ph = {}  # one tag might be in different/many placeholders
        self.ph = []  # series of placeholders (elements)

        # now we marry layoutplaceholders with slideplaceholders
        layout_ph_tags = []
        unusable = []

        # extract the placeholders we can use
        for ph in layout.placeholders:
            if isSlideNumber(ph):
                continue  # PowerPoint fills it, nothing to say

            tags = getTag(ph.text)
            if not tags:
                unusable += [ph.text]
                continue

            phtype = extract_placeholder_type(ph)
            if phtype == "unsupported":
                unusable += [f"{phtype!r} -> {ph.text!r}"]
                continue

            # create a unique id by position -> assume we have not two or more
            # placeholders by same size and position
            ph_id = (ph.left, ph.top, ph.width, ph.height)

            # for now keep here a list of tuples, maybe a dict wil do
            layout_ph_tags += [(ph_id, phtype, tags)]

        for ph in self.slide.placeholders:
            # extract again the unique id
            ph_id = (ph.left, ph.top, ph.width, ph.height)

            for i, (lph_id, phtype, tags) in enumerate(layout_ph_tags):
                if ph_id == lph_id:
                    _elems = []  # unknown phtype: nothing to add
                    if phtype == "text":
                        _elems = [PptTextElement(ph, tags)]
                    elif phtype == "table":
                        _elems = [PptTableElement(ph, tags)]
                    elif phtype == "image":
                        _elems = [PptImageElement(ph, tags)]
                    elif phtype == "multiple":
                        ## multiply it... but keep tags the same
                        # _elems = [PptTextElement(ph, tags), PptTableElement(ph, tags),
                        #     PptImageElement(ph, tags)]
                        # take only a text element since we will not add tables or
                        # images to that template, we will overlay them!
                        _elems = [PptTextElement(ph, tags)]

                    self.ph += _elems
                    layout_ph_tags.pop(i)
                    for tag in tags:
                        self.tag_in_ph[tag.puretag] = (
                            self.tag_in_ph.get(tag.puretag, []) + _elems
                        )
                    break

        if unusable:
            print(
                "WARNING: we found placeholders which cannot be used on layout "
                f"{layout.name!r}"
            )
            print(
                "         Date/Time and some other special placeholders cannot be set "
                "by Scriptum yet."
            )
            print(f"         content: {' '.join(f'{u!r}' for u in unusable)}")

        if layout_ph_tags:
            print(
                "WARNING: we lost some placeholders while creating the slide "
                f"{layout.name!r}"
            )
            lost_tags = " ".join(
                tag.rawtag for _phid, _phtype, tags in layout_ph_tags for tag in tags
            )
            print(f"         tags lost: {lost_tags}")

    def hide_placeholders(self):
        """set all empty placeholders to a single space
        which will "hide" them from view in PPT
        """

        for ph in self.ph:
            if hasattr(ph, "text") and ph.text == "":
                ph.text = " "

    def remove(self, element):
        """take a placeholder off the slide, and out of what is filled"""
        shape = element.thing._element
        shape.getparent().remove(shape)
        self.ph.remove(element)
        for elements in self.tag_in_ph.values():
            if element in elements:
                elements.remove(element)
