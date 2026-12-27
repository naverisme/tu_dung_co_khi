# Repository Guidelines

## Project Structure & Module Organization

Application code lives under `src/`. Core audit types and orchestration are in `src/core/`; computer-vision algorithms are grouped in `src/ai_vision/inspection/` and tray localization in `src/ai_vision/locator/`. FastAPI endpoints, the pipeline service, SQLite access, and Modbus integration live under `src/system/`. Browser assets are in `src/system/app/static/`.

Tests are in `tests/` and use sample images from `data/`. Runtime calibration and tray profiles belong in `config/`. Keep design material in `Docs/`; treat `scratch_crops/` as exploratory output.

## Build, Test, and Development Commands

Use Python from the repository root so `src` imports resolve correctly. No dependency manifest is currently committed; install the observed dependencies in a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install fastapi uvicorn opencv-python numpy pytest httpx python-multipart
python run_server.py
```

The server listens at `http://127.0.0.1:8000`. Run all tests with `python -m pytest -q`, or one module with `python -m pytest tests/test_audit_core_engine.py -q`. Run utilities explicitly, for example `python scripts/check_schema.py`.

## Coding Style & Naming Conventions

Follow PEP 8 with four-space indentation. Use `snake_case` for modules, functions, variables, and tests; `PascalCase` for classes; and `UPPER_SNAKE_CASE` for constants. Keep type hints on public interfaces and concise docstrings for non-obvious behavior. Do not embed calibration values in endpoint handlers. No formatter or linter is configured, so match neighboring code.

## Testing Guidelines

Tests use `pytest`, NumPy, OpenCV, and FastAPI/Starlette test clients. Name files `test_<feature>.py` and functions `test_<behavior>()`. Prefer deterministic synthetic images for geometry and segmentation changes. Cover safety invariants such as door permission, carousel rotation, verdicts, and forensic records. Avoid tests that modify committed SQLite state.

## Commit & Pull Request Guidelines

Git history is unavailable in this checkout. Use short, imperative commit subjects with an optional scope, such as `vision: improve tray contour tolerance`. Keep commits focused. Pull requests should explain the operational problem, describe behavior changes, list test commands and results, and link the relevant issue or design document. Include before/after images for UI or vision-output changes, and call out modifications to `config/`, database schemas, Modbus mappings, or safety logic.

## Data & Configuration Safety

Do not commit credentials, employee-specific production data, or new runtime database files. Treat `data/evidence/` as potentially sensitive and use sanitized samples in reviews.
