import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_hốc import BộĐăngKýHốc, TrạngTháiHiểnThịHốc


def test_registers_components_and_marks_only_reference_shape_complete():
    mask = np.zeros((160, 240), dtype=np.uint8)
    cv2.ellipse(mask, (55, 80), (30, 55), 0, 0, 360, 255, -1)
    cv2.rectangle(mask, (155, 65), (195, 95), 255, -1)
    reference = np.zeros_like(mask)
    cv2.ellipse(reference, (55, 80), (30, 55), 0, 0, 360, 255, -1)

    pockets = BộĐăngKýHốc().đăng_ký(mask, reference)

    assert len(pockets) == 2
    assert pockets[0].id_tạm == "hốc_1"
    assert pockets[0].trạng_thái_hiển_thị == TrạngTháiHiểnThịHốc.HOÀN_CHỈNH
    assert pockets[1].trạng_thái_hiển_thị == TrạngTháiHiểnThịHốc.CHE_KHUẤT_HOẶC_MẢNH
    assert pockets[0].diện_tích_px > pockets[1].diện_tích_px
