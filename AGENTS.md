# Project Overview
This is a python application using python-pptx and python-docx to create documents (DOCX, PPTX) from templates. The content comes from a YAML report document — see docs/Intro.md for the concept and docs/rdf.md for the format.

## Build and Test Instructions
- Install for development: `python -m pip install -e ".[dev]"` — brings the runtime dependencies (python-docx, python-pptx, Pillow, PyYAML) plus pytest, pywin32, python-dateutil and the pinned lint tools (ruff, pyright; extra `lint` on its own).
- Tests are in folder tests; run them from there: `cd tests`, then
  `../.venv314/Scripts/python.exe -m pytest -q`, and the same suite in WSL
  (`python3 -m pytest -q`, from the worktree's `tests` under `/mnt`). Those two
  are the gate before a commit (decided 2026-12-06): the Windows venv of the
  current Python, and one Linux run. `.venv310` stays in the worktree as an
  option and is run on demand — before a release, or when something smells
  version-dependent — not on every change; CI covers both interpreters on a
  version tag, which is where a second Python belongs.
- The gate, in this order (decided 2026-12-21), from the worktree root:
  1. fix;
  2. `.venv314/Scripts/python.exe -m ruff format Scriptum scripts tests`;
  3. `.venv314/Scripts/python.exe -m ruff check --no-cache Scriptum scripts tests`
     — must be clean;
  4. pytest from `tests` on `.venv314` and in WSL, as above;
  5. `.venv314/Scripts/python.exe -m pyright --pythonpath .venv314/Scripts/python.exe`
     — must say `0 errors`. The interpreter is passed on the command line
     because it differs per machine; `tool.pyright` in pyproject.toml holds
     the rest.
  `tests/02_basetest/architecture/test_lint.py` repeats 3, the format check
  of 2 and 5 inside pytest, each skipped where its tool is not installed —
  WSL has ruff but no pyright. Install ruff there with
  `python3 -m pip install --user "ruff==0.17.8"`: `pip install -e` fails in
  WSL (old setuptools/pip), and the version must match the pin. CI runs all
  three in its `lint` job.
- Instructions for tests in tests/AGENTS.md
- Instructions for virtual envs and Python version changes in tests/Instructions.md
- Folder Scriptum contains the package (see Scriptum/AGENTS.md), docs the format documentation, scripts the shipped helpers (docs/tools.md).

## Module organization
- `import Scriptum` will import the whole package.
- In case `Scriptum` cannot be imported, prefer the editable install above over adding folders to `sys.path`.

## Working rules
- One logical change per commit, reasoning in the message; stage explicit paths.
- A user-visible change gets a terse line in the CHANGELOG `unreleased` block.
- A Python file changed for any reason that has no Scriptum header comment
  gets one in the same change, at the top of the file (after the `#!` line if
  there is one), before the docstring and imports:
  ```python
  #!/usr/bin/env python3
  #
  # part of:
  #   S C R I P T U M
  #
  ```
  Only files being changed anyway: the rest follow over time, never in one
  sweep. `Scriptum/__init__.py` is the exception: its header is the banner in
  the module docstring, so it gets no comment block.
- Nothing tracked carries an absolute path of this machine, and tracked
  notebooks store no outputs — run `python scripts/strip_notebook_outputs.py`
  after a notebook session; `tests/02_basetest/architecture/test_repo_hygiene.py`
  enforces both.
- Everything tracked is free to use (the owner, 2026-12-28): no template,
  fixture or text may carry a trace of a corporate origin -- no company or
  brand name, no corporate template, theme, colour-scheme or font name, no
  company/manager/template field in Office document properties, no
  sensitivity label. Office files hide this where nobody looks (theme names,
  `docProps/app.xml`), so check once before every commit:
  `tests/02_basetest/architecture/test_free_to_use.py` does it inside the
  gate's pytest run and must pass; its docstring says how to add a mark.
  Pictures and video are not read by it -- look at a new one yourself. A
  file made from a corporate template (such as the prototype decks under
  `tests/xx_prototypes`) is never committed, and neither is anything derived
  from it.
- The architecture is mapped in a Spatial project (MCP connector `spatial-scriptum`, registered per worktree); when the connector is available, prefer its briefing and stale-check over re-deriving structure, and record decisions there.
