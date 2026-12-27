"""Tạo khay/hốc/vật tổng hợp; chỉ dùng test, không làm baseline production."""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class KhayTổngHợp:
    baseline_bgr: np.ndarray
    inspection_bgr: np.ndarray
    masks_hốc: dict[str, np.ndarray]
    mask_vật_ground_truth: np.ndarray


def tạo_khay_tổng_hợp(có_vật_hốc_2: bool = True, kích_thước: tuple[int, int] = (180, 300)) -> KhayTổngHợp:
    height, width = kích_thước
    baseline = np.full((height, width, 3), 70, dtype=np.uint8)
    masks = {"hốc_001": np.zeros((height, width), dtype=np.uint8), "hốc_002": np.zeros((height, width), dtype=np.uint8)}
    cv2.ellipse(masks["hốc_001"], (width // 4, height // 2), (width // 9, height // 3), 0, 0, 360, 255, -1)
    cv2.ellipse(masks["hốc_002"], (width * 3 // 4, height // 2), (width // 9, height // 3), 0, 0, 360, 255, -1)
    inspection = baseline.copy()
    object_mask = np.zeros((height, width), dtype=np.uint8)
    if có_vật_hốc_2:
        cv2.rectangle(object_mask, (width * 3 // 4 - width // 15, height // 3), (width * 3 // 4 + width // 15, height * 2 // 3), 255, -1)
        inspection[object_mask > 0] = (0, 0, 220)
    return KhayTổngHợp(baseline, inspection, masks, object_mask)
