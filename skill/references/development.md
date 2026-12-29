# IsoBase Development Guide

## Environment & Tests

- Python 3.12+ (repo targets 3.13 via conda; `requires-python = ">=3.12"`).
- Setup: `conda env create -f environment.yml && conda activate isobase`.
- Tests use `pytest` and **must be run from the repo root**:
  - `python -m pytest` (all tests)
  - `python -m pytest test/workflow/test_workflow.py` (specific file)
  - `python -m pytest test/llm/ -v`, `python -m pytest test/knowledge/ -v`
- Unit tests must not need API keys. Live smoke tests are manual and live under `test/*/live/` (copy `.env.example` to `.env`, fill credentials, run `python -m test.llm.live.run_llm_basic`, etc.).
- Store contract tests: `test/knowledge/stores/test_store_contract.py` is parametrized across memory / SQL / Mongo — a new store must pass it.

## Code Conventions

- Follow Google Python Style Guide; annotate every parameter and return value with types and document via docstrings.
- Use double quotes (`"`) for strings.
- Every Python file starts with a docblock:

```python
#! python3
# -*- encoding: utf-8 -*-
"""
Short description.

@File   :   filename.py
@Created:   YYYY/MM/DD HH:MM
@Author :   SwordJack
@Contact:   https://github.com/SwordJack/
"""
```

- Tests mirror the source tree under `test/` (e.g. `isobase/core/logger.py` → `test/core/test_logger.py`).
- Prefer reusing `isobase.core` (files/logging/images) rather than duplicating helpers.
- Keep `isobase.llm` layered: Data (`entities.py`) → Logic (`tools/`) → Adapters (`providers/`); providers own all vendor-specific JSON.
- Keep database code framework-neutral and isolated per backend.
- Only `core` and `locale` symbols are re-exported from `isobase/__init__.py`; import subpackages directly.

## Git & Branches

- `main` — release; `develop` — integration.
- New branches from `develop`, named `<name>/<type>_<desc>` with prefixes: `feature_`, `fix_`, `hotfix_*` (to `main`), `docs_`, `test_`, `chore_`.
- Merged branches are renamed `zarchive/<name>/<branch>`.

## Packaging

- Conda distribution uses rattler-build with V1 recipe at `.conda/recipe.yaml`.
- V1 recipe syntax: `context` variables, Jinja2 `${{ ... }}`, env access via `env.get("BUILD_VERSION", default="0.0.0")` (not `environ.get`).
- CI passes `BUILD_VERSION` env var; build script is `python -m pip install . -vv` under `source.path: ..`.
- `pyproject.toml` uses hatchling and packages `isobase`.

## Docs

- Bilingual docs exist for several modules: `README.md` / `README.zh-cn.md`, `QUICKSTART.md` / `QUICKSTART.zh-cn.md`; developer guide in `docs/developer.md` / `developer.zh-cn.md`.
- Module READMEs are sometimes ahead/behind the code — verify signatures in source before documenting or coding.
