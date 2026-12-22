"""What the docx and the pptx conditions case share.

Both documents ask the same kinds of tests and answer each with a line that
says what it is: ``TRUE - <source> - <test>`` out of ``_then_`` and ``FALSE -
<source> - <test>`` out of ``_else_``. The functions here read the documents
as plain YAML, beside the loader, so that the operators they use can be held
against the ones the loader knows.
"""

from pathlib import Path

import yaml
from common_case import CaseConfig

from Scriptum.rdf.loader.conditions import OPERATORS

CASE_DIR = Path(__file__).resolve().parent

#: Every (source, operator) pair a test may be written with: a parameter is
#: asked everything, a file only whether it is there, a date everything but.
ASKED = (
    {("parfile", operator) for operator in OPERATORS}
    | {("file", "exists")}
    | {("date", operator) for operator in OPERATORS if operator != "exists"}
)

#: The groups by title, and how the lines of each must begin.
GROUPS = {
    "A parameter - every test holds": "TRUE - parfile - ",
    "A parameter - no test holds": "FALSE - parfile - ",
    "A date - every test holds": "TRUE - date - ",
    "A date - no test holds": "FALSE - date - ",
    "A file - every test holds": "TRUE - file - ",
    "A file - no test holds": "FALSE - file - ",
    "Nothing to compare - false + warning": "FALSE - parfile - ",
}

#: The last group: tests that cannot be decided, one warning each.
WARNED = (
    "'Errors' is not in 'run.nv', so the test is false",
    "'absent.nv' is not there, so the test is false",
    "'COMPLETED' is not a number, so 'lessthan' cannot be decided",
)


def config(kind):
    """The case for one back end, ``docx`` or ``pptx``."""
    return CaseConfig(
        name=f"conditions_{kind}",
        case_dir=CASE_DIR,
        document_name=f"conditions_{kind}.yaml",
        template_doc_name=f"template.{kind}",
        output_name=f"final_report.{kind}",
        include_patterns=["*.yaml", "fragments", f"template.{kind}"],
        data_source_dir=CASE_DIR / "data",
    )


def _values(node, key):
    """Every value written under *key*, anywhere below *node*."""
    if isinstance(node, dict):
        for name, value in node.items():
            if name == key:
                yield value
            yield from _values(value, key)
    elif isinstance(node, list):
        for item in node:
            yield from _values(item, key)


def asked(kind, group):
    """(source, operator) of every test in the group titled *group*."""
    text = (CASE_DIR / f"conditions_{kind}.yaml").read_text(encoding="utf-8")
    # BaseLoader: every scalar stays the string it was written as
    document = yaml.load(text, Loader=yaml.BaseLoader)
    found = set()
    for body in _bodies(document["_content_"]):
        titles = [e.get("head", e.get("title")) for e in body if isinstance(e, dict)]
        if group not in titles:
            continue
        for test in _values(body, "_test_"):
            (source,) = {"parfile", "file", "date"} & set(test)
            found |= {(source, key) for key in test if key in OPERATORS}
    return found


def _bodies(node):
    """Every sequence in the document that directly holds entries."""
    if isinstance(node, list):
        yield node
        for item in node:
            yield from _bodies(item)
    elif isinstance(node, dict):
        for value in node.values():
            yield from _bodies(value)


def missing_tests(kind):
    """The pairs of :data:`ASKED` a document does not have in both outcomes."""
    missing = []
    for outcome, word in (("TRUE", "every test holds"), ("FALSE", "no test holds")):
        written = set()
        for group in GROUPS:
            if group.endswith(word):
                written |= asked(kind, group)
        missing += [(outcome, *pair) for pair in sorted(ASKED - written)]
    return missing
