# Folder Overview

This is the test folder for the package Scriptum. Run `pytest` from this
directory and everything is collected — there is no pytest configuration;
discovery is entirely the default. `TestOverview.ipynb` explains how the
suite is driven and shows live results; `Instructions.md` is the venv/kernel
procedure for Python version changes. Before committing, run the suite with
`.venv314` and in WSL (`python3 -m pytest -q`); `.venv310` is kept as an
option and run on demand, not on every change (decided 2026-12-06). The
full gate — ruff format, ruff check, pytest on both, pyright — and its
commands are in the root AGENTS.md; `architecture/test_lint.py` runs ruff and
pyright inside the suite where they are installed and skips them elsewhere.

## Layout

- `02_basetest` — the areas, one directory each:
  - `yaml_loader` — the YAML document reader (`Scriptum.rdf.loader`)
  - `values` — the value types (text, date, image, table, colour, length, ...)
  - `parameter` — the parameter-file reader (`.par`/`.nv`)
  - `tag` — the `<tag arg=.../>` parser
  - `element` — the shared element layer, back-end free: the table
    role model both back ends fill by
  - `docx_basic` — one directory per Word case (document + template +
    `expected/` reference + `CheckReport.ipynb`): `simple`, `text`, `images`,
    `tables`; plus `ladder` — a clean template down every rung of the ladder
    (`section` to `sub5section`) with prose in every gap, which is what makes
    the placement of a repeated block observable, and one block named where
    the template does not hold it, whose warnings are pinned in full;
    and `internal_structures` — unit tests of the docx wrappers that need
    no case (e.g. `Section.delete`)
  - `pptx-basic` — the PowerPoint side: `simple` is the case, and
    `internal_structures` pins the shipped template's layout/tag inventory
    and the placement math, beside `inspect-*.ipynb` exploration notebooks
  - `conditions` — `_if_` end to end, one document per back end in one
    directory: every `_test_` operator on every source, once holding and once
    not, and `_include_` inside the branches; one `CheckReport.ipynb` for both
  - `agendaSlides` — section slides end to end (PowerPoint only): a simple
    agenda and a complex one on one template, every title saying what has to
    be highlighted on its slide; one `CheckReport.ipynb` for both
  - `colorCode` — source code with syntax colours (Pygments), one document
    per back end in one directory: every option of a listing, each title or
    head saying what it shows; beside them the unit tests of the listing
    (`test_code_listing.py`, back-end free) and of its painting
    (`test_pptx_code.py`, `test_docx_code.py`), of fitting a text from a
    file into its box (`test_fit.py`, `test_fit_settings.py`), and
    `make_templates.py`,
    which made both templates from those of `conditions`; one
    `CheckReport.ipynb` for both
  - `differential` — `test_references.py`, the registry of all cases plus
    cross-case checks
  - `convert` — `scripts/rdf2yaml.py`, the `.rdf` → `.yaml` converter
  - `architecture` — the import-layering rules of the package
  - `rdf` — **no tests**: the hand-translated YAML corpus of the historical
    `.rdf` fixtures; `yaml_loader/test_yaml_corpus.py` loads every one of them
- `04_examples` — full worked examples and starting points for own work
  (`essay`, `wordreport`, `pptreport`), each a complete case with data, tests
  and a `CheckReport.ipynb`
- `data_source` — **no tests**: the shared images, CSVs, videos and parameter
  files the cases link into their workspace as `data/`
- `conftest.py` — puts the repository root and every directory holding a
  `_setup_*.py` on `sys.path`
- `baseTestRoot.py` — shared constants and helpers (`DATA_SOURCE`,
  `ensure_link`, `setupTestEnvironment`, ...)
- `02_basetest/common_case.py` — `CaseConfig`, `run_docx_case`,
  `run_pptx_case` and the read-back helpers every case test compares with

The notebooks beside the tests are manual companions, not collected by
pytest: each `CheckReport.ipynb` spreads its case test out cell by cell so
you can look at every stage.

Third-party material in the fixtures is credited in `NOTICE.md` beside this
file — keep it current when fixtures change hands or sources.
