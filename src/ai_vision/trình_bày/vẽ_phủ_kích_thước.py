"""Draw changed-pixel spans and their pocket-relative measurements."""

import cv2
import numpy as np

from src.ai_vision.các_mô_đun.trích_xuất_hình_học.đo_phủ_kích_thước import PhủKíchThước, SoSánhPhủ


def vẽ_phủ_kích_thước(
    ảnh: np.ndarray,
    mask_vật: np.ndarray,
    mask_hốc: np.ndarray,
    số_đo: PhủKíchThước,
    so_sánh: SoSánhPhủ,
    nhãn: str,
    vùng_xem_xywh: tuple[int, int, int, int] | None = None,
) -> np.ndarray:
    """Yellow: cavity; green/magenta: core inside/outside; cyan: measured spans."""
    output = ảnh.copy()
    contours, _ = cv2.findContours(mask_hốc, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(output, contours, -1, (0, 255, 255), 1, cv2.LINE_AA)
    output[(mask_vật > 0) & (mask_hốc > 0)] = (0, 210, 0)
    output[(mask_vật > 0) & (mask_hốc == 0)] = (255, 0, 255)
    union = cv2.bitwise_or(mask_vật, mask_hốc)
    x, y, width, height = vùng_xem_xywh or cv2.boundingRect(union)
    margin = max(12, round(max(width, height) * 0.12))
    x0, y0 = max(0, x - margin), max(0, y - margin)
    x1, y1 = min(output.shape[1], x + width + margin), min(output.shape[0], y + height + margin)
    if số_đo.hộp_vật:
        bx, by, bw, bh = số_đo.hộp_vật
        color = (255, 255, 0)
        arrow_y, arrow_x = max(y0 + 3, by - 9), max(x0 + 3, bx - 9)
        for start, end in (((bx, arrow_y), (bx + bw - 1, arrow_y)),
                           ((arrow_x, by), (arrow_x, by + bh - 1))):
            cv2.line(output, start, end, color, 1, cv2.LINE_AA)
            for point in (start, end):
                cv2.circle(output, point, 2, color, -1)
    crop = output[y0:y1, x0:x1]
    tile = np.full((580, 410, 3), 24, dtype=np.uint8)
    scale = min(390 / crop.shape[1], 390 / crop.shape[0])
    display = cv2.resize(crop, (max(1, round(crop.shape[1] * scale)), max(1, round(crop.shape[0] * scale))))
    left = (410 - display.shape[1]) // 2
    tile[30:30 + display.shape[0], left:left + display.shape[1]] = display
    lines = [
        nhãn,
        f"Trong hoc W/H: {số_đo.phủ_ngang_trong_hốc:.1%} / {số_đo.phủ_dọc_trong_hốc:.1%}",
        f"Toan vat W/H: {số_đo.phủ_ngang:.1%} / {số_đo.phủ_dọc:.1%}",
        (f"So mau W/H: {so_sánh.tỷ_lệ_ngang_so_mẫu:.3f} / {so_sánh.tỷ_lệ_dọc_so_mẫu:.3f}"
         if so_sánh.tỷ_lệ_ngang_so_mẫu is not None else "Khong co ung vien"),
        so_sánh.trạng_thái_kích_thước,
        so_sánh.trạng_thái_vị_trí,
    ]
    for index, text in enumerate(lines):
        position_y = 21 if index == 0 else 423 + index * 24
        cv2.putText(tile, text, (9, position_y), cv2.FONT_HERSHEY_SIMPLEX, 0.47,
                    (240, 240, 240), 1, cv2.LINE_AA)
    return tile
