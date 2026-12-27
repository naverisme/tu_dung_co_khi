"""Automated architecture-fitness tests guarding layer boundaries & docs integrity."""

import ast
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VISION_V2 = ROOT / "src" / "vision_v2"

PURE_CORE_MODULES = (
    "types.py",
    "geometry.py",
    "pocket_evaluator.py",
    "change_detector.py",
    "material_verifier.py",
    "reconciliation.py",
    "ledger.py",
    "profile_store.py",
    "camera_capture.py",
    "plc_bridge.py",
)

PURE_VISION_MODULES = (
    "geometry.py",
    "pocket_evaluator.py",
    "change_detector.py",
    "material_verifier.py",
)

REQUIRED_DOCS = (
    "docs/README.md",
    "docs/ROADMAP.md",
    "docs/software/00-architecture/system-overview.md",
    "docs/software/00-architecture/diagrams/industrial_cabinet_architecture.drawio",
    "docs/software/00-architecture/diagrams/plc_layer_architecture.drawio",
    "docs/software/01-hardware-layer/plc-communication.md",
    "docs/software/01-hardware-layer/camera-sensors-rfid.md",
    "docs/software/02-operation-logic/workflows-borrow-return.md",
    "docs/software/02-operation-logic/setup-and-vision.md",
    "docs/software/03-data-and-security/database-and-rbac.md",
    "docs/software/03-data-and-security/error-codes.md",
    "docs/software/04-user-interface/hmi-and-ops.md",
    "docs/software/decisions/0001-architecture-decisions.md",
)


def _imports_in_file(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            prefix = "." * node.level
            module = node.module or ""
            found.append(f"{prefix}{module}")
    return found


def test_core_modules_stay_decoupled_from_web_and_scripts() -> None:
    forbidden = ("fastapi", "starlette", "src.system", "scripts")
    violations: list[str] = []
    for filename in PURE_CORE_MODULES:
        path = VISION_V2 / filename
        for mod in _imports_in_file(path):
            if any(mod == bad or mod.startswith(f"{bad}.") for bad in forbidden):
                violations.append(f"{filename} imports {mod}")
    assert not violations, "Core modules violated web/scripts boundary:\n" + "\n".join(violations)


def test_vision_modules_do_not_import_plc_ledger_or_camera() -> None:
    forbidden_rel = (".plc_bridge", ".ledger", ".camera_capture", "plc_bridge", "ledger", "camera_capture")
    violations: list[str] = []
    for filename in PURE_VISION_MODULES:
        path = VISION_V2 / filename
        for mod in _imports_in_file(path):
            if any(mod == bad or mod.startswith(f"{bad}.") or mod.endswith(bad) for bad in forbidden_rel):
                violations.append(f"{filename} imports {mod}")
    assert not violations, "Vision modules violated 1-way dependency rule:\n" + "\n".join(violations)


def test_docs_tree_and_drawio_files_are_valid() -> None:
    missing = [rel for rel in REQUIRED_DOCS if not (ROOT / rel).is_file()]
    assert not missing, "Missing required documentation files:\n" + "\n".join(missing)

    for rel in (
        "docs/software/00-architecture/diagrams/industrial_cabinet_architecture.drawio",
        "docs/software/00-architecture/diagrams/plc_layer_architecture.drawio",
    ):
        root_el = ET.fromstring((ROOT / rel).read_text(encoding="utf-8"))
        diagrams = root_el.findall("diagram")
        assert len(diagrams) == 2, f"Expected 2 pages in {rel}, got {len(diagrams)}"
