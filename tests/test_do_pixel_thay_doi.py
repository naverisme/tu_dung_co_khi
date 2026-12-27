import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_nền_khay import BộĐoPixelThayĐổi, BộPhátHiệnVậtToànKhay
from src.ai_vision.trình_bày import vẽ_pixel_trong_ngoài_hốc


def test_measures_only_undilated_changed_pixels_and_keeps_off_pocket_candidate():
    shape = (120, 260)
    pocket = np.zeros(shape, dtype=np.uint8)
    cv2.rectangle(pocket, (20, 20), (100, 100), 255, -1)
    dense = np.zeros(shape, dtype=np.uint8)
    cv2.rectangle(dense, (55, 40), (115, 80), 255, -1)
    cv2.rectangle(dense, (175, 40), (220, 80), 255, -1)

    objects = BộPhátHiệnVậtToànKhay().phát_hiện(dense, {"hốc_001": pocket})
    result = BộĐoPixelThayĐổi().đo(objects, {"hốc_001": pocket})
    assert len(result.các_vật) == 2
    assigned = next(item for item in result.các_vật if item.id_hốc == "hốc_001")
    outside = next(item for item in result.các_vật if item.id_hốc is None)
    assert assigned.pixel_thay_đổi == assigned.pixel_trong_hốc + assigned.pixel_ngoài_hốc
    assert 0 < assigned.pixel_ngoài_hốc < assigned.pixel_thay_đổi
    assert outside.pixel_trong_hốc == 0
    assert outside.pixel_ngoài_hốc == outside.pixel_thay_đổi
    assert sum(item.pixel_thay_đổi for item in result.các_vật) == (
        np.count_nonzero(result.mask_pixel_trong_hốc) + np.count_nonzero(result.mask_pixel_ngoài_hốc)
    )
    assert np.count_nonzero(objects.mask_bao_toàn_khay) > sum(item.pixel_thay_đổi for item in result.các_vật)
    assert result.mask_pixel_trong_hốc[60, 70] == 255
    assert result.mask_pixel_ngoài_hốc[60, 110] == 255
    assert result.mask_pixel_ngoài_hốc[60, 200] == 255

    frame = np.zeros((*shape, 3), dtype=np.uint8)
    overlay = vẽ_pixel_trong_ngoài_hốc(frame, {"hốc_001": pocket}, result)
    assert np.count_nonzero(overlay) > 0
    assert not np.any(frame)
