#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

from collections.abc import MutableSequence
from re import Pattern
from typing import Any, Literal

from ..tag import Tag


class Element:
    """Base Element class"""

    def __init__(self):

        self.parent = None
        self.tags = []
        self.type = None
        self.id = None
        self.isTemplate = False
        # the python-docx / python-pptx object; this layer imports neither
        self.thing: Any = None

    def __repr__(self) -> str:
        return f"element of type {self.type!r} : {self.id!r}"

    def hastag(self, tag: str) -> Tag | Literal[False]:
        """check if tag-string is in one of the tags of this element"""
        for t in self.tags:
            if tag == t.puretag:
                return t
        else:
            return False

    def replaceTagInAll(self, tagname: str, replace: str) -> Any:
        """replace tags and burn them if found"""
        found = False

        if (tag := self.hastag(tagname)) is not False:
            # replaceTag is implemented by the back-end elements, not by Element
            found = self.replaceTag(tag, replace)  # pyright: ignore[reportAttributeAccessIssue]
            if found:
                tag.burn()
        if found is None:
            found = False
        return found


def replaceTextInRuns(
    runs: MutableSequence[Any],
    text: str,
    regex: Pattern[str],
    replace: str,
) -> Any | None:
    """there is one issue with that routine:

    it looks that non-printable characters like newlines, at least in PPT, will fail
    this routine

    in that case the loop after print(SE...) will not start due to wrong indices?
    @TODO: further inevstigate
    """

    # now it is quite tricky to replace and search in the same loop
    runraster: list[int] = []
    s = 0
    # we may have several independent runs, which tells us the start indices in the full
    # string
    for length in [len(r.text) for r in runs]:
        runraster += [s]
        s += length
    runraster += [s]

    # find inside full text the regex "tagre"
    # foundraster is a list of tuples telling the indices of matches start and end
    # old: foundraster = [ (f.start(),f.start()+len(f.group())) for f in
    #     tagre.finditer(text) ]
    foundraster = [(f.start(), f.end()) for f in regex.finditer(text)]

    # now we run the foundraster reversed since we replace which changes the indices of
    # the matches at the right
    # startrun is the run that HOLDS the replacement afterwards, and it holds
    # nothing else: the replacement goes into the first run the match fully
    # covers, never appended onto a run that kept template text around the
    # tag. That makes the returned run safe both to paint (a color modifier
    # colours exactly the written text) and to overwrite whole (a file-backed
    # fill sets .text on it later). It used to be whatever run a match
    # touched last -- usually an emptied tail run, so painting showed nothing.
    startrun: Any | None = None
    for s, e in reversed(foundraster):
        sir = 0  # runraster starts at 0, so the first run always qualifies
        eir = -1
        for ir, rr in enumerate(runraster):
            if s >= rr:
                sir = ir
            if e <= rr and eir == -1:
                eir = ir
        injected = False
        kept_prefix = None
        for ir in range(sir, eir):
            r = runs[ir]
            if runraster[ir] >= s and runraster[ir] + len(r.text) <= e:
                # fully clean some runs
                r.text = ""
            elif runraster[ir] <= s and runraster[ir + 1] >= e:
                # fully inside
                startrun = r
                r.text = (
                    r.text[: s - runraster[ir]] + replace + r.text[e - runraster[ir] :]
                )
                injected = True
            elif runraster[ir] <= s and runraster[ir + 1] > s:
                # middle of one run it starts
                r.text = r.text[: s - runraster[ir]]
                kept_prefix = r
            elif runraster[ir] <= e and runraster[ir + 1] > e:
                # middle of one run it ends
                r.text = r.text[e - runraster[ir] :]
            else:
                print("ERROR: uncaught situation, results might be unexpected")

            if not injected and not r.text:
                r.text = replace
                startrun = r
                injected = True
        if not injected and kept_prefix is not None:
            # the match covered no run whole (a tag split over exactly two
            # runs, template text on both sides): append after the prefix
            kept_prefix.text += replace
            startrun = kept_prefix
    return startrun
