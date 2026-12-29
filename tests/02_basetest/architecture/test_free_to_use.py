#!/usr/bin/env python3
#
# part of:
#   S C R I P T U M
#
"""Every tracked file is free to use: no trace of a corporate origin.

The rule (the owner, 2026-12-28): templates and files in the official
repository carry nothing that ties them to a company's own material -- no
brand, no corporate template name, no sensitivity label. It came up when the
test decks turned out to still name the corporate template they were once
made from: a ``<Template>`` field, and in older commits a theme with the
company's colour scheme, font scheme and fonts. None of that is visible on a
slide, which is exactly why a person checking by eye misses it and a test has
to look.

Three checks, each walking ``git ls-files`` like ``test_repo_hygiene``:

* no tracked text file, and no XML part inside a tracked Office file, holds
  a word on the list of marks below;
* no Office file names a template, company or manager in its document
  properties (``docProps/app.xml``), other than Word's own ``Normal.dotm``;
* no Office file carries a sensitivity label (``MSIP_Label_...``), which a
  corporate Office install stamps on every file it saves.

The list of marks holds **hashes**, not words: the check would otherwise be
the one tracked file that names the brands it keeps out. A word is
lower-cased and cut at every character that is not a letter or a digit
(``Brand_Template_06`` gives ``brand``, ``template``, ``06``), and each piece
is compared by the first 16 hex digits of its SHA-256. To add a mark::

    python -c "import hashlib; print(hashlib.sha256(b'word').hexdigest()[:16])"

Media (pictures, video, 3D models) are not read: their bytes match words by
chance, and a picture's content needs a person's eye anyway. The history is
not checked either -- what is committed stays, and cleaning it is the
owner's decision.
"""

import hashlib
import io
import re
import subprocess
import zipfile
from pathlib import Path

import pytest

THIS_FILE = Path(__file__).resolve()
REPO_ROOT = THIS_FILE.parents[3]

#: SHA-256 (first 16 hex digits) of the words no tracked file may contain:
#: a software company's name and its brands, found in the test templates.
MARKS = {
    "8d1a62f07ef3dba0",
    "9043834590b2c8eb",
    "8130b1252ad824a0",
    "1da4103314551ff0",
    "1c0b78f5409512d7",
    "9dd80b1c24e814af",
    "4dc291ad2a05eb71",
    "063de0773639dd9f",
    "e55cf961e69f176b",
    "73c3efd7768cc607",
    "5a77a35d45ee1bff",
    "23bc091617fd5361",
    "19ea3626baedb6cf",
    "3cc97006e0a4e03a",
    "93de0f8fc62418a0",
    "9f8d2b4ecc6eb0cd",
}

OFFICE = {".docx", ".dotx", ".docm", ".pptx", ".potx", ".pptm", ".xlsx", ".xlsm"}

#: Read as bytes and never as words: their content matches a word by chance.
MEDIA = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".bmp",
    ".ico",
    ".emf",
    ".wmf",
    ".tif",
    ".tiff",
    ".pdf",
    ".mp4",
    ".avi",
    ".mov",
    ".glb",
    ".zip",
    ".gz",
    ".whl",
}

#: Parts of an Office file that are text; the rest (media, fonts) are skipped.
TEXT_PARTS = (".xml", ".rels", ".vml", ".txt")

#: The template names an Office file may carry: none, or Word's own default.
NEUTRAL_TEMPLATES = {"", "Normal.dotm", "Normal.dot"}

WORD = re.compile(r"[a-z0-9]+")
PROPERTY = re.compile(r"<(Template|Company|Manager)>([^<]*)</\1>")


def mark_of(word):
    return hashlib.sha256(word.encode()).hexdigest()[:16]


def marked(text):
    """The words of *text* that are on the list, each once, in order."""
    found = []
    for word in WORD.findall(text.lower()):
        if word not in found and mark_of(word) in MARKS:
            found.append(word)
    return found


def tracked():
    listed = subprocess.run(
        ["git", "ls-files"], cwd=REPO_ROOT, capture_output=True, text=True
    )
    if listed.returncode != 0:
        said = " ".join(listed.stderr.split())
        pytest.skip(
            f"git ls-files failed, nothing to check here: "
            f"{said or f'exit {listed.returncode}, nothing on stderr'}"
        )
    return [REPO_ROOT / line for line in listed.stdout.splitlines() if line]


def office_parts(data):
    """(name, text) of every text part of the Office file *data*."""
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        for name in package.namelist():
            if name.lower().endswith(TEXT_PARTS):
                yield name, package.read(name).decode("utf-8", errors="replace")


def traces(name, data):
    """What ties the file *name* with content *data* to a company."""
    suffix = Path(name).suffix.lower()
    if suffix in MEDIA:
        return []
    if suffix not in OFFICE:
        words = marked(data.decode("utf-8", errors="replace"))
        return [f"{name}: {', '.join(words)}"] if words else []

    found = []
    for part, text in office_parts(data):
        words = marked(text)
        if words:
            found.append(f"{name} [{part}]: {', '.join(words)}")
        if part == "docProps/app.xml":
            for field, value in PROPERTY.findall(text):
                if value.strip() not in NEUTRAL_TEMPLATES:
                    found.append(f"{name} [{part}]: {field} is {value!r}")
        if "MSIP_Label" in text:
            found.append(f"{name} [{part}]: a sensitivity label (MSIP_Label)")
    return found


def test_no_tracked_file_carries_a_corporate_trace():
    found = []
    for path in tracked():
        if path.is_file():
            relative = path.relative_to(REPO_ROOT).as_posix()
            found.extend(traces(relative, path.read_bytes()))
    assert not found, (
        "These files are not free to use -- clean them before committing "
        "(docs: this module's docstring):\n  " + "\n  ".join(found)
    )


# ---------------------------------------------------------------------------
# The check needs its own check: a list nobody can read is a list nobody can
# tell is empty.


def office_file(parts):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as package:
        for name, text in parts.items():
            package.writestr(name, text)
    return buffer.getvalue()


def test_the_marks_are_found_in_words_cut_out_of_names():
    """The theme name that started it, with the brand at the front."""
    sample = 'name="' + "".join(chr(c) for c in (51, 68, 83)) + '_PPTX_Corp"'
    assert marked(sample) == [sample[6:9].lower()]


def test_a_mark_inside_a_longer_word_is_not_one():
    assert marked("abc3dsx a3ds 3dsmax") == []


def test_an_office_file_is_read_part_by_part():
    brand = "".join(chr(c) for c in (115, 105, 109, 117, 108, 105, 97))
    data = office_file(
        {
            "docProps/app.xml": f"<Properties><Template>{brand}</Template>"
            "</Properties>",
            "ppt/theme/theme1.xml": '<a:theme name="Office"/>',
        }
    )
    found = traces("deck.pptx", data)
    assert any("Template is" in line for line in found)
    assert any(brand in line and "Template is" not in line for line in found)


def test_word_s_own_template_and_empty_fields_are_neutral():
    data = office_file(
        {
            "docProps/app.xml": (
                "<Properties><Template>Normal.dotm</Template><Company></Company>"
                "<Manager></Manager></Properties>"
            )
        }
    )
    assert traces("report.docx", data) == []


def test_a_company_and_a_sensitivity_label_are_traces():
    data = office_file(
        {
            "docProps/app.xml": "<Properties><Company>ACME Corp</Company></Properties>",
            "docProps/custom.xml": '<property name="MSIP_Label_1234_Enabled"/>',
        }
    )
    found = traces("report.docx", data)
    assert len(found) == 2


def test_media_are_not_read_as_words():
    brand = bytes((51, 68, 83))
    assert traces("model.glb", b"\x00\x01" + brand + b"\x02") == []
    assert traces("notes.txt", b"made with " + brand) != []
