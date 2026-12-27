"""Kiem thu tu dong khoa chat ranh gioi 4 tang, tach thi giac do vat/khuon mat va docs."""

import ast
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"

EXPECTED_TOP_PACKAGES = {
    "dung_chung",
    "tang_1_phan_cung",
    "tang_2_logic_va_thi_giac",
    "tang_3_du_lieu_bao_mat",
    "tang_4_giao_dien",
}

REQUIRED_DOCS = (
    "docs/README.md",
    "docs/LO_TRINH.md",
    "docs/00_kien_truc_tong_the/tong_quan_he_thong.md",
    "docs/00_kien_truc_tong_the/so_do/industrial_cabinet_architecture.drawio",
    "docs/00_kien_truc_tong_the/so_do/plc_layer_architecture.drawio",
    "docs/01_tang_1_phan_cung/giao_tiep_plc.md",
    "docs/01_tang_1_phan_cung/camera_cam_bien_rfid.md",
    "docs/02_tang_2_logic_va_thi_giac/quy_trinh_muon_tra_va_loi.md",
    "docs/02_tang_2_logic_va_thi_giac/quy_trinh_setup_va_thi_giac.md",
    "docs/03_tang_3_du_lieu_bao_mat/csdl_va_phan_quyen.md",
    "docs/03_tang_3_du_lieu_bao_mat/bang_ma_loi.md",
    "docs/04_tang_4_giao_dien/giao_dien_hmi_va_247.md",
    "docs/quyet_dinh_kien_truc/0001_quyet_dinh_kien_truc.md",
    "src/tang_1_phan_cung/README.md",
    "src/tang_1_phan_cung/plc/README.md",
    "src/tang_2_logic_va_thi_giac/README.md",
    "src/tang_2_logic_va_thi_giac/thi_giac_do_vat/README.md",
    "src/tang_2_logic_va_thi_giac/thi_giac_khuon_mat/README.md",
    "src/tang_3_du_lieu_bao_mat/README.md",
    "src/tang_4_giao_dien/README.md",
    "src/tang_4_giao_dien/kiosk_cong_nhan/README.md",
    "src/tang_4_giao_dien/giam_sat_quan_doc/README.md",
    "src/tang_4_giao_dien/ky_su_setup_va_bao_tri/README.md",
    "src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/README.md",
)


def _prod_files(folder: Path) -> list[Path]:
    return [
        p for p in folder.rglob("*.py")
        if "tests" not in p.parts and "scripts" not in p.parts and p.name != "kiem_toan_ma_nguon.py"
    ]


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


def test_src_only_contains_four_vietnamese_layers_and_shared() -> None:
    actual = {p.name for p in SRC.iterdir() if p.is_dir() and p.name != "__pycache__"}
    assert actual == EXPECTED_TOP_PACKAGES, f"Unexpected src/ folders: {sorted(actual)}"
    for obsolete_root in ("config", "scripts", "tests"):
        assert not (ROOT / obsolete_root).exists(), f"Root folder should be colocated, found: {obsolete_root}"
    expected_ui_dirs = {
        "kiosk_cong_nhan",
        "giam_sat_quan_doc",
        "ky_su_setup_va_bao_tri",
        "bang_kiem_chung_va_mo_phong",
    }
    actual_ui_dirs = {
        p.name for p in (SRC / "tang_4_giao_dien").iterdir()
        if p.is_dir() and p.name != "__pycache__"
    }
    assert actual_ui_dirs == expected_ui_dirs, f"Unexpected UI subfolders: {sorted(actual_ui_dirs)}"


def test_four_layer_acyclic_and_vision_separation_rules() -> None:
    shared_files = _prod_files(SRC / "dung_chung")
    t1_files = _prod_files(SRC / "tang_1_phan_cung")
    obj_vision = _prod_files(SRC / "tang_2_logic_va_thi_giac" / "thi_giac_do_vat")
    face_vision = _prod_files(SRC / "tang_2_logic_va_thi_giac" / "thi_giac_khuon_mat")
    reconcil = [SRC / "tang_2_logic_va_thi_giac" / "reconciliation.py"]
    service = [SRC / "tang_2_logic_va_thi_giac" / "service.py"]
    t3_files = _prod_files(SRC / "tang_3_du_lieu_bao_mat")

    violations: list[str] = []
    violations.extend(_check_forbidden(shared_files, (
        "src.tang_1_phan_cung", "src.tang_2_logic_va_thi_giac",
        "src.tang_3_du_lieu_bao_mat", "src.tang_4_giao_dien",
        "fastapi", "starlette",
    )))
    violations.extend(_check_forbidden(t1_files, (
        "src.tang_2_logic_va_thi_giac", "src.tang_3_du_lieu_bao_mat",
        "src.tang_4_giao_dien", "fastapi", "starlette",
    )))
    violations.extend(_check_forbidden(obj_vision + reconcil, (
        "src.tang_1_phan_cung", "src.tang_3_du_lieu_bao_mat",
        "src.tang_4_giao_dien", "src.tang_2_logic_va_thi_giac.thi_giac_khuon_mat",
        "fastapi", "starlette",
    )))
    violations.extend(_check_forbidden(face_vision, (
        "src.tang_1_phan_cung", "src.tang_3_du_lieu_bao_mat",
        "src.tang_4_giao_dien", "src.tang_2_logic_va_thi_giac.thi_giac_do_vat",
        "fastapi", "starlette",
    )))
    violations.extend(_check_forbidden(service, (
        "src.tang_4_giao_dien", "fastapi", "starlette",
    )))
    violations.extend(_check_forbidden(t3_files, (
        "src.tang_1_phan_cung", "src.tang_4_giao_dien",
        "fastapi", "starlette",
    )))
    assert not violations, "Vi pham ranh gioi kien truc:\n" + "\n".join(violations)


def test_docs_tree_layer_readmes_and_drawio_files_are_valid() -> None:
    missing = [rel for rel in REQUIRED_DOCS if not (ROOT / rel).is_file()]
    assert not missing, "Thieu file tai lieu bat buoc:\n" + "\n".join(missing)

    for rel in (
        "docs/00_kien_truc_tong_the/so_do/industrial_cabinet_architecture.drawio",
        "docs/00_kien_truc_tong_the/so_do/plc_layer_architecture.drawio",
    ):
        root_el = ET.fromstring((ROOT / rel).read_text(encoding="utf-8"))
        diagrams = root_el.findall("diagram")
        assert len(diagrams) == 2, f"Expected 2 pages in {rel}, got {len(diagrams)}"


def test_every_src_module_folder_has_complete_vietnamese_spec() -> None:
    ignored_names = {"__pycache__", "tests", "scripts", "static"}
    missing_readme: list[str] = []
    incomplete_spec: list[str] = []
    checked = 0

    for folder in sorted(p for p in SRC.rglob("*") if p.is_dir()):
        if any(part in ignored_names for part in folder.relative_to(SRC).parts):
            continue
        checked += 1
        readme = folder / "README.md"
        rel = folder.relative_to(ROOT).as_posix()
        if not readme.is_file():
            missing_readme.append(rel)
            continue
        text = readme.read_text(encoding="utf-8")
        missing_bits = [
            token for token in ("## 1. Mục đích", "## 2. Đặc tính", "## 3. Logic", "## 4. Quy trình", "## 5. Xử lý Lỗi", "```mermaid")
            if token not in text
        ]
        if missing_bits:
            incomplete_spec.append(f"{rel}: missing {missing_bits}")

    assert checked >= 68, f"Expected >= 68 module folders (19 core + 49 components), got {checked}"
    assert not missing_readme, "Folders missing README.md:\n" + "\n".join(missing_readme)
    assert not incomplete_spec, "Incomplete module specs:\n" + "\n".join(incomplete_spec)

    missing_init: list[str] = []
    missing_open_decisions: list[str] = []
    leaf_count = 0
    for folder in sorted(p for p in SRC.rglob("*") if p.is_dir()):
        rel_parts = folder.relative_to(SRC).parts
        if any(part in ignored_names for part in rel_parts):
            continue
        is_component = len(rel_parts) >= 3 or (len(rel_parts) == 2 and rel_parts[0] == "dung_chung")
        if not is_component:
            continue
        leaf_count += 1
        rel = folder.relative_to(ROOT).as_posix()
        if not (folder / "__init__.py").is_file():
            missing_init.append(rel)
        text = (folder / "README.md").read_text(encoding="utf-8")
        if "## 6. Điểm Mở để Bạn Quyết định" not in text:
            missing_open_decisions.append(rel)

    assert leaf_count >= 49, f"Expected >= 49 task-level component folders, got {leaf_count}"
    assert not missing_init, "Component folders missing __init__.py:\n" + "\n".join(missing_init)
    assert not missing_open_decisions, "Component folders missing open-decision section:\n" + "\n".join(missing_open_decisions)


def test_no_broken_relative_markdown_links() -> None:
    link_pat = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    candidates = [ROOT / "README.md"] + sorted((ROOT / "docs").rglob("*.md")) + sorted(SRC.rglob("*.md"))
    broken: list[str] = []
    for md in candidates:
        txt = md.read_text(encoding="utf-8")
        for m in link_pat.finditer(txt):
            target = m.group(1).split("#")[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            if not (md.parent / target).resolve().exists():
                broken.append(f"{md.relative_to(ROOT).as_posix()} -> {target}")
    assert not broken, "Broken relative markdown links:\n" + "\n".join(broken)


def test_no_stale_legacy_references_in_docs() -> None:
    stale_pat = re.compile(
        r"vision_v2|layer[1-4]_|docs/software|ROADMAP\.md|test_vision_v2|test_quantity_control|test_architecture_boundaries"
    )
    candidates = [ROOT / "README.md"] + sorted((ROOT / "docs").rglob("*.md")) + sorted(SRC.rglob("*.md"))
    hits: list[str] = []
    for md in candidates:
        for idx, line in enumerate(md.read_text(encoding="utf-8").splitlines(), 1):
            if stale_pat.search(line):
                hits.append(f"{md.relative_to(ROOT).as_posix()}:{idx}: {line.strip()[:100]}")
    assert not hits, "Stale legacy references found in docs:\n" + "\n".join(hits)


def test_low_level_sub_specs_exist_with_test_matrices() -> None:
    expected_sub_specs = (
        "src/dung_chung/dac_ta_chuan_hop_dong_va_kiem_toan.md",
        "src/tang_1_phan_cung/plc/dac_ta_plc_worker_va_giao_thuc.md",
        "src/tang_1_phan_cung/camera/dac_ta_chup_dong_bo_va_kiem_dinh_anh.md",
        "src/tang_1_phan_cung/xac_thuc_the/dac_ta_doc_the_rfid_qr_pin.md",
        "src/tang_1_phan_cung/cam_bien/dac_ta_loadcell_va_giam_sat_ups.md",
        "src/tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w1_session_fsm.md",
        "src/tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w2_setup_va_w3_ngoai_le.md",
        "src/tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w4_nhap_hang_va_kiem_ke.md",
        "src/tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w5_quan_ly_nguoi_dung.md",
        "src/tang_2_logic_va_thi_giac/thi_giac_do_vat/dac_ta_toi_uu_pi4_va_optical_drift.md",
        "src/tang_2_logic_va_thi_giac/thi_giac_khuon_mat/dac_ta_dang_ky_va_xac_thuc_khuon_mat.md",
        "src/tang_3_du_lieu_bao_mat/co_so_du_lieu/dac_ta_migration_va_backup_247.md",
        "src/tang_3_du_lieu_bao_mat/bao_mat/dac_ta_xac_thuc_rbac_va_audit_chain.md",
        "src/tang_3_du_lieu_bao_mat/bang_chung/dac_ta_luu_tru_va_don_dia_bang_chung.md",
        "src/tang_4_giao_dien/dac_ta_hmi_va_van_hanh_247_pi4.md",
        "src/tang_4_giao_dien/kiosk_cong_nhan/dac_ta_luong_man_hinh_kiosk.md",
        "src/tang_4_giao_dien/giam_sat_quan_doc/dac_ta_luong_giam_sat_va_bao_cao.md",
        "src/tang_4_giao_dien/ky_su_setup_va_bao_tri/dac_ta_luong_setup_va_chan_doan.md",
        "src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/dac_ta_kich_ban_gia_lap_va_dong_goi_pi4.md",
    )
    missing = [rel for rel in expected_sub_specs if not (ROOT / rel).is_file()]
    assert not missing, "Missing sub-specifications:\n" + "\n".join(missing)
    no_tc = [rel for rel in expected_sub_specs if "TC-" not in (ROOT / rel).read_text(encoding="utf-8")]
    assert not no_tc, "Sub-specifications missing TC- acceptance matrix:\n" + "\n".join(no_tc)
