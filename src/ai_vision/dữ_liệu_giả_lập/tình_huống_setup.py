"""Controlled perturbations of rectified images; not additional real captures."""

import cv2
import numpy as np


def tạo_tình_huống_setup(nền: np.ndarray, có_vật: np.ndarray, mask_hốc: np.ndarray) -> dict[str, np.ndarray]:
    if nền.shape != có_vật.shape or mask_hốc.shape != nền.shape[:2] or not np.any(mask_hốc):
        raise ValueError("Images and pocket mask must share rectified geometry.")
    x, y, width, height = cv2.boundingRect(mask_hốc)
    margin = max(3, round(max(width, height) * 0.03))
    x0, y0 = max(0, x - margin), max(0, y - margin)
    x1, y1 = min(nền.shape[1], x + width + margin), min(nền.shape[0], y + height + margin)
    removed = có_vật.copy()
    removed[y0:y1, x0:x1] = nền[y0:y1, x0:x1]
    glare = có_vật.copy()
    head_region = np.zeros_like(mask_hốc, dtype=bool)
    head_region[y:y + max(1, height // 3), x:x + width] = True
    glare[head_region & (mask_hốc > 0)] = 255
    return {
        "remove_one_tool_synthetic": removed,
        "blur_synthetic": cv2.GaussianBlur(có_vật, (15, 15), 4),
        "brightness_synthetic": np.clip(có_vật.astype(np.int16) + 70, 0, 255).astype(np.uint8),
        "glare_synthetic": glare,
    }
