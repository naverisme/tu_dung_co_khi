"""Visualize global object candidates and pocket associations."""

from typing import Mapping

import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_nền_khay import KếtQuảVậtToànKhay


def vẽ_vật_toàn_khay(
    ảnh: np.ndarray,
    masks_hốc: Mapping[str, np.ndarray],
    kết_quả: KếtQuảVậtToànKhay,
) -> np.ndarray:
    """Green: pockets; red: assigned candidate; magenta: unassigned."""
    if ảnh.ndim != 3 or ảnh.shape[2] != 3 or ảnh.shape[:2] != kết_quả.mask_bao_toàn_khay.shape:
        raise ValueError("Image and candidate masks must match.")
    output = ảnh.copy()
    for pocket_id, mask in masks_hốc.items():
        if mask.shape != ảnh.shape[:2]:
            raise ValueError(f"Pocket mask {pocket_id} has a different shape.")
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(output, contours, -1, (0, 220, 0), 2, cv2.LINE_AA)
    for candidate in kết_quả.các_vật:
        color = (0, 0, 255) if candidate.id_hốc else (255, 0, 255)
        contours, _ = cv2.findContours(candidate.mask_bao, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(output, contours, -1, color, 2, cv2.LINE_AA)
        x, y, _, _ = candidate.bbox_xywh
        label = f"{candidate.id_vật} -> {candidate.id_hốc or 'UNASSIGNED'}"
        cv2.putText(output, label, (x, max(14, y - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.42, color, 1, cv2.LINE_AA)
    return output
