import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_nền_khay.so_sánh_trạng_thái_hốc import (
    BộSoSánhTrạngTháiHốc,
    TrạngTháiHốc,
)


def test_classifies_empty_and_changed_registered_pockets():
    height, width = 140, 240
    baseline = np.full((height, width, 3), 80, dtype=np.uint8)
    for y in range(height):
        baseline[y, :, :] = 50 + y
    inspection = baseline.copy()
    left = np.zeros((height, width), dtype=np.uint8)
    right = np.zeros_like(left)
    cv2.ellipse(left, (55, 70), (32, 50), 0, 0, 360, 255, -1)
    cv2.ellipse(right, (180, 70), (32, 50), 0, 0, 360, 255, -1)
    cv2.rectangle(inspection, (160, 35), (200, 105), (0, 0, 230), -1)

    result = BộSoSánhTrạngTháiHốc().so_sánh(baseline, inspection, {"hốc_001": left, "hốc_002": right})

    by_id = {item.id_hốc: item for item in result.các_hốc}
    assert by_id["hốc_001"].trạng_thái == TrạngTháiHốc.TRỐNG
    assert by_id["hốc_002"].trạng_thái == TrạngTháiHốc.CÓ_VẬT_CẦN_KIỂM
    assert by_id["hốc_002"].tỷ_lệ_thay_đổi > by_id["hốc_001"].tỷ_lệ_thay_đổi
