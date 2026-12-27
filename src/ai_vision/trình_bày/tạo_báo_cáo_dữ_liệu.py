"""Chuyển số đo lõi thành dữ liệu JSON có schema, không đọc/ghi file."""

from typing import Mapping, Sequence

import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_nền_khay import KếtQuảĐoPixel, KếtQuảMộtHốc, KếtQuảVậtToànKhay


def tạo_báo_cáo_dữ_liệu(
    *,
    nguồn_ảnh: Mapping[str, str],
    độ_phân_giải: tuple[int, int],
    ecc: float,
    phương_pháp_căn_chỉnh: str = "ECC_EUCLIDEAN",
    ngưỡng_delta: int,
    dịch_lab: tuple[float, float, float],
    masks_hốc: Mapping[str, np.ndarray],
    trạng_thái: Sequence[KếtQuảMộtHốc],
    mask_thô: np.ndarray,
    mask_dày: np.ndarray,
    mask_bao: np.ndarray,
    artifacts: Mapping[str, str],
    góc_baseline: np.ndarray,
    góc_kiểm_tra: np.ndarray,
    vật_toàn_khay: KếtQuảVậtToànKhay | None = None,
    đo_pixel: KếtQuảĐoPixel | None = None,
) -> dict:
    """Số liệu truy vết theo từng hốc trong hệ tọa độ ảnh nắn thẳng."""
    items = []
    for item in trạng_thái:
        pocket_mask = masks_hốc[item.id_hốc]
        contours, _ = cv2.findContours(pocket_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        x, y, w, h = cv2.boundingRect(max(contours, key=cv2.contourArea))
        items.append({
            "id": item.id_hốc,
            "state": item.trạng_thái.value,
            "pocket_pixels": item.pixel_hốc,
            "raw_change_pixels": int(np.count_nonzero(cv2.bitwise_and(mask_thô, pocket_mask))),
            "dense_change_pixels": item.pixel_thay_đổi,
            "envelope_pixels": int(np.count_nonzero(cv2.bitwise_and(mask_bao, pocket_mask))),
            "dense_change_ratio": item.tỷ_lệ_thay_đổi,
            "pocket_bbox_xywh": [int(x), int(y), int(w), int(h)],
            "pocket_mask": artifacts[f"{item.id_hốc}_mask"],
            "object_candidate_mask": artifacts.get(f"{item.id_hốc}_object_candidate_mask"),
        })
    candidates = []
    if vật_toàn_khay is not None:
        for candidate in vật_toàn_khay.các_vật:
            candidates.append({
                "id": candidate.id_vật,
                "assigned_pocket_id": candidate.id_hốc,
                "assignment": "OVERLAPS_POCKET" if candidate.id_hốc else "UNASSIGNED",
                "envelope_fraction_inside_assigned_pocket": round(candidate.tỷ_lệ_trong_hốc, 5),
                "envelope_overlap_fraction_by_pocket": {key: round(value, 5) for key, value in candidate.tỷ_lệ_giao_hốc.items()},
                "dense_pixels": candidate.pixel_lõi,
                "envelope_pixels": candidate.pixel_bao,
                "bbox_xywh": list(candidate.bbox_xywh),
                "envelope_mask": artifacts.get(f"{candidate.id_vật}_envelope_mask"),
            })
    measurements = []
    if đo_pixel is not None:
        for item in đo_pixel.các_vật:
            measurements.append({
                "candidate_id": item.id_vật,
                "assigned_pocket_id": item.id_hốc,
                "changed_pixels": item.pixel_thay_đổi,
                "inside_assigned_pocket_pixels": item.pixel_trong_hốc,
                "outside_assigned_pocket_pixels": item.pixel_ngoài_hốc,
                "inside_assigned_pocket_ratio": round(item.tỷ_lệ_trong_hốc, 5),
                "outside_assigned_pocket_ratio": round(1.0 - item.tỷ_lệ_trong_hốc, 5),
            })
    return {
        "schema_version": ("vision_experiment.v3" if đo_pixel is not None else
                           "vision_experiment.v2" if vật_toàn_khay is not None else "vision_experiment.v1"),
        "coordinate_system": "rectified_tray",
        "mode": "offline_experiment",
        "source_images": dict(nguồn_ảnh),
        "rectified_size_wh": list(độ_phân_giải),
        "pre_downsampling": False,
        "localization": {
            "method": "manual_offline_input_per_frame",
            "baseline_corners_tl_tr_br_bl": góc_baseline.astype(float).tolist(),
            "inspection_corners_tl_tr_br_bl": góc_kiểm_tra.astype(float).tolist(),
        },
        "alignment": {"method": phương_pháp_căn_chỉnh, "correlation": ecc},
        "difference": {"method": "OpenCV_Lab_Euclidean_normalized_u8", "otsu_threshold": ngưỡng_delta, "global_lab_shift": list(dịch_lab)},
        "pixel_counts": {
            "raw_change": int(np.count_nonzero(mask_thô)),
            "dense_change": int(np.count_nonzero(mask_dày)),
            "object_envelope": int(np.count_nonzero(mask_bao)),
        },
        "pockets": items,
        "global_candidates": candidates,
        "core_pixel_measurements": measurements,
        "core_pixel_measurement_method": "DENSE_CHANGE_CORE_NO_ENVELOPE" if đo_pixel is not None else None,
        "envelope_role": "CANDIDATE_GROUPING_AND_ASSOCIATION_ONLY",
        "global_candidate_policy": ({
            "minimum_dense_pixels": vật_toàn_khay.ngưỡng_pixel_lõi,
            "small_change_pixels_retained": int(np.count_nonzero(vật_toàn_khay.mask_thay_đổi_nhỏ)),
            "unassigned_candidate_count": sum(candidate.id_hốc is None for candidate in vật_toàn_khay.các_vật),
        } if vật_toàn_khay is not None else None),
        "artifacts": dict(artifacts),
        "limitations": [
            "One real empty frame and one inspection frame; thresholds are experimental.",
            "Corners are supplied manually for this offline comparison; runtime tray localization is not validated.",
            "Envelope is a changed-region candidate, not a certified true object boundary.",
            "Candidate-to-pocket overlap is descriptive, not a calibrated pass/fail verdict.",
            "Changed pixels are a contrast cue, not a certified complete physical silhouette.",
        ],
    }
