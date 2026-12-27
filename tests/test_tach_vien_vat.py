import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_vật import BộTáchViềnVật, TrạngTháiTáchVật


def test_extracts_wood_and_metal_but_excludes_coloured_cavity():
    frame = np.zeros((150, 220, 3), dtype=np.uint8)
    cv2.rectangle(frame, (90, 30), (130, 120), (60, 130, 190), -1)  # wood BGR
    cv2.rectangle(frame, (75, 20), (145, 42), (210, 210, 210), -1)  # metal BGR
    cyan = cv2.cvtColor(np.uint8([[[100, 255, 220]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()
    cv2.circle(frame, (68, 75), 20, cyan, -1)
    roi = np.full(frame.shape[:2], 255, dtype=np.uint8)
    cavity = np.zeros_like(roi)
    cv2.circle(cavity, (68, 75), 20, 255, -1)
    uncertain = np.zeros_like(roi)

    result = BộTáchViềnVật().tách(frame, roi, cavity, uncertain)

    assert result.trạng_thái == TrạngTháiTáchVật.OK
    assert result.object_mask[75, 110] == 255
    assert result.object_mask[75, 68] == 0
    assert len(result.object_contours) >= 1
