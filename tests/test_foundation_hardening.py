"""Regression tests for clean software foundation boundaries and configuration."""

import ast
from pathlib import Path
import tomllib

from src.ai_vision import setup_runner
from src.system.app.main import resolve_cors_settings
from src.system.app.vision_setup_routes import resolve_runs_dir

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_src_has_no_imports_from_scripts():
    violations = []
    for path in sorted((REPO_ROOT / "src").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "scripts" or alias.name.startswith("scripts."):
                        violations.append(f"{path.relative_to(REPO_ROOT)}:{node.lineno}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module == "scripts" or node.module.startswith("scripts."):
                    violations.append(f"{path.relative_to(REPO_ROOT)}:{node.lineno}: from {node.module}")
    assert not violations, "src/ must not import from scripts/:\n" + "\n".join(violations)


def test_setup_runner_and_cli_wrapper_share_implementation():
    from scripts import chay_gia_lap_tu_tang_3 as cli_wrapper

    assert cli_wrapper.run is setup_runner.run
    assert cli_wrapper._pocket_policy is setup_runner._pocket_policy


def test_resolve_runs_dir_defaults_outside_scratch_crops_and_respects_env(monkeypatch, tmp_path):
    monkeypatch.delenv("VISION_RUNTIME_DIR", raising=False)
    default_dir = resolve_runs_dir(REPO_ROOT)
    assert default_dir.parts[-2:] == ("runtime_data", "vision_setup_profiles")
    assert "scratch_crops" not in default_dir.parts

    custom_dir = tmp_path / "custom_profiles"
    monkeypatch.setenv("VISION_RUNTIME_DIR", str(custom_dir))
    assert resolve_runs_dir(REPO_ROOT) == custom_dir.resolve()


def test_cors_settings_forbid_wildcard_with_credentials(monkeypatch):
    monkeypatch.delenv("CORS_ALLOWED_ORIGINS", raising=False)
    monkeypatch.delenv("CORS_ALLOW_CREDENTIALS", raising=False)
    default_cfg = resolve_cors_settings()
    assert default_cfg["allow_origins"] == ["http://127.0.0.1:8000", "http://localhost:8000"]
    assert default_cfg["allow_credentials"] is False

    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "*")
    monkeypatch.setenv("CORS_ALLOW_CREDENTIALS", "true")
    wildcard_cfg = resolve_cors_settings()
    assert wildcard_cfg["allow_origins"] == ["*"]
    assert wildcard_cfg["allow_credentials"] is False

    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://kiosk.local:8000, http://127.0.0.1:8000")
    monkeypatch.setenv("CORS_ALLOW_CREDENTIALS", "true")
    explicit_cfg = resolve_cors_settings()
    assert explicit_cfg["allow_origins"] == ["http://kiosk.local:8000", "http://127.0.0.1:8000"]
    assert explicit_cfg["allow_credentials"] is True


def test_readme_is_clean_utf8_and_documents_rpi4_and_runtime_dir():
    raw = (REPO_ROOT / "README.md").read_bytes()
    assert b"\x00" not in raw
    text = raw.decode("utf-8")
    assert "Raspberry Pi 4" in text
    assert "VISION_RUNTIME_DIR" in text


def test_dependency_manifests_parse_cleanly():
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    deps = " ".join(pyproject["project"]["dependencies"])
    for pkg in ("fastapi", "uvicorn", "opencv-python", "numpy", "pillow", "python-multipart", "psutil"):
        assert pkg in deps
    assert pyproject["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests"]

    req_text = (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8")
    for pkg in ("fastapi", "uvicorn", "opencv-python", "numpy", "pytest", "httpx"):
        assert pkg in req_text
