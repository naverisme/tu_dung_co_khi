"""Nới lõi tương phản mạnh thành vùng bao vật có dung sai."""

import cv2
import numpy as np


class BộTạoBaoVùngVật:
    def __init__(self, tỷ_lệ_nới: float = 0.014, tỷ_lệ_khép: float = 0.006):
        self.tỷ_lệ_nới = tỷ_lệ_nới
        self.tỷ_lệ_khép = tỷ_lệ_khép

    def tạo(self, mask_dày: np.ndarray) -> np.ndarray:
        if not isinstance(mask_dày, np.ndarray) or mask_dày.ndim != 2:
            raise ValueError("mask_dày must be single-channel.")
        reference = max(mask_dày.shape)
        expand = max(3, int(round(reference * self.tỷ_lệ_nới)) | 1)
        close = max(3, int(round(reference * self.tỷ_lệ_khép)) | 1)
        result = cv2.dilate(mask_dày, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (expand, expand)))
        return cv2.morphologyEx(result, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (close, close)))
