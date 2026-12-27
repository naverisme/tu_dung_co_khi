"""Biến đổi mặt nạ vật chuẩn để kiểm tra độ nhạy chỉ số hình học."""

import cv2
import numpy as np


def biến_đổi_mask_vật(mask: np.ndarray, dịch_x: float = 0.0, dịch_y: float = 0.0, tỷ_lệ: float = 1.0) -> np.ndarray:
    """dịch_x/y là pixel từ một tình huống giả lập, không là tọa độ ROI runtime."""
    if mask.ndim != 2 or not np.any(mask) or tỷ_lệ <= 0:
        raise ValueError("A non-empty mask and positive scale are required.")
    moments = cv2.moments((mask > 0).astype(np.uint8))
    center_x = moments["m10"] / moments["m00"]
    center_y = moments["m01"] / moments["m00"]
    matrix = cv2.getRotationMatrix2D((center_x, center_y), 0, tỷ_lệ)
    matrix[0, 2] += dịch_x
    matrix[1, 2] += dịch_y
    return cv2.warpAffine(mask, matrix, (mask.shape[1], mask.shape[0]), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT)
