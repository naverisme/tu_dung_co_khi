"""Ảnh quan sát các bước xử lý; chỉ nhận dữ liệu đã được tính."""

from typing import Mapping, Sequence

import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_nền_khay import KếtQuảMộtHốc, TrạngTháiHốc


MÀU_TRẠNG_THÁI = {
    TrạngTháiHốc.TRỐNG: (0, 220, 0),
    TrạngTháiHốc.CÓ_VẬT_CẦN_KIỂM: (0, 0, 255),
    TrạngTháiHốc.CẦN_XÁC_NHẬN: (0, 180, 255),
}


def vẽ_trạng_thái_hốc(
    ảnh: np.ndarray,
    masks_hốc: Mapping[str, np.ndarray],
    trạng_thái: Sequence[KếtQuảMộtHốc],
    mask_bao_vật: np.ndarray,
) -> np.ndarray:
    """Viền hốc theo trạng thái và viền vùng bao vật màu đỏ."""
    output = ảnh.copy()
    for item in trạng_thái:
        mask = masks_hốc[item.id_hốc]
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        color = MÀU_TRẠNG_THÁI[item.trạng_thái]
        cv2.drawContours(output, contours, -1, color, 2, cv2.LINE_AA)
        if contours:
            x, y, _, _ = cv2.boundingRect(max(contours, key=cv2.contourArea))
            label = f"{item.id_hốc} {item.trạng_thái.value} {item.tỷ_lệ_thay_đổi:.1%}"
            cv2.putText(output, label, (x, max(17, y - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.38, color, 1, cv2.LINE_AA)
    contours, _ = cv2.findContours(mask_bao_vật, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(output, contours, -1, (0, 0, 255), 2, cv2.LINE_AA)
    return output


def tạo_bảng_ảnh(các_ảnh: Sequence[tuple[str, np.ndarray]]) -> np.ndarray:
    """Xếp các ảnh cùng kích thước thành bảng 2 hàng để xem từng bước."""
    if len(các_ảnh) != 6:
        raise ValueError("Six named images are required for the 2x3 preview.")
    panels = []
    for name, frame in các_ảnh:
        panel = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR) if frame.ndim == 2 else frame.copy()
        cv2.rectangle(panel, (0, 0), (panel.shape[1], 27), (18, 18, 18), -1)
        cv2.putText(panel, name, (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1, cv2.LINE_AA)
        panels.append(panel)
    return cv2.vconcat((cv2.hconcat(panels[:3]), cv2.hconcat(panels[3:])))
