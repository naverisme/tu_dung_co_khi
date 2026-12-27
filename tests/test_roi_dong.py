import cv2
import numpy as np

from src.ai_vision.các_mô_đun.xác_định_vùng_quan_tâm import BộSuyRaROIDộng, TrạngTháiROI


def test_dynamic_roi_uses_observed_warp_mask_not_a_stored_polygon():
    frame = np.zeros((100, 160, 3), dtype=np.uint8)
    observed = np.zeros((100, 160), dtype=np.uint8)
    cv2.ellipse(observed, (80, 50), (75, 48), 0, 0, 360, 255, -1)

    result = BộSuyRaROIDộng().suy_ra(frame, observed)

    assert result.trạng_thái == TrạngTháiROI.OK
    assert result.tray_surface_mask[50, 80] == 255
    assert result.analysis_roi_mask[50, 80] == 255
    assert result.analysis_roi_mask[0, 0] == 0
    assert result.uncertain_mask[2, 80] == 255


def test_dynamic_roi_marks_specular_evidence_uncertain():
    frame = np.zeros((100, 160, 3), dtype=np.uint8)
    observed = np.full((100, 160), 255, dtype=np.uint8)
    glare = np.zeros_like(observed)
    glare[40:60, 70:90] = 255

    result = BộSuyRaROIDộng().suy_ra(frame, observed, glare)

    assert result.trạng_thái == TrạngTháiROI.OK
    assert result.uncertain_mask[50, 80] == 255
    assert result.analysis_roi_mask[50, 80] == 0


def test_dynamic_roi_fails_closed_when_current_warp_is_too_small():
    frame = np.zeros((100, 160, 3), dtype=np.uint8)
    observed = np.zeros((100, 160), dtype=np.uint8)
    observed[45:55, 70:90] = 255

    result = BộSuyRaROIDộng().suy_ra(frame, observed)

    assert result.trạng_thái == TrạngTháiROI.ROI_UNUSABLE
    assert result.analysis_roi_mask.sum() == 0
