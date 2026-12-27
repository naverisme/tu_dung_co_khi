"""Run the vision setup flow from user-provided tray and pocket annotations.

This module deliberately contains no bundled/example images.  The input
manifest supplies source images, tray corners for each capture, and pocket
polygons in normalized rectified-tray coordinates.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re

import cv2
import numpy as np

from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.luồng_kiểm_tra import (
    SetupTừChốiChấtLượng,
    tạo_setup,
    kiểm_tra_theo_setup,
)
from src.ai_vision.các_mô_đun.tách_nền_khay import (
    BộĐoPixelThayĐổi,
    BộLọcNhiễuMậtĐộ,
    BộPhátHiệnVậtToànKhay,
)
from src.ai_vision.các_mô_đun.trích_xuất_hình_học import BộĐoĐộPhủTrục
from src.ai_vision.preprocessing import TrayRectifier
from src.ai_vision.trình_bày import (
    tạo_bảng_độ_phủ,
    vẽ_độ_phủ_trục,
    vẽ_pixel_trong_ngoài_hốc,
    vẽ_vật_toàn_khay,
)
from src.ai_vision.lưu_trữ.hồ_sơ_setup import lưu_setup
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.chuẩn_bị_setup import chuẩn_bị_setup
from src.ai_vision.trình_bày.ảnh_chẩn_đoán import (
    vẽ_góc_khay as _tray_overlay,
    gắn_nhãn_ảnh as _label,
    ghép_bảng_ảnh as _contact_sheet,
)

ROOT = Path(__file__).resolve().parents[2]


def _read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read input manifest {path}: {error}") from error
    if not isinstance(value, dict) or value.get("schema_version") != "vision_setup_input.v1":
        raise ValueError("Manifest schema_version must be vision_setup_input.v1.")
    return value


def _load_image(path: Path) -> np.ndarray:
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Cannot read image: {path}")
    return image


def _corners(value, name: str) -> np.ndarray:
    points = np.asarray(value, dtype=np.float32)
    if points.shape != (4, 2) or not np.isfinite(points).all():
        raise ValueError(f"{name} must contain four [x, y] tray corners in TL, TR, BR, BL order.")
    return points


def _target_size(corners: np.ndarray) -> tuple[int, int]:
    widths = (np.linalg.norm(corners[1] - corners[0]), np.linalg.norm(corners[2] - corners[3]))
    heights = (np.linalg.norm(corners[3] - corners[0]), np.linalg.norm(corners[2] - corners[1]))
    return max(2, round(float(max(widths)))), max(2, round(float(max(heights))))


def _pocket_masks(rows: list, shape: tuple[int, int]) -> dict[str, np.ndarray]:
    height, width = shape
    if not rows:
        raise ValueError("At least one pocket with a setup-provided ID and polygon is required.")
    masks = {}
    for row in rows:
        pocket_id = row.get("id")
        polygon = np.asarray(row.get("polygon_uv"), dtype=np.float32)
        if not isinstance(pocket_id, str) or not pocket_id.strip() or pocket_id in masks:
            raise ValueError("Pocket IDs must be nonempty and unique.")
        if polygon.ndim != 2 or polygon.shape[0] < 3 or polygon.shape[1] != 2:
            raise ValueError(f"Pocket {pocket_id}: polygon_uv must contain at least three normalized [u, v] points.")
        if not np.isfinite(polygon).all() or np.any(polygon < 0) or np.any(polygon > 1):
            raise ValueError(f"Pocket {pocket_id}: normalized polygon points must be within [0, 1].")
        vertices = np.rint(polygon * np.array([width - 1, height - 1])).astype(np.int32)
        mask = np.zeros((height, width), np.uint8)
        cv2.fillPoly(mask, [vertices], 255)
        if not np.any(mask):
            raise ValueError(f"Pocket {pocket_id}: polygon produced an empty mask.")
        masks[pocket_id] = mask
    occupied = np.zeros((height, width), np.uint8)
    for pocket_id, mask in masks.items():
        if np.any((occupied > 0) & (mask > 0)):
            raise ValueError(f"Pocket polygons overlap at {pocket_id}; review setup annotations.")
        occupied = cv2.bitwise_or(occupied, mask)
    return masks


def _pocket_policy(policy: dict, rows: list) -> dict:
    """Copy policy and apply explicit per-pocket occupancy/tool metadata."""
    from copy import deepcopy

    result = deepcopy(policy)
    requirements = result.setdefault("pocket_requirements", {})
    for row in rows:
        mode, tool_id = row.get("mode"), row.get("tool_id")
        if mode is None and tool_id is None:
            continue
        item = requirements.setdefault(row["id"], {})
        if mode is not None:
            if mode not in {"REQUIRED", "OPTIONAL", "MUST_BE_EMPTY", "UNREGISTERED"}:
                raise ValueError(f"Invalid occupancy mode for {row['id']}.")
            item["mode"] = mode
        if tool_id is not None:
            if not isinstance(tool_id, str) or not tool_id.strip() or len(tool_id) > 64:
                raise ValueError(f"Invalid tool_id for {row['id']}.")
            item["tool_id"] = tool_id.strip()
    return result


def _pocket_overlay(image: np.ndarray, masks: dict[str, np.ndarray]) -> np.ndarray:
    output = image.copy()
    for pocket_id, mask in masks.items():
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(output, contours, -1, (0, 255, 0), 2, cv2.LINE_AA)
        x, y, width, _ = cv2.boundingRect(max(contours, key=cv2.contourArea))
        cv2.putText(output, pocket_id, (x, max(18, y - 5)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.48, (0, 255, 0), 1, cv2.LINE_AA)
    return output


def _write_image(path: Path, image: np.ndarray) -> None:
    if not cv2.imwrite(str(path), image):
        raise OSError(f"Could not write diagnostic image {path}")


def _save_rejected_setup(output_dir: Path, manifest_path: Path, manifest: dict, source: dict,
                         empty_path: Path, occupied_path: Path, empty_raw: np.ndarray,
                         occupied_raw: np.ndarray, empty_corners: np.ndarray,
                         occupied_corners: np.ndarray, empty_rect: np.ndarray,
                         occupied_rect: np.ndarray, masks: dict[str, np.ndarray],
                         policy: dict, rejection: SetupTừChốiChấtLượng) -> dict:
    evidence = rejection.evidence
    background, aligned, delta = evidence["background"], evidence["aligned"], evidence["delta"]
    dense = evidence.get("dense_mask")
    if dense is None:
        dense = BộLọcNhiễuMậtĐộ().lọc(delta.mask)
    objects = evidence.get("objects") or BộPhátHiệnVậtToànKhay().phát_hiện(dense, masks)
    candidate_overlay = vẽ_vật_toàn_khay(aligned.ảnh_đã_căn_chỉnh, masks, objects)
    delta_limit = float(policy["quality"]["maximum_background_delta_p90"])
    measured_p90 = evidence["quality"]["số_đo"].get("background_delta_p90")
    display_max = max(1.0, float(np.percentile(delta.delta, 99.5)))
    delta_u8 = np.clip(delta.delta * (255.0 / display_max), 0, 255).astype(np.uint8)
    delta_view = cv2.applyColorMap(delta_u8, cv2.COLORMAP_TURBO)
    delta_title = f"LAB DELTA / stable p90={measured_p90} / limit={delta_limit}"
    panels = [
        ("Ảnh trống + vị trí khay", _tray_overlay(empty_raw, empty_corners, "EMPTY SOURCE / TRAY CORNERS")),
        ("Ảnh full vật + vị trí khay", _tray_overlay(occupied_raw, occupied_corners, "OCCUPIED SOURCE / TRAY CORNERS")),
        ("Khay trống sau nắn", _label(empty_rect, "RECTIFIED EMPTY")),
        ("Khay full vật sau nắn", _label(occupied_rect, "RECTIFIED OCCUPIED")),
        ("ID và vùng các hốc", _label(_pocket_overlay(empty_rect, masks), "REGISTERED POCKETS")),
        ("Baseline trống", _label(background.ảnh_nền, "FROZEN EMPTY BASELINE")),
        ("Vùng nền dùng căn chỉnh", _label(background.mask_ổn_định, "STABLE BACKGROUND MASK")),
        ("Ảnh full vật căn chỉnh", _label(aligned.ảnh_đã_căn_chỉnh, "ALIGNED OCCUPIED FRAME")),
        ("Delta Lab", _label(delta_view, delta_title)),
        ("Mask thay đổi thô", _label(delta.mask, "RAW CHANGE MASK")),
        ("Mask sau lọc mật độ", _label(dense, "DENSE CHANGE CORE")),
        ("Vùng ứng viên", _label(candidate_overlay, "CANDIDATES FOR DIAGNOSIS ONLY / QUALITY REJECTED")),
    ]
    step_artifacts = {}
    for index, (title, image) in enumerate(panels, start=1):
        key = f"step_{index:02d}"
        filename = f"{key}.png"
        _write_image(output_dir / filename, image)
        step_artifacts[key] = {"title": title, "file": filename}
    _write_image(output_dir / "delta_lab_heatmap.png", delta_view)
    _write_image(output_dir / "overview_all_steps.png", _contact_sheet(panels))
    np.save(output_dir / "delta_lab_native.npy", delta.delta.astype(np.float32), allow_pickle=False)

    pocket_records, pocket_paths = [], {}
    pocket_definitions = {row["id"]: row.get("polygon_uv") for row in manifest.get("pockets", [])}
    pockets_root = output_dir / "pockets"
    pockets_root.mkdir(exist_ok=True)
    for index, (pocket_id, mask) in enumerate(masks.items(), start=1):
        safe_id = re.sub(r"[^A-Za-z0-9_-]+", "_", pocket_id).strip("_") or "pocket"
        folder = f"pocket_{index:03d}_{safe_id}"
        pocket_dir = pockets_root / folder
        pocket_dir.mkdir(exist_ok=False)
        ys, xs = np.nonzero(mask)
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        margin = max(5, round(max(x1 - x0, y1 - y0) * 0.12))
        x0, y0 = max(0, x0 - margin), max(0, y0 - margin)
        x1, y1 = min(mask.shape[1], x1 + margin), min(mask.shape[0], y1 + margin)
        local_dense = cv2.bitwise_and(dense, mask)
        local_raw = cv2.bitwise_and(delta.mask, mask)
        local_envelope = np.zeros_like(mask)
        local_core = np.zeros_like(mask)
        assigned = [item for item in objects.các_vật if item.id_hốc == pocket_id]
        for candidate in assigned:
            local_envelope = cv2.bitwise_or(local_envelope, candidate.mask_bao)
            local_core = cv2.bitwise_or(local_core, candidate.mask_lõi)
        overlay = aligned.ảnh_đã_căn_chỉnh.copy()
        overlay[(local_core > 0) & (mask > 0)] = (0, 205, 0)
        overlay[(local_core > 0) & (mask == 0)] = (255, 0, 255)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(overlay, contours, -1, (0, 230, 230), 2, cv2.LINE_AA)
        contours, _ = cv2.findContours(local_envelope, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(overlay, contours, -1, (0, 0, 255), 2, cv2.LINE_AA)
        images = {"empty": empty_rect, "occupied_rectified": occupied_rect,
                  "aligned": aligned.ảnh_đã_căn_chỉnh, "pocket_mask": mask,
                  "raw_change_inside_pocket": local_raw, "dense_change_inside_pocket": local_dense,
                  "candidate_core": local_core, "candidate_envelope": local_envelope,
                  "candidate_vs_pocket_overlay": overlay}
        pocket_panels = []
        for name, image in images.items():
            path = f"pockets/{folder}/{name}.png"
            crop = image[y0:y1, x0:x1]
            _write_image(output_dir / path, crop)
            pocket_panels.append((name, crop))
        _write_image(pocket_dir / "overview.png", _contact_sheet(pocket_panels))
        pocket_paths[pocket_id] = f"pockets/{folder}"
        pocket_records.append({"id": pocket_id, "raw_changed_pixels": int(np.count_nonzero(local_raw)),
                              "dense_changed_pixels": int(np.count_nonzero(local_dense)),
                              "candidate_count": len(assigned),
                              "polygon_uv": pocket_definitions.get(pocket_id)})

    report = {
        "schema_version": "vision_setup_replay.v1",
        "mode": "USER_DATA_OFFLINE_SETUP_DIAGNOSTIC",
        "setup_id": manifest.get("setup_id", ""),
        "tray_id": manifest.get("setup_id", ""),
        "setup_accepted": False,
        "source_manifest": manifest.get("source_label", str(manifest_path)),
        "source_images": {"empty": source.get("empty"), "occupied_full": source.get("occupied")},
        "source_hashes": {"empty": hashlib.sha256(empty_path.read_bytes()).hexdigest(),
                          "occupied_full": hashlib.sha256(occupied_path.read_bytes()).hexdigest()},
        "tray_corners_raw_tl_tr_br_bl": {"empty": empty_corners.tolist(),
                                          "occupied": occupied_corners.tolist()},
        "rectified_size_wh": [empty_rect.shape[1], empty_rect.shape[0]],
        "quality_thresholds": {"maximum_background_delta_p90": delta_limit},
        "rejection": {"stage": evidence["stage"], "message": str(rejection),
                      "quality": evidence["quality"], "local_quality": evidence.get("local_quality")},
        "pockets": pocket_records,
        "candidates": [{"id": item.id_vật, "pocket_id": item.id_hốc,
                        "bbox_xywh": list(item.bbox_xywh), "changed_core_pixels": item.pixel_lõi,
                        "envelope_pixels": item.pixel_bao}
                       for item in objects.các_vật],
        "artifacts": {"overview": "overview_all_steps.png", "steps": step_artifacts,
                      "per_pocket": pocket_paths, "native_delta_map": "delta_lab_native.npy"},
        "interpretation": {
            "threshold_status": policy["policy_status"],
            "note": "Quality gate rejected this setup. Candidate masks are diagnostic evidence only and do not imply accepted references or a pass/fail inspection.",
            "source_images_modified": False,
        },
    }
    (output_dir / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _setup_memory_report(setup, setup_dir: Path) -> dict:
    arrays = [setup.nền.ảnh_nền, setup.nền.ngưỡng, setup.nền.mask_ổn_định]
    arrays.extend(setup.masks_hốc.values())
    arrays.extend(reference.mask_lõi for reference in setup.mẫu_vật.values())
    raw_array_bytes = int(sum(array.nbytes for array in arrays))
    npz_bytes = (setup_dir / "setup_arrays.npz").stat().st_size
    json_bytes = (setup_dir / "setup.json").stat().st_size
    prepared = chuẩn_bị_setup(setup)
    height, width = setup.nền.ảnh_nền.shape[:2]
    projections = []
    for scale in (1.0, 0.75, 0.5):
        projected = round(raw_array_bytes * scale * scale)
        projections.append({"linear_resolution_scale": scale,
                            "pixel_area_fraction": round(scale * scale, 4),
                            "estimated_raw_array_bytes": projected,
                            "estimated_reduction_percent": round((1 - scale * scale) * 100, 1)})
    return {
        "schema_version": "vision_setup_storage.v1",
        "rectified_size_wh": [width, height],
        "pocket_count": len(setup.masks_hốc),
        "object_reference_count": len(setup.mẫu_vật),
        "persistent_disk": {"setup_arrays_npz_bytes": npz_bytes,
                            "setup_manifest_json_bytes": json_bytes,
                            "total_bytes": npz_bytes + json_bytes,
                            "npz_lossless_compression_ratio": round(npz_bytes / max(1, raw_array_bytes), 4)},
        "uncompressed_arrays": {"total_bytes": raw_array_bytes,
                                "baseline_bgr_bytes": int(setup.nền.ảnh_nền.nbytes),
                                "background_threshold_bytes": int(setup.nền.ngưỡng.nbytes),
                                "stable_mask_bytes": int(setup.nền.mask_ổn_định.nbytes),
                                "pocket_masks_bytes": int(sum(mask.nbytes for mask in setup.masks_hốc.values())),
                                "object_reference_masks_bytes": int(sum(ref.mask_lõi.nbytes for ref in setup.mẫu_vật.values()))},
        "prepared_runtime_array_bytes": int(prepared.retained_array_bytes),
        "memory_note": "Array payload measurement; excludes Python/OpenCV object overhead, temporary processing buffers, and process RSS.",
        "resolution_projection": projections,
        "recommendation": "The saved NPZ uses lossless compression. Keep full resolution for now; treat lower-resolution rows as estimates only and validate edge/placement accuracy before adopting any size reduction.",
    }


def run(manifest_path: Path, output_dir: Path, policy_path: Path, on_core_ready=None) -> dict:
    manifest_path = manifest_path.resolve()
    manifest = _read_json(manifest_path)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"Refusing to overwrite a non-empty output directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    source = manifest.get("images", {})
    tray = manifest.get("tray_corners_raw", {})
    empty_path = (manifest_path.parent / source.get("empty", "")).resolve()
    occupied_path = (manifest_path.parent / source.get("occupied", "")).resolve()
    empty_raw, occupied_raw = _load_image(empty_path), _load_image(occupied_path)
    empty_corners = _corners(tray.get("empty"), "tray_corners_raw.empty")
    occupied_corners = _corners(tray.get("occupied"), "tray_corners_raw.occupied")
    target_size = _target_size(empty_corners)
    rectifier = TrayRectifier(target_size)
    if manifest.get("camera_calibration"):
        from src.ai_vision.preprocessing.chuẩn_hóa_camera import BộKhửMéoCamera
        normalizer = BộKhửMéoCamera(manifest["camera_calibration"])
        empty_input, empty_points = normalizer.apply(empty_raw, empty_corners)
        occupied_input, occupied_points = normalizer.apply(occupied_raw, occupied_corners)
    else:
        empty_input, empty_points = empty_raw, empty_corners
        occupied_input, occupied_points = occupied_raw, occupied_corners
    empty_rect = rectifier.rectify(empty_input, empty_points).rectified_bgr
    occupied_rect = rectifier.rectify(occupied_input, occupied_points).rectified_bgr
    if empty_rect.shape != occupied_rect.shape:
        raise ValueError("Rectified empty and occupied images do not share the same tray geometry.")
    masks = _pocket_masks(manifest.get("pockets", []), empty_rect.shape[:2])

    policy = _pocket_policy(json.loads(policy_path.read_text(encoding="utf-8")), manifest.get("pockets", []))
    try:
        setup = tạo_setup(str(manifest.get("setup_id", "")).strip(), [empty_rect], occupied_rect, masks, policy)
    except SetupTừChốiChấtLượng as error:
        if on_core_ready is not None:
            on_core_ready({"setup_id": str(manifest.get("setup_id", "")).strip(), "setup_accepted": False,
                "production_ready": False, "quality": error.evidence["quality"], "pockets": [],
                "summary": {"needs_review": True}, "rejection_stage": error.evidence["stage"]})
        return _save_rejected_setup(output_dir, manifest_path, manifest, source,
                                    empty_path, occupied_path, empty_raw, occupied_raw,
                                    empty_corners, occupied_corners, empty_rect, occupied_rect,
                                    masks, policy, error)
    result = kiểm_tra_theo_setup(setup, occupied_rect, setup.id_setup, chế_độ="chan_doan")
    if on_core_ready is not None:
        on_core_ready({**result.báo_cáo, "setup_accepted": True, "profile_saved": False})
    objects = result.ứng_viên or BộPhátHiệnVậtToànKhay().phát_hiện(result.mask_lõi, masks)
    pixel_measurements = BộĐoPixelThayĐổi().đo(objects, masks)
    axis_measurements = BộĐoĐộPhủTrục().đo(objects, masks)

    panels = [
        ("01 Ảnh trống + góc khay", _tray_overlay(empty_raw, empty_corners, "EMPTY SOURCE / MANUAL TRAY POSITION")),
        ("02 Ảnh full vật + góc khay", _tray_overlay(occupied_raw, occupied_corners, "OCCUPIED SOURCE / MANUAL TRAY POSITION")),
        ("03 Nắn thẳng - khay trống", _label(empty_rect, "RECTIFIED EMPTY REFERENCE")),
        ("04 Nắn thẳng - full vật", _label(occupied_rect, "RECTIFIED OCCUPIED REFERENCE")),
        ("05 ID và viền từng hốc", _label(_pocket_overlay(empty_rect, masks), "SETUP POCKET IDS / POLYGONS")),
        ("06 Mặt nạ vùng hốc", _label(np.maximum.reduce(list(masks.values())), "POCKET MASKS")),
        ("07 Nền trống đã đăng ký", _label(setup.nền.ảnh_nền, "FROZEN EMPTY BASELINE")),
        ("08 Vùng nền ổn định", _label(setup.nền.mask_ổn_định, "STABLE BACKGROUND FOR ALIGNMENT / LIGHT")),
        ("09 Ảnh full vật sau căn chỉnh", _label(result.ảnh_đã_căn, "ALIGNED OCCUPIED FRAME")),
        ("10 Mặt nạ thay đổi thô", _label(result.mask_thô, "RAW CHANGE PIXELS")),
        ("11 Thay đổi sau lọc mật độ", _label(result.mask_lõi, "DENSE CHANGE CORE / NO ENVELOPE")),
        ("12 Pixel thay đổi nhỏ được giữ", _label(objects.mask_thay_đổi_nhỏ, "SMALL / SPARSE CHANGES RETAINED FOR REVIEW")),
        ("13 Bao ứng viên vật", _label(objects.mask_bao_toàn_khay, "WIDE CANDIDATE ENVELOPE")),
        ("14 Gán ứng viên vào hốc", _label(vẽ_vật_toàn_khay(result.ảnh_đã_căn, masks, objects), "CANDIDATE AND POCKET ASSOCIATION")),
        ("15 Pixel trong/ngoài hốc", _label(vẽ_pixel_trong_ngoài_hốc(result.ảnh_đã_căn, masks, pixel_measurements), "CORE PIXEL SUPPORT: INSIDE / OUTSIDE")),
    ]
    if result.ảnh_đã_bù is not None:
        base_lab = cv2.cvtColor(setup.nền.ảnh_nền, cv2.COLOR_BGR2LAB).astype(np.float32)
        current_lab = cv2.cvtColor(result.ảnh_đã_bù, cv2.COLOR_BGR2LAB).astype(np.float32)
        delta = np.linalg.norm(base_lab - current_lab, axis=2)
        high = max(1.0, float(np.percentile(delta, 99.5)))
        delta_u8 = np.clip(delta * (255.0 / high), 0, 255).astype(np.uint8)
        delta_color = cv2.applyColorMap(delta_u8, cv2.COLORMAP_TURBO)
        panels.insert(9, ("10 Delta Lab (hiển thị tự co giãn)", _label(delta_color, "LAB DELTA HEATMAP / DISPLAY SCALE ONLY")))
        np.save(output_dir / "delta_lab_native.npy", delta.astype(np.float32), allow_pickle=False)
    charts = [vẽ_độ_phủ_trục(result.ảnh_đã_căn, candidate, masks.get(candidate.id_hốc), measurement)
              for candidate, measurement in zip(objects.các_vật, axis_measurements)]
    if charts:
        coverage_panel = tạo_bảng_độ_phủ(charts)
    else:
        coverage_panel = np.zeros((240, 640, 3), np.uint8)
        cv2.putText(coverage_panel, "No candidate: inspect input annotations / change mask",
                    (12, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    panels.append(("16 Độ phủ ngang/dọc", _label(coverage_panel, "AXIS COVERAGE PROFILES")))

    artifact_map = {}
    for index, (title, image) in enumerate(panels, start=1):
        key = f"step_{index:02d}"
        filename = f"{key}.png"
        _write_image(output_dir / filename, image)
        artifact_map[key] = {"title": title, "file": filename}
    overview = _contact_sheet([(item[0], item[1]) for item in panels])
    _write_image(output_dir / "overview_all_steps.png", overview)

    per_pocket = output_dir / "pockets"
    per_pocket.mkdir(exist_ok=True)
    pocket_artifacts = {}
    for pocket_index, (pocket_id, mask) in enumerate(masks.items(), start=1):
        safe_id = re.sub(r"[^A-Za-z0-9_-]+", "_", pocket_id).strip("_") or "pocket"
        folder_name = f"pocket_{pocket_index:03d}_{safe_id}"
        pocket_artifacts[pocket_id] = f"pockets/{folder_name}"
        pocket_dir = per_pocket / folder_name
        pocket_dir.mkdir(exist_ok=False)
        ys, xs = np.nonzero(mask)
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        margin = max(5, round(max(x1 - x0, y1 - y0) * 0.12))
        x0, y0 = max(0, x0 - margin), max(0, y0 - margin)
        x1, y1 = min(mask.shape[1], x1 + margin), min(mask.shape[0], y1 + margin)
        ids = {item["id"] for item in result.báo_cáo.get("candidates", []) if pocket_id in item["assigned_pockets"]}
        assigned = [candidate for candidate in objects.các_vật if candidate.id_vật in ids]
        candidate_core = np.zeros_like(mask)
        candidate_envelope = np.zeros_like(mask)
        for candidate in assigned:
            candidate_core = cv2.bitwise_or(candidate_core, candidate.mask_lõi)
            candidate_envelope = cv2.bitwise_or(candidate_envelope, candidate.mask_bao)
        object_overlay = result.ảnh_đã_căn.copy()
        core_inside = (candidate_core > 0) & (mask > 0)
        core_outside = (candidate_core > 0) & (mask == 0)
        object_overlay[core_inside] = (0, 205, 0)
        object_overlay[core_outside] = (255, 0, 255)
        pocket_contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(object_overlay, pocket_contours, -1, (0, 230, 230), 2, cv2.LINE_AA)
        envelope_contours, _ = cv2.findContours(candidate_envelope, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(object_overlay, envelope_contours, -1, (0, 0, 255), 2, cv2.LINE_AA)
        pocket_panels = []
        for key, frame in (("empty", empty_rect), ("occupied_rectified", occupied_rect),
                           ("aligned", result.ảnh_đã_căn), ("raw_change", result.mask_thô),
                           ("dense_change_core", result.mask_lõi), ("pocket_mask", mask),
                           ("object_core", candidate_core), ("object_envelope", candidate_envelope),
                           ("object_vs_pocket_overlay", object_overlay)):
            crop = frame[y0:y1, x0:x1]
            filename = f"{key}.png"
            _write_image(pocket_dir / filename, crop)
            pocket_panels.append((key, crop))
        _write_image(pocket_dir / "overview.png", _contact_sheet(pocket_panels, columns=3))

    setup_dir = output_dir / "setup_reference"
    lưu_setup(setup, setup_dir)
    if manifest.get("camera_calibration"):
        profile_path = setup_dir / "setup.json"
        saved = json.loads(profile_path.read_text(encoding="utf-8"))
        saved["camera_calibration"] = manifest["camera_calibration"]
        profile_path.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
    memory_usage = _setup_memory_report(setup, setup_dir)
    (setup_dir / "memory.json").write_text(json.dumps(memory_usage, ensure_ascii=False, indent=2), encoding="utf-8")
    report = {
        "schema_version": "vision_setup_replay.v1",
        "mode": "USER_DATA_OFFLINE_SETUP_REPLAY",
        "setup_id": setup.id_setup,
        "tray_id": setup.id_setup,
        "setup_accepted": True,
        "source_manifest": manifest.get("source_label", str(manifest_path)),
        "source_images": {"empty": source.get("empty"), "occupied_full": source.get("occupied")},
        "source_hashes": {"empty": hashlib.sha256(empty_path.read_bytes()).hexdigest(),
                          "occupied_full": hashlib.sha256(occupied_path.read_bytes()).hexdigest()},
        "tray_corners_raw_tl_tr_br_bl": {"empty": empty_corners.tolist(), "occupied": occupied_corners.tolist()},
        "rectified_size_wh": list(target_size),
        "pockets": [{"id": pocket_id, "polygon_uv": row["polygon_uv"],
                     "pixels": int(np.count_nonzero(masks[pocket_id]))}
                    for pocket_id, row in zip(masks, manifest["pockets"])],
        "processing": result.báo_cáo,
        "memory_usage": memory_usage,
        "candidates": [{"id": item.id_vật, "pocket_id": item.id_hốc,
                        "bbox_xywh": list(item.bbox_xywh), "changed_core_pixels": item.pixel_lõi,
                        "envelope_pixels": item.pixel_bao}
                       for item in objects.các_vật],
        "axis_measurements": [{"id": item.id_vật, "pocket_id": item.id_hốc,
                               "changed_rows": item.số_hàng_có_thay_đổi,
                               "changed_columns": item.số_cột_có_thay_đổi,
                               "centroid_xy": list(item.tâm_pixel_xy)} for item in axis_measurements],
        "artifacts": {"overview": "overview_all_steps.png", "steps": artifact_map,
                      "per_pocket": pocket_artifacts, "setup_profile_directory": "setup_reference",
                      "memory_report": "setup_reference/memory.json",
                      "delta_lab_native": "delta_lab_native.npy" if (output_dir / "delta_lab_native.npy").exists() else None},
        "interpretation": {
            "setup_full_image_replay_is_validation": False,
            "note": "The occupied setup photo is used to create its own reference. Replaying it visualizes the pipeline only; it is not an independent accuracy test.",
            "threshold_status": policy["policy_status"],
            "source_images_modified": False,
        },
    }
    (output_dir / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="User-authored vision_setup_input.v1 JSON")
    parser.add_argument("--output", type=Path, required=True, help="New or empty diagnostic output directory")
    parser.add_argument("--policy", type=Path,
                        default=ROOT / "config" / "các_mô_đun" / "kiểm_tra_theo_setup.json")
    args = parser.parse_args()
    report = run(args.manifest, args.output, args.policy)
    print(json.dumps({"output": str(args.output.resolve()), "pockets": len(report["pockets"]),
                      "candidates": len(report["candidates"]), "overview": str((args.output / "overview_all_steps.png").resolve()),
                      "threshold_status": report["interpretation"]["threshold_status"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
