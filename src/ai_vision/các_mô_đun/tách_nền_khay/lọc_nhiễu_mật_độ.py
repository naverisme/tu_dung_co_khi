"""Giữ các cụm thay đổi dày, loại pixel thay đổi thưa."""

import cv2
import numpy as np


class BộLọcNhiễuMậtĐộ:
    def __init__(self, tỷ_lệ_cửa_sổ: float = 0.012, mật_độ_tối_thiểu: float = 0.15):
        self.tỷ_lệ_cửa_sổ = tỷ_lệ_cửa_sổ
        self.mật_độ_tối_thiểu = mật_độ_tối_thiểu

    def lọc(self, mask: np.ndarray) -> np.ndarray:
        if not isinstance(mask, np.ndarray) or mask.ndim != 2:
            raise ValueError("mask must be a single-channel image.")
        side = max(3, int(round(min(mask.shape) * self.tỷ_lệ_cửa_sổ)) | 1)
        binary = (mask > 0).astype(np.float32)
        density = cv2.boxFilter(binary, -1, (side, side), normalize=True, borderType=cv2.BORDER_REPLICATE)
        return np.where((binary > 0) & (density >= self.mật_độ_tối_thiểu), 255, 0).astype(np.uint8)
