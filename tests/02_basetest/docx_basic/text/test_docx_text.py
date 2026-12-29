#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""The text docx case, built and read back.

``word_text.yaml`` is the ladder at work on ``template.docx``: a title
section whose marker takes a text fill, a second section with a marker of
its own, and two instances of the blueprint ``subsection:secondsuba`` -- the
first nesting a ``subsubsection:secondsubsub1`` and, inside that, a
``sub3section:secondsub3i``, each of those three feeding a marker of its
own -- plus four ``_global_`` values the headers and footers use. Every
subsection marker takes text fills from files, and one of those files exists
nowhere on purpose, asked for three times and announced in place each time.
``subsection:secondsubb`` closes the section, and its marker is where the
``_include_`` fragment splices its three fills in; one of them is the same
missing file again. The first ``secondsuba`` marker also adds
``text:complex``, a **text block** whose placeholders the document fills by
name. The case builds from its own ``data/`` -- the workspace its
``CheckReport.ipynb`` prepares. A test that only checks the file is there
proves none of that, so this module reads the document back:

* what it *says*, against ``expected/word_text.json``, re-captured whenever
  the template or the document is rewritten: in `f143b8b` after the depth-3
  tag was renamed ``sub3section``, again from the own-``data/`` workspace
  when the test stopped linking the shared ``data_source`` pool, and last
  for the rewrite in `e8a897c`, which renamed every blueprint, gave each
  ladder level a marker of its own and left ``subsection:secondb`` out of
  the document; its last line, ``END section:second``, came in when removing
  ``section:template`` stopped deleting the paragraph that closes the
  section before it (docs/Intro.md 2.1, *Removing a section*);
* what it *shows*: the outline -- which heading style each ladder level got,
  something the text comparison cannot see -- and the globals in the header
  and footer of both sections. Where a clone lands is the business of
  ``test_docx_clone_order.py`` beside this file.
"""

import shutil
import sys
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")

THIS_DIR = Path(__file__).resolve().parent
CASE_ROOT = Path(__file__).resolve().parent.parent
if str(CASE_ROOT) not in sys.path:
    sys.path.append(str(CASE_ROOT))

from _setup_docx_basic import *
from common_case import (
    CaseConfig,
    checkreport_comparison,
    difference,
    drawings,
    fold,
    normalise,
    portable,
    reference,
    run_docx_case,
    said,
)

REFERENCE = THIS_DIR / "expected" / "word_text.json"


def build(tmp_path):
    """The document, typeset the way every docx case is."""
    config = CaseConfig(
        name="report",
        case_dir=THIS_DIR,
        document_name="word_text.yaml",
        template_doc_name="template.docx",
        output_name="final_report.docx",
        include_patterns=["*.yaml", "template.docx"],
        data_source_dir=THIS_DIR / "data",
        finish=False,
        createpdf=False,
    )
    return run_docx_case(config, tmp_path)


def test_document_is_created(tmp_path):
    print(f"\nWorking in {tmp_path}")

    result_path = build(tmp_path)

    assert result_path.exists(), "Expected final_report.docx to be generated"
    assert result_path.stat().st_size > 0, "Generated document should not be empty"


def test_the_document_says_what_the_reference_says(tmp_path):
    """Every paragraph, against the stored reference. The missing text files
    are announced with their path, which the runner makes absolute --
    portable() takes the workspace out again."""
    document = build(tmp_path)

    got = normalise(portable(said(document), document.parent))
    expected = [fold(line) for line in reference(REFERENCE)]

    assert got == expected, difference(expected, got)


def test_the_outline_the_fills_and_the_headers(tmp_path):
    """What the text comparison cannot see."""
    document = docx.Document(build(tmp_path))

    # each ladder level has its heading style; the depth-3 block, renamed
    # sub3section in f143b8b, is the Heading 4. Every blueprint heading in
    # this template carries prose of its own beside the tag, so a clone's
    # heading reads the template's words and then the document's.
    outline = [
        (p.style.name, p.text)
        for p in document.paragraphs
        if p.style.name.startswith("Heading")
    ]
    assert outline == [
        ("Heading 1", "SECTION TITLE"),
        ("Heading 3", "When and who?"),
        ("Heading 3", "What?"),
        ("Heading 1", "SECOND SECTION"),
        ("Heading 2", " - SUB SECONDA - Header 1"),
        ("Heading 3", "SUBSUB secondsubsub1This is s subsection ITEM head"),
        ("Heading 4", "SUB3 secondsub3iThis is s sub3section SUBITEM head"),
        ("Heading 2", " - SUB SECONDA - Header 2"),
        ("Heading 2", " - SUB SECONDB - Header 3"),
    ]

    # from the case's own data/: dolor.txt lands four times -- once in each
    # instance of secondsuba, once in secondsubb's own marker and once more
    # through the _include_ fragment -- bootseal.txt twice, once directly and
    # once from the fragment, and title.txt twice, once as the title's
    # description and once as a placeholder of the text block. Only
    # donotexist.txt exists nowhere, and each of the three asking for it is
    # answered where it asked.
    texts = [p.text.strip() for p in document.paragraphs]
    assert sum(text.startswith("Lorem ipsum") for text in texts) == 4
    assert sum(text.startswith("The moon fell") for text in texts) == 2
    # counted by occurrence rather than by paragraph: the second one is a
    # placeholder *inside* a sentence of the text block, and that is the case
    # worth having -- it proves a value renders where its tag stood instead
    # of replacing the whole run it shared with the words either side of it
    assert sum("A title is everything" in text for text in texts) == 2
    announced = [
        text
        for text in texts
        if text.startswith("file ") and text.endswith("not found")
    ]
    assert len(announced) == 3
    # the two instances of secondsuba stand together where the blueprint
    # stood, and every ordinary paragraph the template holds after it stays
    # behind both -- 'Between the subsections' used to land in the gap
    # between instance 1 and instance 2, and the paragraphs that surrounded
    # the pruned secondsubb blueprint now meet with nothing in between. The
    # section's own marker fill comes last of all. The ladder case
    # beside this one pins that rule on its own.
    order = [
        texts.index(text)
        for text in (
            "Before the subsections",
            "- SUB SECONDA - Header 1",
            "- SUB SECONDA - Header 2",
            "Between the subsections",
            "- SUB SECONDB - Header 3",
            "This is just behind that missing subsection secondsubb",
            "After the subsections",
            "Where will this end?",
        )
    ]
    assert order == sorted(order), order

    # no pictures in this case; the globals reach header and footer of both sections
    assert len(document.inline_shapes) == 0
    assert len(document.sections) == 2
    for section in document.sections:
        header = " ".join(p.text for p in section.header.paragraphs)
        assert (
            "Report ID 4711" in header and "Date published: 01. August 2020" in header
        )
        assert [drawings(p) for p in section.header.paragraphs if drawings(p)] == [
            [(0.8, 1.25)]
        ]
        assert [p.text for p in section.footer.paragraphs if p.text.strip()] == [
            "Foot sec title ID 4711"
        ]


def test_takeindent_places_what_each_marker_adds(tmp_path):
    """Where the added content sits, which the reference cannot see.

    An indent is not text, so no ``expected/*.json`` can hold this in either
    direction -- the same blind spot as the page breaks and the clone
    placement before it. The template flags three of its six markers, and
    the pair worth having is ``secondsuba`` against ``secondsubb``: both sit
    at 1.25 cm and they differ **only** by the flag, so a run that ignored
    it, or one that applied it everywhere, fails here and nowhere else.
    """
    document = docx.Document(build(tmp_path))

    def indents(text):
        """Every paragraph opening with *text*, by left indent in cm.

        A list rather than the first hit: dolor.txt and bootseal.txt each
        land at more than one marker, and which of them took the indent is
        the whole question.
        """
        found = [
            p.paragraph_format.left_indent
            for p in document.paragraphs
            if p.text.strip().startswith(text)
        ]
        assert found, f"{text!r} is not in the document"
        return [None if left is None else round(left.cm, 2) for left in found]

    # flagged, and nested: the block lands on the marker rather than at the
    # margin between two paragraphs that sit well inside the subsection
    assert indents("Here is a marker inside sub3") == [3.75]
    assert indents("feed the marker for sub3section") == [3.75]
    assert indents("Here is another marker inside subsub") == [2.5]
    assert indents("feed the marker for subsubsection") == [2.5]

    # the pair that only the flag separates: secondsuba's two markers and
    # secondsubb's all sit at 1.25, and only the last is flagged
    assert indents("Marker of secondsuba not taking care") == [1.25, 1.25]
    assert indents("Marker of secondsubb, taking care") == [1.25]

    # dolor.txt lands four times -- twice at secondsuba's unflagged markers,
    # then at secondsubb's flagged one and once more through the _include_
    # fragment spliced into it, which takes the indent like anything else
    # added there
    assert indents("Lorem ipsum") == [None, None, 1.25, 1.25]
    assert indents("The moon fell") == [None, 1.25]

    # both multi-paragraph blocks are added at an unflagged marker, so they
    # keep the indent their blueprint was written at -- every paragraph of
    # them, which is what tells a block moving as a unit from one flattened.
    # text:prefilled lands a second time at the takestyle marker, which
    # indents through its style and writes no direct indent
    assert indents("We may add more complex texts") == [None]
    assert indents("Whenever we need to add a text") == [None, None]
    assert indents("And we are able to enter lists") == [None, None]


def test_takestyle_dresses_what_its_marker_adds(tmp_path):
    """``<marker:styled takestyle/>`` wears the style ``Styled Marker``, and
    what is added there wears it too -- unless its blueprint chose a style of
    its own. A style is not text either, so the reference cannot see this.
    """
    document = docx.Document(build(tmp_path))

    def styles(text):
        found = [
            p.style.name for p in document.paragraphs if p.text.strip().startswith(text)
        ]
        assert found, f"{text!r} is not in the document"
        return found

    # the marker's own neighbour, and both plain texts added at the marker
    assert styles("Marker in the section taking its style") == ["Styled Marker"]
    assert styles("a generic text in the marker's style") == ["Styled Marker"]
    # the style, not the runs: the green characters stay green
    assert styles("a green text in the marker's style") == ["Styled Marker"]
    green = next(p for p in document.paragraphs if p.text.startswith("a green text"))
    assert {str(run.font.color.rgb) for run in green.runs if run.text} == {"00B050"}

    # text:prefilled, once at an unflagged marker and once here: its Normal
    # opening line takes the style the second time, its list items never do
    assert styles("Whenever we need to add a text") == ["Normal", "Styled Marker"]
    assert styles("And we are able to enter lists") == [
        "List Paragraph",
        "List Paragraph",
    ]


def test_a_linked_header_gets_its_global_text_once(tmp_path):
    """A section whose header and footer are linked to the previous one reads
    the same paragraphs, so the ``_global_`` text fills (report:id,
    date:published, the footer line) meet each paragraph once per section.
    The first visit fills and consumes the tag; the second must leave the
    text alone -- neither doubled nor failed. Pinned for pictures in the
    images case, for text here."""
    case = tmp_path / "case"
    case.mkdir()
    for name in ("word_text.yaml", "textinclude1.yaml"):
        shutil.copy(THIS_DIR / name, case)
    template = docx.Document(THIS_DIR / "template.docx")
    template.sections[1].header.is_linked_to_previous = True
    template.sections[1].footer.is_linked_to_previous = True
    template.save(case / "linked.docx")

    config = CaseConfig(
        name="report",
        case_dir=case,
        document_name="word_text.yaml",
        template_doc_name="linked.docx",
        output_name="final_report.docx",
        include_patterns=["*.yaml", "linked.docx"],
        data_source_dir=THIS_DIR / "data",
        finish=False,
        createpdf=False,
    )
    document = docx.Document(run_docx_case(config, tmp_path))

    assert all(s.header.is_linked_to_previous for s in document.sections[1:])
    first = document.sections[0]
    header = " ".join(p.text for p in first.header.paragraphs)
    assert header.count("Report ID 4711") == 1
    assert header.count("Date published: 01. August 2020") == 1
    assert [p.text for p in first.footer.paragraphs if p.text.strip()] == [
        "Foot sec title ID 4711"
    ]
    leftover = [
        p.text
        for p in first.header.paragraphs + first.footer.paragraphs
        if "<" in p.text
    ]
    assert not leftover


def test_the_checkreport_notebook_would_say_identical(tmp_path):
    """The comparison ``CheckReport.ipynb`` beside this file ends with --
    plain, no ``comparable()`` -- on the same build as above: the case test
    builds from the case's own ``data/``, so test and notebook share one
    workspace and one reference. Green when the notebook would print
    IDENTICAL; anything else reports as xfailed with the first difference."""
    report = checkreport_comparison(build(tmp_path), REFERENCE)
    if report:
        pytest.xfail("CheckReport.ipynb would not say IDENTICAL -- " + report)
