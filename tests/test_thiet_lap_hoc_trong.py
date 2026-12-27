import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_hốc import BộThiếtLậpHốcTrống, TrạngTháiThiếtLậpHốc


def test_creates_individual_empty_pocket_contours_without_fixed_coordinates():
    cavity_mask = np.zeros((120, 240), dtype=np.uint8)
    cv2.ellipse(cavity_mask, (48, 60), (28, 45), 0, 0, 360, 255, -1)
    cv2.ellipse(cavity_mask, (176, 60), (28, 45), 0, 0, 360, 255, -1)
    cavity_mask[3, 3] = 255

    result = BộThiếtLậpHốcTrống().thiết_lập(cavity_mask)

    assert result.trạng_thái == TrạngTháiThiếtLậpHốc.OK
    assert [pocket.id_hốc for pocket in result.các_hốc] == ["hốc_001", "hốc_002"]
    assert all(pocket.diện_tích_px > 3_000 for pocket in result.các_hốc)
    assert np.count_nonzero(result.baseline_pocket_mask) > 7_000
    individual = BộThiếtLậpHốcTrống.mask_cho_hốc(cavity_mask.shape, result.các_hốc[0])
    assert individual[60, 48] == 255
    assert individual[60, 176] == 0
