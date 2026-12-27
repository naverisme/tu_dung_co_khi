"""Ảnh minh hoạ chồng viền hốc, mẫu vật và vật biến đổi."""

import cv2
import numpy as np


def vẽ_sai_lệch_vật(ảnh: np.ndarray, mask_hốc: np.ndarray, mask_mẫu: np.ndarray, mask_hiện_tại: np.ndarray) -> np.ndarray:
    if ảnh.shape[:2] != mask_hốc.shape or mask_hốc.shape != mask_mẫu.shape or mask_mẫu.shape != mask_hiện_tại.shape:
        raise ValueError("Image and masks must have matching dimensions.")
    result = ảnh.copy()
    tint = result.copy()
    tint[mask_hiện_tại > 0] = (0, 0, 255)
    result = cv2.addWeighted(result, 0.72, tint, 0.28, 0)
    for mask, color in ((mask_hốc, (255, 0, 0)), (mask_mẫu, (0, 255, 0)), (mask_hiện_tại, (0, 0, 255))):
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(result, contours, -1, color, 2, cv2.LINE_AA)
    return result


def tạo_lưới_tình_huống(các_ảnh: list[tuple[str, np.ndarray]], kích_thước: tuple[int, int] = (466, 190)) -> np.ndarray:
    """Ghép các tình huống thành bảng quan sát; ảnh đầu vào không bị sửa."""
    if not các_ảnh:
        raise ValueError("At least one image is required.")
    cells = []
    for label, image in các_ảnh:
        cell = cv2.resize(image, kích_thước, interpolation=cv2.INTER_AREA)
        cv2.rectangle(cell, (0, 0), (kích_thước[0], 26), (18, 18, 18), -1)
        cv2.putText(cell, label, (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (255, 255, 255), 1, cv2.LINE_AA)
        cells.append(cell)
    blank = np.zeros_like(cells[0])
    while len(cells) % 3:
        cells.append(blank.copy())
    rows = [cv2.hconcat(cells[index:index + 3]) for index in range(0, len(cells), 3)]
    return cv2.vconcat(rows)
