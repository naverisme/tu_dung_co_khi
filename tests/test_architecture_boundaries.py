"""Automated architecture-fitness tests guarding the 4-layer package structure & docs."""

import ast
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

EXPECTED_TOP_PACKAGES = {
    "shared",
    "layer1_hardware",
    "layer2_operation_logic",
    "layer3_data_security",
    "layer4_interface",
}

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
    "src/layer1_hardware/README.md",
    "src/layer2_operation_logic/README.md",
    "src/layer3_data_security/README.md",
    "src/layer4_interface/README.md",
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


def _check_forbidden(files: list[Path], forbidden_prefixes: tuple[str, ...]) -> list[str]:
    violations: list[str] = []
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        for mod in _imports_in_file(path):
            if any(mod == bad or mod.startswith(f"{bad}.") for bad in forbidden_prefixes):
                violations.append(f"{rel} imports {mod}")
    return violations


def test_src_top_level_contains_only_four_layers_and_shared() -> None:
    actual = {p.name for p in SRC.iterdir() if p.is_dir() and p.name != "__pycache__"}
    assert actual == EXPECTED_TOP_PACKAGES, f"Unexpected src/ folders: {sorted(actual)}"


def test_four_layer_acyclic_dependency_rules() -> None:
    shared_files = list((SRC / "shared").rglob("*.py"))
    layer1_files = list((SRC / "layer1_hardware").rglob("*.py"))
    vision_files = list((SRC / "layer2_operation_logic" / "vision").rglob("*.py")) + [
        SRC / "layer2_operation_logic" / "reconciliation.py",
    ]
    service_files = [SRC / "layer2_operation_logic" / "service.py"]
    layer3_files = list((SRC / "layer3_data_security").rglob("*.py"))

    violations = []
    violations.extend(_check_forbidden(shared_files, (
        "src.layer1_hardware", "src.layer2_operation_logic",
        "src.layer3_data_security", "src.layer4_interface",
        "fastapi", "starlette", "scripts",
    )))
    violations.extend(_check_forbidden(layer1_files, (
        "src.layer2_operation_logic", "src.layer3_data_security",
        "src.layer4_interface", "fastapi", "starlette", "scripts",
    )))
    violations.extend(_check_forbidden(vision_files, (
        "src.layer1_hardware", "src.layer3_data_security",
        "src.layer4_interface", "fastapi", "starlette", "scripts",
    )))
    violations.extend(_check_forbidden(service_files, (
        "src.layer4_interface", "fastapi", "starlette", "scripts",
    )))
    violations.extend(_check_forbidden(layer3_files, (
        "src.layer1_hardware", "src.layer4_interface",
        "fastapi", "starlette", "scripts",
    )))
    assert not violations, "Architecture boundary violations:\n" + "\n".join(violations)


def test_docs_tree_layer_readmes_and_drawio_files_are_valid() -> None:
    missing = [rel for rel in REQUIRED_DOCS if not (ROOT / rel).is_file()]
    assert not missing, "Missing required documentation files:\n" + "\n".join(missing)

    for rel in (
        "docs/software/00-architecture/diagrams/industrial_cabinet_architecture.drawio",
        "docs/software/00-architecture/diagrams/plc_layer_architecture.drawio",
    ):
        root_el = ET.fromstring((ROOT / rel).read_text(encoding="utf-8"))
        diagrams = root_el.findall("diagram")
        assert len(diagrams) == 2, f"Expected 2 pages in {rel}, got {len(diagrams)}"
