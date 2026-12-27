"""Renderer cho contour hốc và vùng bao vật."""

from typing import Mapping

import cv2
import numpy as np


def vẽ_hốc_và_vật(
    ảnh_nắn_thẳng: np.ndarray,
    masks_hốc: Mapping[str, np.ndarray],
    mask_vật: np.ndarray,
) -> np.ndarray:
    """Trả ảnh overlay; không ghi file và không thay đổi đầu vào."""
    if ảnh_nắn_thẳng.ndim != 3 or ảnh_nắn_thẳng.shape[:2] != mask_vật.shape:
        raise ValueError("Frame and object mask must have matching dimensions.")
    overlay = ảnh_nắn_thẳng.copy()
    for mask in masks_hốc.values():
        if mask.shape != mask_vật.shape:
            raise ValueError("Pocket masks must match object mask.")
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(overlay, contours, -1, (0, 255, 0), 2, lineType=cv2.LINE_AA)
    contours, _ = cv2.findContours(mask_vật, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(overlay, contours, -1, (0, 0, 255), 2, lineType=cv2.LINE_AA)
    return overlay
