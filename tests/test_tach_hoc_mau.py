import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_hốc import BộTáchHốcMàu, TrạngTháiTáchHốc


def test_extracts_visible_cyan_cavity_inside_dynamic_roi():
    frame = np.zeros((120, 200, 3), dtype=np.uint8)
    cyan = cv2.cvtColor(np.uint8([[[100, 255, 220]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()
    cv2.ellipse(frame, (100, 60), (40, 30), 0, 0, 360, cyan, -1)
    roi = np.full(frame.shape[:2], 255, dtype=np.uint8)
    uncertain = np.zeros_like(roi)

    result = BộTáchHốcMàu().tách(frame, roi, uncertain)

    assert result.trạng_thái == TrạngTháiTáchHốc.OK
    assert result.cavity_mask[60, 100] == 255
    assert len(result.pocket_contours) == 1


def test_does_not_report_cavity_inside_uncertain_area():
    frame = np.zeros((120, 200, 3), dtype=np.uint8)
    cyan = cv2.cvtColor(np.uint8([[[100, 255, 220]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()
    cv2.rectangle(frame, (70, 40), (130, 80), cyan, -1)
    roi = np.full(frame.shape[:2], 255, dtype=np.uint8)
    uncertain = np.zeros_like(roi)
    uncertain[35:85, 65:135] = 255

    result = BộTáchHốcMàu().tách(frame, roi, uncertain)

    assert result.trạng_thái == TrạngTháiTáchHốc.NO_CAVITY_FOUND
    assert np.count_nonzero(result.cavity_mask) == 0
