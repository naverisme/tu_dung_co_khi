"""Render measured changed pixels independently of the broad envelope."""

from typing import Mapping

import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_nền_khay import KếtQuảĐoPixel


def vẽ_pixel_trong_ngoài_hốc(
    ảnh: np.ndarray,
    masks_hốc: Mapping[str, np.ndarray],
    kết_quả: KếtQuảĐoPixel,
) -> np.ndarray:
    """Green pixels are inside the assigned pocket; magenta are outside it."""
    if ảnh.ndim != 3 or ảnh.shape[2] != 3 or ảnh.shape[:2] != kết_quả.mask_pixel_trong_hốc.shape:
        raise ValueError("Frame and measured masks must match.")
    if kết_quả.mask_pixel_ngoài_hốc.shape != ảnh.shape[:2]:
        raise ValueError("Measured masks must match the frame.")
    output = ảnh.copy()
    for mask in masks_hốc.values():
        if mask.shape != ảnh.shape[:2]:
            raise ValueError("Pocket masks must match the frame.")
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(output, contours, -1, (0, 230, 230), 1, cv2.LINE_AA)
    inside = kết_quả.mask_pixel_trong_hốc > 0
    outside = kết_quả.mask_pixel_ngoài_hốc > 0
    output[inside] = (0, 210, 0)
    output[outside] = (255, 0, 255)
    cv2.rectangle(output, (0, 0), (min(ảnh.shape[1], 360), 24), (15, 15, 15), -1)
    cv2.putText(output, "GREEN: IN POCKET  MAGENTA: OUTSIDE", (6, 17),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
    return output
