"""Tạo chênh lệch Lab từ hai ảnh đã cùng hệ toạ độ."""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class KếtQuảChênhLệchLab:
    delta_u8: np.ndarray
    mask_thô: np.ndarray
    ngưỡng_otsu: int
    dịch_chuyển_lab: tuple[float, float, float]


class BộTạoChênhLệchLab:
    def tạo(self, baseline_bgr: np.ndarray, aligned_bgr: np.ndarray, valid_mask: np.ndarray | None = None) -> KếtQuảChênhLệchLab:
        if baseline_bgr.shape != aligned_bgr.shape or baseline_bgr.ndim != 3:
            raise ValueError("Both images must have identical BGR shape.")
        base = cv2.cvtColor(baseline_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
        current = cv2.cvtColor(aligned_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
        if valid_mask is None:
            valid_mask = np.full(base.shape[:2], 255, dtype=np.uint8)
        if valid_mask.shape != base.shape[:2] or not np.any(valid_mask):
            raise ValueError("valid_mask must cover at least one pixel.")
        shift = np.median((base - current)[valid_mask > 0], axis=0)
        delta = np.linalg.norm(base - np.clip(current + shift, 0, 255), axis=2)
        delta_u8 = cv2.normalize(delta, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        threshold, _ = cv2.threshold(delta_u8[valid_mask > 0], 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        raw = np.where(delta_u8 > threshold, 255, 0).astype(np.uint8)
        raw = cv2.bitwise_and(raw, valid_mask)
        return KếtQuảChênhLệchLab(delta_u8, raw, int(threshold), tuple(round(float(x), 3) for x in shift))
