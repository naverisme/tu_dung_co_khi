"""Render immutable numerical evidence; never rerun segmentation or modify verdicts."""

import cv2
import numpy as np
from pathlib import Path

from src.ai_vision.trình_bày.ảnh_chẩn_đoán import (
    ghép_bảng_ảnh as _contact_sheet, gắn_nhãn_ảnh as _label, vẽ_góc_khay as _tray_overlay,
)
from src.ai_vision.các_mô_đun.tách_nền_khay import BộĐoPixelThayĐổi, BộPhátHiệnVậtToànKhay
from src.ai_vision.các_mô_đun.trích_xuất_hình_học import BộĐoĐộPhủTrục
from src.ai_vision.trình_bày import vẽ_pixel_trong_ngoài_hốc, vẽ_vật_toàn_khay, vẽ_độ_phủ_trục, tạo_bảng_độ_phủ
from src.ai_vision.trình_bày.vẽ_kiểm_tra_setup import vẽ_kiểm_tra_setup
from .tệp_nguyên_tử import ghi_json


def xuất_chẩn_đoán(setup, result, source_image, corners, rectified_result,
                   output_dir: Path, compression: int = 1, max_bytes: int = 1024**3,
                   on_preview_ready=None) -> dict:
    """Only consume evidence from the original inspection; bound output bytes."""
    written = 0

    def _write_image(path, frame):
        nonlocal written
        ok, encoded = cv2.imencode(".png", frame, [cv2.IMWRITE_PNG_COMPRESSION, compression])
        if not ok:
            raise ValueError("Không mã hóa được ảnh chẩn đoán.")
        if written + encoded.nbytes > max_bytes:
            raise ValueError("Vượt ngân sách dung lượng ảnh chẩn đoán.")
        path.write_bytes(encoded.tobytes())
        written += encoded.nbytes

    output_dir.mkdir(parents=True, exist_ok=True)
    # Publish the core views before expensive charts/contact sheets/per-pocket PNGs.
    preview_files = []
    for filename, frame in (("core_raw_change.png", result.mask_thô if result.mask_thô is not None else np.zeros_like(result.mask_lõi)),
                            ("core_dense_change.png", result.mask_lõi),
                            ("core_result_overlay.png", vẽ_kiểm_tra_setup(result, setup.masks_hốc, "CORE RESULT"))):
        _write_image(output_dir / filename, frame)
        preview_files.append(filename)
    if on_preview_ready is not None:
        on_preview_ready(preview_files)

    objects = result.ứng_viên
    if objects is None:
        objects = BộPhátHiệnVậtToànKhay().phát_hiện(np.zeros_like(result.mask_lõi), setup.masks_hốc)
    pixel_measurements = BộĐoPixelThayĐổi().đo(objects, setup.masks_hốc)
    axis_measurements = BộĐoĐộPhủTrục().đo(objects, setup.masks_hốc)

    delta = result.delta_lab if result.delta_lab is not None else np.zeros(result.mask_lõi.shape, np.float32)
    delta_scale = max(1.0, float(np.percentile(delta, 99.5)))
    delta_u8 = np.clip(delta * (255.0 / delta_scale), 0, 255).astype(np.uint8)
    delta_view = cv2.applyColorMap(delta_u8, cv2.COLORMAP_TURBO)
    global_overlay = vẽ_vật_toàn_khay(result.ảnh_đã_căn, setup.masks_hốc, objects)
    pixel_overlay = vẽ_pixel_trong_ngoài_hốc(result.ảnh_đã_căn, setup.masks_hốc, pixel_measurements)
    final_overlay = vẽ_kiểm_tra_setup(result, setup.masks_hốc, "ẢNH KIỂM TRA")
    raw_mask = result.mask_thô if result.mask_thô is not None else np.zeros_like(result.mask_lõi)
    charts = [vẽ_độ_phủ_trục(result.ảnh_đã_căn, candidate,
                             setup.masks_hốc.get(candidate.id_hốc), measurement)
              for candidate, measurement in zip(objects.các_vật, axis_measurements)]
    if charts:
        coverage = tạo_bảng_độ_phủ(charts)
    else:
        coverage = np.zeros((240, 640, 3), np.uint8)
        cv2.putText(coverage, "No measurable candidate", (12, 120), cv2.FONT_HERSHEY_SIMPLEX,
                    0.55, (255, 255, 255), 1, cv2.LINE_AA)

    panels = [
        ("01 Ảnh kiểm tra + góc", _tray_overlay(source_image, corners, "INSPECTION SOURCE / SELECTED TRAY CORNERS")),
        ("02 Ảnh kiểm tra nắn thẳng", _label(rectified_result.rectified_bgr, "RECTIFIED INSPECTION FRAME")),
        ("03 Baseline khay trống", _label(setup.nền.ảnh_nền, "SAVED EMPTY BASELINE")),
        ("04 Ảnh sau căn chỉnh", _label(result.ảnh_đã_căn, "ECC-ALIGNED INSPECTION")),
        ("05 Vùng nền ổn định", _label(result.mask_hợp_lệ, "VALID ALIGNMENT SUPPORT")),
        ("06 Delta Lab", _label(delta_view, "LAB DELTA / DISPLAY SCALE ONLY")),
        ("07 Pixel thay đổi thô", _label(raw_mask, "RAW CHANGE MASK")),
        ("08 Pixel thay đổi sau lọc", _label(result.mask_lõi, "DENSE CHANGE CORE")),
        ("09 Ứng viên và gán hốc", _label(global_overlay, "CANDIDATE ENVELOPE / POCKET ASSOCIATION")),
        ("10 Pixel trong/ngoài hốc", _label(pixel_overlay, "CORE PIXELS: INSIDE / OUTSIDE POCKET")),
        ("11 Độ phủ ngang/dọc", _label(coverage, "AXIS COVERAGE AGAINST SAVED REFERENCES")),
        ("12 Tổng kết theo hốc", final_overlay),
    ]

    output_dir.mkdir(parents=True, exist_ok=True)
    artifacts = {}
    for index, (title, image) in enumerate(panels, start=1):
        filename = f"step_{index:02d}.png"
        _write_image(output_dir / filename, image)
        artifacts[f"step_{index:02d}"] = {"title": title, "file": filename}
    _write_image(output_dir / "overview_all_steps.png", _contact_sheet(panels))
    if written + delta.nbytes + 256 > max_bytes:
        raise ValueError("Vượt ngân sách dung lượng bản đồ delta.")
    np.save(output_dir / "delta_lab_native.npy", delta.astype(np.float32), allow_pickle=False)
    written += (output_dir / "delta_lab_native.npy").stat().st_size

    pocket_artifacts, pocket_results = {}, []
    pocket_root = output_dir / "pockets"
    pocket_root.mkdir()
    for index, (pocket_id, mask) in enumerate(setup.masks_hốc.items(), start=1):
        safe_id = "".join(char if char.isalnum() or char in "-_" else "_" for char in pocket_id).strip("_") or "pocket"
        folder = f"pocket_{index:03d}_{safe_id}"
        pocket_dir = pocket_root / folder
        pocket_dir.mkdir()
        ys, xs = np.nonzero(mask)
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        margin = max(5, round(max(x1 - x0, y1 - y0) * 0.12))
        x0, y0 = max(0, x0 - margin), max(0, y0 - margin)
        x1, y1 = min(mask.shape[1], x1 + margin), min(mask.shape[0], y1 + margin)
        candidate_ids = {item["id"] for item in result.báo_cáo.get("candidates", []) if pocket_id in item["assigned_pockets"]}
        candidates = [item for item in objects.các_vật if item.id_vật in candidate_ids]
        core = np.zeros_like(mask)
        envelope = np.zeros_like(mask)
        for candidate in candidates:
            core = cv2.bitwise_or(core, candidate.mask_lõi)
            envelope = cv2.bitwise_or(envelope, candidate.mask_bao)
        object_overlay = result.ảnh_đã_căn.copy()
        object_overlay[(core > 0) & (mask > 0)] = (0, 205, 0)
        object_overlay[(core > 0) & (mask == 0)] = (255, 0, 255)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(object_overlay, contours, -1, (0, 230, 230), 2, cv2.LINE_AA)
        contours, _ = cv2.findContours(envelope, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(object_overlay, contours, -1, (0, 0, 255), 2, cv2.LINE_AA)
        pocket_panels = []
        for name, frame in (("saved_empty_reference", setup.nền.ảnh_nền),
                            ("inspection_rectified", rectified_result.rectified_bgr),
                            ("aligned", result.ảnh_đã_căn), ("delta_heatmap", delta_view),
                            ("raw_change", raw_mask), ("dense_change_core", result.mask_lõi),
                            ("pocket_mask", mask), ("candidate_core", core),
                            ("candidate_envelope", envelope), ("candidate_vs_pocket", object_overlay)):
            crop = frame[y0:y1, x0:x1]
            _write_image(pocket_dir / f"{name}.png", crop)
            pocket_panels.append((name, crop))
        _write_image(pocket_dir / "overview.png", _contact_sheet(pocket_panels))
        pocket_artifacts[pocket_id] = f"pockets/{folder}"
        row = next((item for item in result.báo_cáo.get("pockets", []) if item.get("pocket_id") == pocket_id), {})
        pocket_results.append({"pocket_id": pocket_id, "state": row.get("state", "UNKNOWN"),
                               "reasons": row.get("reasons", []),
                               "dense_changed_pixels": int(np.count_nonzero((result.mask_lõi > 0) & (mask > 0))),
                               "candidate_count": len(candidates),
                               "measurement": row.get("measurement"),
                               "comparison": row.get("comparison")})


    ghi_json(output_dir / "diagnostic_measurements.json",
              {"pockets": pocket_results, "artifacts": artifacts,
               "interpretation": "Presentation only; verdict is in immutable result.json."})
    return {"artifacts": {"overview": "overview_all_steps.png", "steps": artifacts,
                          "per_pocket": pocket_artifacts, "native_delta_map": "delta_lab_native.npy"},
            "image_bytes": written}

