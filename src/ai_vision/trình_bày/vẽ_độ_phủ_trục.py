"""Render local horizontal/vertical projection profiles without judging them."""

from typing import Mapping, Sequence

import cv2
import numpy as np

from src.ai_vision.các_mô_đun.trích_xuất_hình_học import ĐộPhủTheoTrục
from src.ai_vision.các_mô_đun.tách_nền_khay import ỨngViênVật


def vẽ_độ_phủ_trục(
    ảnh: np.ndarray,
    ứng_viên: ỨngViênVật,
    hốc: np.ndarray | None,
    số_đo: ĐộPhủTheoTrục,
) -> np.ndarray:
    """Left: pixels; right: changed pixels per row; bottom: per column."""
    if ảnh.ndim != 3 or ảnh.shape[2] != 3 or ảnh.shape[:2] != ứng_viên.mask_lõi.shape:
        raise ValueError("Image and candidate masks must match.")
    if ứng_viên.id_vật != số_đo.id_vật or (hốc is not None and hốc.shape != ảnh.shape[:2]):
        raise ValueError("Candidate, measurement and pocket mask must match.")
    x, y, width, height = số_đo.vùng_xem_xywh
    crop = ảnh[y:y + height, x:x + width].copy()
    core = ứng_viên.mask_lõi[y:y + height, x:x + width] > 0
    if hốc is not None:
        pocket_crop = hốc[y:y + height, x:x + width]
        contours, _ = cv2.findContours(pocket_crop, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(crop, contours, -1, (0, 255, 255), 1, cv2.LINE_AA)
        crop[core & (pocket_crop == 0)] = (255, 0, 255)
        crop[core & (pocket_crop > 0)] = (0, 210, 0)
    else:
        crop[core] = (255, 0, 255)

    right_width = 180
    bottom_height = 130
    canvas = np.full((height + bottom_height, width + right_width, 3), (24, 24, 24), np.uint8)
    canvas[:height, :width] = crop
    cv2.line(canvas, (width, 0), (width, height), (90, 90, 90), 1)
    cv2.line(canvas, (0, height), (width, height), (90, 90, 90), 1)
    row_max = max(1, int(max(np.max(số_đo.pixel_theo_hàng), np.max(số_đo.pixel_hốc_theo_hàng))))
    col_max = max(1, int(max(np.max(số_đo.pixel_theo_cột), np.max(số_đo.pixel_hốc_theo_cột))))
    for profile, color in ((số_đo.pixel_hốc_theo_hàng, (0, 255, 255)),
                           (số_đo.pixel_theo_hàng, (0, 210, 0))):
        points = np.asarray([(width + 7 + int(value / row_max * 160), index)
                             for index, value in enumerate(profile)], dtype=np.int32)
        cv2.polylines(canvas, [points], False, color, 1, cv2.LINE_AA)
    for profile, color in ((số_đo.pixel_hốc_theo_cột, (0, 255, 255)),
                           (số_đo.pixel_theo_cột, (0, 210, 0))):
        points = np.asarray([(index, height + 110 - int(value / col_max * 95))
                             for index, value in enumerate(profile)], dtype=np.int32)
        cv2.polylines(canvas, [points], False, color, 1, cv2.LINE_AA)
    cv2.putText(canvas, "PIXELS / ROW", (width + 8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(canvas, "PIXELS / COLUMN", (7, height + 125), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(canvas, f"{số_đo.id_vật} -> {số_đo.id_hốc or 'UNASSIGNED'}",
                (width + 8, height + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.39, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(canvas, "GREEN: change", (width + 8, height + 52),
                cv2.FONT_HERSHEY_SIMPLEX, 0.36, (0, 210, 0), 1, cv2.LINE_AA)
    cv2.putText(canvas, "YELLOW: pocket", (width + 8, height + 72),
                cv2.FONT_HERSHEY_SIMPLEX, 0.36, (0, 255, 255), 1, cv2.LINE_AA)
    return canvas


def tạo_bảng_độ_phủ(các_ảnh: Mapping[str, np.ndarray] | Sequence[np.ndarray]) -> np.ndarray:
    """Place candidate projection charts side by side for visual comparison."""
    frames = list(các_ảnh.values()) if isinstance(các_ảnh, Mapping) else list(các_ảnh)
    if not frames:
        raise ValueError("At least one projection chart is required.")
    target_height = max(frame.shape[0] for frame in frames)
    padded = []
    for frame in frames:
        pad = target_height - frame.shape[0]
        padded.append(cv2.copyMakeBorder(frame, 0, pad, 0, 0, cv2.BORDER_CONSTANT, value=(24, 24, 24)))
    return cv2.hconcat(padded)
