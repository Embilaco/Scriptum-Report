#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""The ``fit:`` setting of ``_scriptum_``: how a text from a file is fitted
into its box. Read and checked by the loader like every setting; the rules it
feeds are in ``test_fit.py``, the boxes they make in the case tests."""

import pytest

from Scriptum.rdf.loader import Diagnostics, YamlSource, read_root

MINIMAL = """
_scriptum_:
  version: 5
  documenttype: docx
"""


def read(text, name="doc.yaml"):
    diagnostics = Diagnostics()
    source = YamlSource.from_text(text.encode("utf-8"), name, diagnostics)
    header = read_root(source, diagnostics) if source else None
    return header, diagnostics


def test_fit_is_a_mapping_of_known_keys_each_checked():
    header, diagnostics = read(
        MINIMAL + "  fit: {minsize: 9pt, wrap: no, grow: yes, keeptogether: 10, "
        "overflow: error}\n"
    )

    assert not diagnostics, diagnostics.report()
    assert header.settings.fit == {
        "minsize": 9.0,
        "wrap": False,
        "grow": True,
        "keeptogether": 10,
        "overflow": "error",
    }


def test_fit_left_out_is_every_default():
    header, diagnostics = read(MINIMAL)

    assert not diagnostics, diagnostics.report()
    assert header.settings.fit is None


@pytest.mark.parametrize(
    "written, said",
    [
        ("fit: 8pt", "fit must be a mapping"),
        ("fit: {colour: red}", "unknown fit setting 'colour'"),
        ("fit: {minsize: big}", "fit minsize must be a font size"),
        ("fit: {minsize: 0}", "fit minsize must be a font size"),
        ("fit: {wrap: maybe}", "fit wrap must be yes or no"),
        ("fit: {keeptogether: -1}", "fit keeptogether must be 0 or more"),
        ("fit: {overflow: loud}", "fit overflow must be warn or error"),
    ],
)
def test_a_wrong_fit_says_which_key(written, said):
    _, diagnostics = read(MINIMAL + f"  {written}\n")

    assert said in diagnostics.report()
