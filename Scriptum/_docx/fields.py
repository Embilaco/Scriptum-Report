#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#

"""Tables of contents a document can still update.

Only a running Word builds a table of contents: python-docx cannot lay out
pages, so it cannot know a page number. What a template carries in its TOC
fields is whatever Word last wrote there -- for a Scriptum template the
headings *with their tags* (``<section:tools>Tools in use``) and page links
to bookmarks the run removes. :func:`emptyTablesOfContents` takes that stale
result out and leaves each field whole, so Word fills it on the next update
(``save(finish=True)``, F9, or the prompt :func:`askToUpdateFields` asks for).

A field of this kind spans paragraphs::

    <w:p> ... begin, instrText " TOC \\o ...", separate, first entry ... </w:p>
    <w:p> ... entry, with a nested PAGEREF field ...                    </w:p>
    <w:p> ... end                                                       </w:p>

The begin and the end must both survive. The first cleaner (until
2026-12-29) emptied every paragraph after the first entry, the one holding
the end with them: the field never closed, and Word found no table of
contents in the file at all.
"""

import copy

from docx.oxml.ns import qn

#: The text that stands in a table of contents nobody has updated yet.
PLACEHOLDER = "Update this field (F9) to build the table."

#: The settings that follow ``w:updateFields`` in the schema (CT_Settings);
#: Word is strict about the order of ``settings.xml``.
_AFTER_UPDATEFIELDS = (
    "w:hdrShapeDefaults",
    "w:footnotePr",
    "w:endnotePr",
    "w:compat",
    "w:docVars",
    "w:rsids",
    "m:mathPr",
    "w:attachedSchema",
    "w:themeFontLang",
    "w:clrSchemeMapping",
    "w:doNotIncludeSubdocsInStats",
    "w:doNotAutoCompressPictures",
    "w:forceUpgrade",
    "w:captions",
    "w:readModeInkLockDown",
    "w:smartTagType",
    "sl:schemaLibrary",
    "w:shapeDefaults",
    "w:doNotEmbedSmartTags",
    "w:decimalSymbol",
    "w:listSeparator",
)


def _fldCharType(run):
    char = run.find(qn("w:fldChar"))
    return None if char is None else char.get(qn("w:fldCharType"))


def _paragraphOf(element):
    while element is not None and element.tag != qn("w:p"):
        element = element.getparent()
    return element


def tocFields(root):
    """Every outermost TOC field under *root* as ``(separate, end)`` runs.

    A list of tables or of figures is a TOC field too (``TOC \\c "Table"``),
    wherever it stands. The PAGEREF fields nested in an entry are inner
    fields and not reported; a field without a separate has no result to
    take out and is not reported either.
    """
    found = []
    stack = []  # one [instruction, separate run] per open field
    for run in root.iter(qn("w:r")):
        kind = _fldCharType(run)
        if kind == "begin":
            stack.append(["", None])
        elif not stack:
            continue
        elif kind == "separate":
            stack[-1][1] = run
        elif kind == "end":
            instruction, separate = stack.pop()
            isToc = instruction.strip().upper().startswith("TOC")
            if isToc and separate is not None and not stack:
                found.append((separate, run))
        else:
            for text in run.iter(qn("w:instrText")):
                stack[-1][0] += text.text or ""
    return found


def _emptyField(separate, end, placeholder):
    """Take out what lies between *separate* and *end*; True if done.

    Both runs must stand directly in their paragraphs, and the paragraphs
    side by side in one container -- the shape Word writes. Anything else is
    left as it is: a stale table is a nuisance, a broken field is a fault.
    """
    first, last = _paragraphOf(separate), _paragraphOf(end)
    if first is None or last is None:
        return False
    if separate.getparent() is not first or end.getparent() is not last:
        return False
    if first is not last and first.getparent() is not last.getparent():
        return False

    if first is last:
        between = []
        for sibling in separate.itersiblings():
            if sibling is end:
                break
            between.append(sibling)
        else:
            return False  # end does not follow separate: not ours to touch
        for element in between:
            first.remove(element)
    else:
        middle = []
        for sibling in first.itersiblings():
            if sibling is last:
                break
            middle.append(sibling)
        else:
            return False
        for element in middle:
            element.getparent().remove(element)
        for element in list(separate.itersiblings()):
            first.remove(element)
        for element in list(end.itersiblings(preceding=True)):
            if element.tag != qn("w:pPr"):
                last.remove(element)
        last.remove(end)
        separate.addnext(end)
        if all(child.tag == qn("w:pPr") for child in last):
            last.getparent().remove(last)

    if placeholder:
        run = copy.deepcopy(separate)
        for child in list(run):
            if child.tag != qn("w:rPr"):
                run.remove(child)
        text = run.makeelement(qn("w:t"), {})
        text.text = placeholder
        run.append(text)
        separate.addnext(run)
    return True


def emptyTablesOfContents(root, placeholder=PLACEHOLDER):
    """Empty every table of contents under *root*; the number emptied.

    Each TOC field keeps its begin, instruction, separate and end, so Word
    still knows it as a table of contents and builds it on an update; its
    stale entries make way for *placeholder* (nothing, if it is empty).
    A field of a shape not understood is named and left alone.
    """
    emptied = 0
    for separate, end in tocFields(root):
        if _emptyField(separate, end, placeholder):
            emptied += 1
        else:
            print(
                "WARNING: a table of contents of an unexpected shape is left "
                "as the template had it"
            )
    return emptied


def askToUpdateFields(document):
    """Have Word offer to update all fields when it opens *document*.

    Sets ``w:updateFields`` in the settings. Word asks once per opening and
    drops the setting the first time it saves the file, so the question
    lasts only until the document has been saved in Word (checked
    2026-12-29 against Word over COM).
    """
    settings = document.settings.element
    flag = settings.find(qn("w:updateFields"))
    if flag is None:
        flag = settings.makeelement(qn("w:updateFields"), {})
        settings.insert_element_before(flag, *_AFTER_UPDATEFIELDS)
    flag.set(qn("w:val"), "true")
