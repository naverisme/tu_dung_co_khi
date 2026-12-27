"""Deterministic stress images, not new independent camera observations."""

import cv2
import numpy as np


def tạo_biến_thể_ánh_sáng(frame: np.ndarray, pocket: np.ndarray) -> dict:
    source = frame.astype(np.float32)
    height, width = pocket.shape
    radius = max(3, round(min(height, width) * 0.06) | 1)
    spread = cv2.dilate(pocket, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (radius * 3, radius * 3)))
    soft = cv2.GaussianBlur(spread.astype(np.float32) / 255, (0, 0), radius / 2)

    def pack(image, description):
        return {"image": np.clip(image, 0, 255).astype(np.uint8), "description": description,
                "origin": "SYNTHETIC_AFTER_RECTIFICATION", "occupancy_unchanged": True}

    return {
        "original": {"image": frame.copy(), "description": "Unmodified source", "origin": "SOURCE_FILE", "occupancy_unchanged": True},
        "gain_080": pack(source * 0.8, "Multiply BGR by 0.80"),
        "gain_115": pack(source * 1.15, "Multiply BGR by 1.15, including possible clipping"),
        "offset_15": pack(source + 15, "Add 15 BGR levels"),
        "color_shift": pack(source + np.array([12, 0, -10], np.float32), "BGR shift +12,0,-10"),
        "local_shadow": pack(source * (1 - 0.55 * soft[..., None]), "Smooth darkening near selected pocket"),
        "local_glare": pack(source * (1 - soft[..., None]) + 255 * soft[..., None], "White clipping near selected pocket"),
        "severe_dark": pack(source * 0.25, "Multiply BGR by 0.25; deliberately outside compensation range"),
    }
