## SCRIPTUM a report generator

by temmel007@gmail.com, 2020-2027

This is a PYTHON implementation of a report generator to create PPTX, DOCX from content and templates, inspired by the LaTeX principle of splitting content from style

<pre>   ___   ___  ____  ____  ____  ____  __  __  __  __
  / __) / __)(  _ \(_  _)(  _ \(_  _)(  )(  )(  \/  )
  \__ \( (__  )   / _)(_  )___/  )(   )(__)(  )    (
  (___/ \___)(_)\_)(____)(__)   (__) (______)(_/\/\_)
</pre>

### Origin:
   from latin *Scriptum* "written", participle perfect to *scribere* "write"

collect classes and functions to create reports
based on a template and the python-docx and python-pptx packages

for details on
 * python-docx see https://python-docx.readthedocs.io
 * python-pptx see https://python-pptx.readthedocs.io
 * Open XML by Microsoft see https://learn.microsoft.com/en-us/office/open-xml/open-xml-sdk

### Source

see https://github.com/Embilaco/Scriptum-Report

### Install

pip install Scriptum-Report

Optional extras: `Scriptum-Report[windows]` installs `pywin32` for the
finishing step (re-save and PDF export through a running Word/PowerPoint,
Windows only); `Scriptum-Report[dates]` installs `python-dateutil` for richer
date parsing; `Scriptum-Report[code]` installs `Pygments` for source code with
syntax colours.

### What's new in 3.0

- **Format version 5:** only YAML documents with `version: 5` are read. To
  update an existing document, change `version: 4` to `version: 5` and remove
  `numbering`, which no longer exists.
- **Conditional content:** `_if_` chooses content by a parameter, a file or a
  date ([details](https://github.com/Embilaco/Scriptum-Report/blob/main/docs/rdf.md#conditional-content)).
- **Section slides (PowerPoint):** a slide lists all sections of the report
  and highlights the current one ([details](https://github.com/Embilaco/Scriptum-Report/blob/main/docs/rdf.md#section-slides)).

All changes are in the [CHANGELOG](https://github.com/Embilaco/Scriptum-Report/blob/main/CHANGELOG).

### What's new in 3.0

- **Format version 5:** only YAML documents with `version: 5` are read. To
  update an existing document, change `version: 4` to `version: 5` and remove
  `numbering`, which no longer exists.
- **Conditional content:** `_if_` chooses content by a parameter, a file or a
  date ([details](https://github.com/Embilaco/Scriptum-Report/blob/main/docs/rdf.md#conditional-content)).
- **Section slides (PowerPoint):** a slide lists all sections of the report
  and highlights the current one ([details](https://github.com/Embilaco/Scriptum-Report/blob/main/docs/rdf.md#section-slides)).

All changes are in the [CHANGELOG](https://github.com/Embilaco/Scriptum-Report/blob/main/CHANGELOG).

### License

This project is dual-licensed, and **both licenses are free of charge**:

- **Non-commercial use:** [PolyForm Noncommercial License 1.0.0](LICENSES/PolyForm-Noncommercial-1.0.0.md)
- **Commercial use:** [SCRIPTUM License for Commercial Use](LICENSES/Commercial.md) —
  free, granted to everyone, nothing to buy and no contract to sign. The
  German version, [`Commercial.de.md`](LICENSES/Commercial.de.md), is the
  authoritative one; the English is a translation.

Commercial use costs nothing and the software is provided **as is**. If you
earn with it, you are *asked* — not required — to support the project:
10–20 € per month and user is the suggestion, any amount is welcome, and
paying nothing breaches nothing. See section 6 of the license.

SPDX identifiers:

- Non-commercial: `PolyForm-Noncommercial-1.0.0`
- Commercial: `LicenseRef-SCRIPTUM-Commercial`

If you plan to use this software in a commercial setting,
please see [`LICENSES/Commercial.md`](LICENSES/Commercial.md).

### Getting started: what to read, in this order

1. [docs/Intro.md](https://github.com/Embilaco/Scriptum-Report/blob/main/docs/Intro.md),
   sections 1 to 4: the idea, the templates, the report document and a first run.
2. The worked examples in [tests/04_examples](https://github.com/Embilaco/Scriptum-Report/tree/main/tests/04_examples)
   (`wordreport`, `pptreport`, `essay`): a template, a YAML document and a
   notebook each, to run and then change. They are in the source repository,
   not in the package from PyPI.
3. [docs/tags.md](https://github.com/Embilaco/Scriptum-Report/blob/main/docs/tags.md):
   how tags are written in a Word or PowerPoint template.
4. [docs/rdf.md](https://github.com/Embilaco/Scriptum-Report/blob/main/docs/rdf.md):
   the report document. Read *The whole format on one screen* and *General
   rules*; the rest is a reference.
5. [docs/tools.md](https://github.com/Embilaco/Scriptum-Report/blob/main/docs/tools.md):
   the checkers to run on a template or a document before a build.

What changed between versions is in the
[CHANGELOG](https://github.com/Embilaco/Scriptum-Report/blob/main/CHANGELOG).
